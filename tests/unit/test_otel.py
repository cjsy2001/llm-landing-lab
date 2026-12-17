"""The OpenTelemetry export (plan.md § Telemetry; NFR-006; T042).

Every answered request leaves one span tree: an `hrbot.ask` span and one child per trace step.
The spans go through the PII redactor, and nothing is exported unless
`APPLICATIONINSIGHTS_CONNECTION_STRING` is set. No test here talks to Azure: the spans are read
from an in-memory exporter and the Azure Monitor distro is replaced by a recorder.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from hrbot.api.app import create_app
from hrbot.config import Settings
from hrbot.telemetry import otel
from hrbot.telemetry.trace import Refusal, Tokens, ToolTrace, Trace, TraceStep

CANONICAL = "How many days of parental leave do I get?"
OFF_TOPIC = "What is the boiling point of tungsten?"
# Not a real connection string: the distro is never called with it (it is replaced below).
FAKE_CONNECTION_STRING = "InstrumentationKey=00000000-0000-0000-0000-000000000000"


@pytest.fixture
def exporter() -> InMemorySpanExporter:
    return InMemorySpanExporter()


@pytest.fixture
def tracer_provider(exporter: InMemorySpanExporter) -> Iterator[TracerProvider]:
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    yield provider
    provider.shutdown()


@pytest.fixture
def distro_calls(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Replace the Azure Monitor distro by a recorder and forget any earlier configuration."""
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(otel, "_configure_azure_monitor", lambda **kwargs: calls.append(kwargs))
    monkeypatch.setattr(otel, "_configured", False)
    return calls


def own(spans: tuple[ReadableSpan, ...]) -> list[ReadableSpan]:
    """The spans this app emits (FastAPI adds its own request spans around them)."""
    return [span for span in spans if span.name.startswith("hrbot.")]


def attributes(span: ReadableSpan) -> dict[str, Any]:
    return dict(span.attributes or {})


def sample_trace() -> Trace:
    return Trace(
        request_id="abc123",
        mode="rag",
        latency_ms=42,
        steps=[
            TraceStep(kind="retrieve", sub_query="parental leave", chunk_ids=["c1", "c2"]),
            TraceStep(kind="guardrail", chunk_ids=["c2"]),
            TraceStep(kind="llm", model="stub-chat", tokens=Tokens(prompt=120, completion=30)),
        ],
    )


# --- the span tree ---------------------------------------------------------------------------


def test_one_root_span_and_one_child_per_step(
    tracer_provider: TracerProvider, exporter: InMemorySpanExporter
) -> None:
    otel.emit(sample_trace(), tracer_provider=tracer_provider)

    spans = exporter.get_finished_spans()
    roots = [span for span in spans if span.name == "hrbot.ask"]
    assert len(roots) == 1
    root = roots[0]
    children = [span for span in spans if span is not root]
    assert [span.name for span in children] == ["hrbot.retrieve", "hrbot.guardrail", "hrbot.llm"]
    for child in children:
        assert child.parent is not None
        assert child.parent.span_id == root.context.span_id
        assert child.context.trace_id == root.context.trace_id


def test_root_span_carries_the_request(
    tracer_provider: TracerProvider, exporter: InMemorySpanExporter
) -> None:
    otel.emit(sample_trace(), tracer_provider=tracer_provider)

    root = next(s for s in exporter.get_finished_spans() if s.name == "hrbot.ask")
    assert attributes(root) == {
        "hrbot.request_id": "abc123",
        "hrbot.mode": "rag",
        "hrbot.latency_ms": 42,
        "hrbot.steps": 3,
        "hrbot.refused": False,
    }
    # The root span lasts as long as the request did.
    assert root.start_time is not None and root.end_time is not None
    assert root.end_time - root.start_time == 42 * 1_000_000


def test_step_spans_carry_the_steps(
    tracer_provider: TracerProvider, exporter: InMemorySpanExporter
) -> None:
    otel.emit(sample_trace(), tracer_provider=tracer_provider)

    by_name = {span.name: attributes(span) for span in exporter.get_finished_spans()}
    assert by_name["hrbot.retrieve"] == {
        "hrbot.step.index": 0,
        "hrbot.step.kind": "retrieve",
        "hrbot.sub_query": "parental leave",
        "hrbot.chunk_ids": ("c1", "c2"),
    }
    assert by_name["hrbot.guardrail"] == {
        "hrbot.step.index": 1,
        "hrbot.step.kind": "guardrail",
        "hrbot.chunk_ids": ("c2",),
    }
    assert by_name["hrbot.llm"] == {
        "hrbot.step.index": 2,
        "hrbot.step.kind": "llm",
        "hrbot.model": "stub-chat",
        "hrbot.tokens.prompt": 120,
        "hrbot.tokens.completion": 30,
    }


def test_refusal_is_on_the_root_span(
    tracer_provider: TracerProvider, exporter: InMemorySpanExporter
) -> None:
    trace = Trace(
        request_id="r1",
        mode="rag",
        latency_ms=3,
        steps=[TraceStep(kind="guardrail")],
        refusal=Refusal(code="injection", stage="input"),
    )
    otel.emit(trace, tracer_provider=tracer_provider)

    root = next(s for s in exporter.get_finished_spans() if s.name == "hrbot.ask")
    found = attributes(root)
    assert found["hrbot.refused"] is True
    assert found["hrbot.refusal.code"] == "injection"
    assert found["hrbot.refusal.stage"] == "input"


def test_tool_step_is_exported(
    tracer_provider: TracerProvider, exporter: InMemorySpanExporter
) -> None:
    trace = Trace(
        request_id="r2",
        mode="agentic",
        latency_ms=5,
        steps=[
            TraceStep(
                kind="tool",
                tool=ToolTrace(
                    name="get_leave_balance",
                    args={"employee_id": "E-1001"},
                    result_redacted="12 days",
                ),
            )
        ],
    )
    otel.emit(trace, tracer_provider=tracer_provider)

    span = next(s for s in exporter.get_finished_spans() if s.name == "hrbot.tool")
    found = attributes(span)
    assert found["hrbot.tool.name"] == "get_leave_balance"
    assert found["hrbot.tool.args"] == '{"employee_id": "E-1001"}'
    assert found["hrbot.tool.result"] == "12 days"


# --- PII ---------------------------------------------------------------------------------------


def test_span_attributes_are_redacted(
    tracer_provider: TracerProvider, exporter: InMemorySpanExporter
) -> None:
    """`emit` redacts by itself: it does not rely on the caller having done it."""
    trace = Trace(
        request_id="r3",
        mode="agentic",
        latency_ms=7,
        steps=[
            TraceStep(
                kind="retrieve",
                sub_query="leave for jane.doe@example.com, call +1 415 555 0134",
                chunk_ids=["c1"],
            ),
            TraceStep(
                kind="tool",
                tool=ToolTrace(
                    name="lookup",
                    args={"email": "jane.doe@example.com", "ssn": "123-45-6789"},
                    result_redacted="card 4111 1111 1111 1111",
                ),
            ),
        ],
    )
    otel.emit(trace, tracer_provider=tracer_provider)

    exported = " ".join(
        str(value) for span in exporter.get_finished_spans() for value in attributes(span).values()
    )
    for secret in ("jane.doe@example.com", "415 555 0134", "123-45-6789", "4111 1111 1111 1111"):
        assert secret not in exported
    for placeholder in ("[EMAIL]", "[PHONE]", "[ID]", "[CARD]"):
        assert placeholder in exported


# --- export on / off --------------------------------------------------------------------------


def test_export_is_off_without_a_connection_string(distro_calls: list[dict[str, Any]]) -> None:
    assert otel.configure(None) is False
    assert otel.configure("") is False
    assert distro_calls == []


def test_export_is_on_with_a_connection_string(distro_calls: list[dict[str, Any]]) -> None:
    assert otel.configure(FAKE_CONNECTION_STRING) is True

    assert len(distro_calls) == 1
    call = distro_calls[0]
    assert call["connection_string"] == FAKE_CONNECTION_STRING
    # FastAPI emits the request span itself; the distro's instrumentation would add a second.
    assert call["instrumentation_options"]["fastapi"] == {"enabled": False}
    # Only this app's loggers are exported, and their lines are already redacted.
    assert call["logger_name"] == "hrbot"


def test_configure_runs_the_distro_once(distro_calls: list[dict[str, Any]]) -> None:
    assert otel.configure(FAKE_CONNECTION_STRING) is True
    assert otel.configure(FAKE_CONNECTION_STRING) is True
    assert len(distro_calls) == 1


def test_emit_without_a_provider_is_harmless() -> None:
    """Export off: the global no-op tracer takes the spans and nothing is raised."""
    otel.emit(sample_trace())


# --- wiring in the API --------------------------------------------------------------------------


@pytest.fixture
def settings(corpus_index: Path) -> Settings:
    return Settings(index_path=corpus_index, applicationinsights_connection_string=None)


def test_api_does_not_configure_export_when_unset(
    settings: Settings, distro_calls: list[dict[str, Any]]
) -> None:
    with TestClient(create_app(settings)) as client:
        assert client.post("/v1/ask", json={"question": CANONICAL}).status_code == 200
    assert distro_calls == []


def test_api_configures_export_when_set(
    settings: Settings, distro_calls: list[dict[str, Any]]
) -> None:
    configured = settings.model_copy(
        update={"applicationinsights_connection_string": FAKE_CONNECTION_STRING}
    )
    create_app(configured)
    assert [call["connection_string"] for call in distro_calls] == [FAKE_CONNECTION_STRING]


def test_each_request_leaves_one_span_tree(
    settings: Settings, tracer_provider: TracerProvider, exporter: InMemorySpanExporter
) -> None:
    """Without `debug`, too: the spans do not depend on the trace being returned."""
    with TestClient(create_app(settings, tracer_provider=tracer_provider)) as client:
        first = client.post("/v1/ask", json={"question": CANONICAL})
        second = client.post("/v1/ask", json={"question": CANONICAL, "debug": True})
    assert first.status_code == 200 and second.status_code == 200
    assert "trace" not in first.json() or first.json()["trace"] is None

    spans = own(exporter.get_finished_spans())
    roots = [span for span in spans if span.name == "hrbot.ask"]
    assert len(roots) == 2
    assert {attributes(root)["hrbot.request_id"] for root in roots} == {
        first.headers["X-Request-ID"],
        second.headers["X-Request-ID"],
    }
    for root in roots:
        children = [
            span
            for span in spans
            if span.parent is not None and span.parent.span_id == root.context.span_id
        ]
        assert [span.name for span in children] == ["hrbot.retrieve", "hrbot.llm"]
        assert attributes(children[0])["hrbot.chunk_ids"]

    # The span tree is the trace the caller gets with `debug: true`.
    debug_steps = second.json()["trace"]["steps"]
    assert [step["kind"] for step in debug_steps] == ["retrieve", "llm"]


def test_request_span_tree_hangs_under_the_fastapi_request_span(
    settings: Settings, tracer_provider: TracerProvider, exporter: InMemorySpanExporter
) -> None:
    """One trace per request in Application Insights: the server span and ours share an id."""
    with TestClient(create_app(settings, tracer_provider=tracer_provider)) as client:
        assert client.post("/v1/ask", json={"question": CANONICAL}).status_code == 200

    spans = exporter.get_finished_spans()
    root = next(span for span in spans if span.name == "hrbot.ask")
    assert root.parent is not None
    assert len({span.context.trace_id for span in spans}) == 1


def test_refused_request_exports_no_question(
    settings: Settings, tracer_provider: TracerProvider, exporter: InMemorySpanExporter
) -> None:
    with TestClient(create_app(settings, tracer_provider=tracer_provider)) as client:
        response = client.post("/v1/ask", json={"question": OFF_TOPIC})
    assert response.json()["refused"] is True

    spans = exporter.get_finished_spans()
    root = next(span for span in spans if span.name == "hrbot.ask")
    assert attributes(root)["hrbot.refusal.code"] == "off_topic"
    exported = " ".join(str(v) for span in spans for v in attributes(span).values())
    assert "tungsten" not in exported


def test_pii_in_a_question_is_not_exported(
    settings: Settings, tracer_provider: TracerProvider, exporter: InMemorySpanExporter
) -> None:
    question = "How many days of parental leave do I get? Reach me at jane.doe@example.com"
    with TestClient(create_app(settings, tracer_provider=tracer_provider)) as client:
        assert client.post("/v1/ask", json={"question": question}).status_code == 200

    spans = exporter.get_finished_spans()
    assert own(spans)
    exported = " ".join(str(v) for span in spans for v in attributes(span).values())
    assert "jane.doe@example.com" not in exported

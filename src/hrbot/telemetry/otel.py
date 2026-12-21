"""The OpenTelemetry export of the request trace (plan.md § Telemetry; NFR-006).

`configure` turns the Azure Monitor export on when `APPLICATIONINSIGHTS_CONNECTION_STRING` is
set and does nothing otherwise. `emit` writes one request's `Trace` as a span tree: an
`hrbot.ask` span and one child per step. It always runs; without a configured tracer provider
the OpenTelemetry API hands out no-op spans, so nothing leaves the process.

Every string attribute passes the PII redactor here, whatever the caller did before. Chunks
appear by id only: no passage text, answer or principal is put on a span.
"""

import json
import time
from typing import Any

from opentelemetry import trace as otel_trace
from opentelemetry.trace import TracerProvider
from opentelemetry.util.types import AttributeValue

from hrbot.guardrails.pii import redact
from hrbot.telemetry.trace import Trace, TraceStep

TRACER_NAME = "hrbot"
ROOT_SPAN = "hrbot.ask"
# The distro exports the records of this logger and its children (`hrbot.api`, ...).
LOGGER_NAME = "hrbot"

_configured = False


def _configure_azure_monitor(**kwargs: Any) -> None:
    """Call the Azure Monitor distro. Imported late: it is heavy and only needed in Azure."""
    from azure.monitor.opentelemetry import configure_azure_monitor

    configure_azure_monitor(**kwargs)


def configure(connection_string: str | None) -> bool:
    """Turn the export to Application Insights on, once per process. Returns whether it is on.

    Without a connection string nothing is configured and the export stays off.
    """
    global _configured
    if not connection_string:
        return False
    if not _configured:
        _configure_azure_monitor(
            connection_string=connection_string,
            # Only this app's log lines, which are redacted before they are logged.
            logger_name=LOGGER_NAME,
            # FastAPI emits the request span itself (its built-in telemetry); the distro's
            # FastAPI instrumentation would add a second one for the same request.
            instrumentation_options={"fastapi": {"enabled": False}},
            # No live-metrics stream: the lab needs traces and logs, not a permanent connection.
            enable_live_metrics=False,
        )
        _configured = True
    return True


def _root_attributes(trace: Trace) -> dict[str, AttributeValue]:
    attributes: dict[str, AttributeValue] = {
        "hrbot.request_id": trace.request_id,
        "hrbot.mode": trace.mode,
        "hrbot.latency_ms": trace.latency_ms,
        "hrbot.steps": len(trace.steps),
        "hrbot.refused": trace.refusal is not None,
    }
    if trace.refusal is not None:
        attributes["hrbot.refusal.code"] = trace.refusal.code
        attributes["hrbot.refusal.stage"] = trace.refusal.stage
    return attributes


def _step_attributes(index: int, step: TraceStep) -> dict[str, AttributeValue]:
    attributes: dict[str, AttributeValue] = {
        "hrbot.step.index": index,
        "hrbot.step.kind": step.kind,
    }
    if step.sub_query is not None:
        attributes["hrbot.sub_query"] = redact(step.sub_query)
    if step.chunk_ids:
        attributes["hrbot.chunk_ids"] = list(step.chunk_ids)
    if step.model is not None:
        attributes["hrbot.model"] = step.model
    if step.tokens is not None:
        attributes["hrbot.tokens.prompt"] = step.tokens.prompt
        attributes["hrbot.tokens.completion"] = step.tokens.completion
    if step.tool is not None:
        attributes["hrbot.tool.name"] = step.tool.name
        attributes["hrbot.tool.args"] = redact(json.dumps(step.tool.args, default=str))
        attributes["hrbot.tool.result"] = redact(step.tool.result_redacted)
    return attributes


def emit(trace: Trace, *, tracer_provider: TracerProvider | None = None) -> None:
    """Write `trace` as a span tree under the current span (the request span, in the API).

    The root span covers the request's latency. The steps carry no timing of their own, so each
    child is a zero-length span at the end of the request, in step order. `tracer_provider`
    defaults to the global one.
    """
    tracer = otel_trace.get_tracer(TRACER_NAME, tracer_provider=tracer_provider)
    end = time.time_ns()
    start = end - trace.latency_ms * 1_000_000
    root = tracer.start_span(ROOT_SPAN, start_time=start, attributes=_root_attributes(trace))
    context = otel_trace.set_span_in_context(root)
    for index, step in enumerate(trace.steps):
        span = tracer.start_span(
            f"hrbot.{step.kind}",
            context=context,
            start_time=end,
            attributes=_step_attributes(index, step),
        )
        span.end(end_time=end)
    root.end(end_time=end)

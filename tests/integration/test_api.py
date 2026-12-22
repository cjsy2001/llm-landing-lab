"""The HTTP API: /v1/ask, /healthz, auth (L40), memory (D-014), request id and log line."""

import base64
import json
import logging
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hrbot.api.app import create_app
from hrbot.api.principal import OBJECT_ID_CLAIMS, PRINCIPAL_HEADER
from hrbot.config import Settings
from hrbot.memory.conversation import ConversationMemory
from hrbot.providers.base import ChatResult, Embeddings, Message, ToolSpec
from hrbot.providers.stub import StubProvider
from hrbot.rag.answer import IDK_ANSWER

CANONICAL = "How many days of parental leave do I get?"
FOLLOW_UP = "And how long must I give notice?"
OFF_TOPIC = "What is the boiling point of tungsten?"

A = "00000000-0000-0000-0000-0000000000a1"
B = "00000000-0000-0000-0000-0000000000b2"
UNAUTHENTICATED = {"detail": "unauthenticated"}


def principal_header(object_id: str, claim: str = OBJECT_ID_CLAIMS[0]) -> dict[str, str]:
    document = {
        "auth_typ": "aad",
        "claims": [{"typ": claim, "val": object_id}],
        "name_typ": "name",
        "role_typ": "roles",
    }
    value = base64.b64encode(json.dumps(document).encode()).decode()
    return {PRINCIPAL_HEADER: value}


def b64(raw: str) -> str:
    return base64.b64encode(raw.encode()).decode()


class RecordingProvider:
    """Wraps the stub: same answers, but it remembers every embed text and chat prompt."""

    def __init__(self) -> None:
        self._inner = StubProvider()
        self.provider_id = self._inner.provider_id
        self.embedding_model = self._inner.embedding_model
        self.dimension = self._inner.dimension
        self.chat_model = self._inner.chat_model
        self.embedded: list[str] = []
        self.prompts: list[list[dict[str, Any]]] = []

    def embed(self, texts: Sequence[str]) -> Embeddings:
        self.embedded.extend(texts)
        return self._inner.embed(texts)

    def complete(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] | None = None,
        temperature: float | None = None,
    ) -> ChatResult:
        self.prompts.append([dict(m) for m in messages])
        return self._inner.complete(messages, tools, temperature)


@pytest.fixture
def local_settings(corpus_index: Path) -> Settings:
    return Settings(index_path=corpus_index)


@pytest.fixture
def azure_settings(corpus_index: Path) -> Settings:
    return Settings(env="azure", provider="stub", index_path=corpus_index)


@pytest.fixture
def client(local_settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(local_settings)) as test_client:
        yield test_client


def ask(client: TestClient, question: str = CANONICAL, **fields: Any) -> Any:
    return client.post("/v1/ask", json={"question": question, **fields})


# --- the 200 body -----------------------------------------------------------------------


def test_ask_returns_the_documented_body(client: TestClient) -> None:
    response = ask(client)
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "answer",
        "citations",
        "conversation_id",
        "refused",
        "refusal_code",
        "trace",
    }
    assert body["answer"] != IDK_ANSWER
    assert body["refused"] is False
    assert body["refusal_code"] is None
    assert body["trace"] is None
    assert len(body["citations"]) >= 1
    for citation in body["citations"]:
        assert set(citation) == {"document_id", "chunk_id", "snippet"}
        assert citation["snippet"].strip()


def test_server_creates_a_conversation_id(client: TestClient) -> None:
    body = ask(client).json()
    assert isinstance(body["conversation_id"], str)
    assert body["conversation_id"]


def test_given_conversation_id_is_echoed(client: TestClient) -> None:
    body = ask(client, conversation_id="my-conversation").json()
    assert body["conversation_id"] == "my-conversation"


def test_idk_path_over_http(corpus_index: Path) -> None:
    # With the tuned threshold the HR-domain gate refuses this question as `off_topic`
    # (tests/unit/test_guardrails.py). With the similarity signal off it reaches retrieval and
    # gets the fixed answer: the gate is not the only restriction (plan.md § Guardrails).
    settings = Settings(index_path=corpus_index, domain_threshold=-1.0)
    with TestClient(create_app(settings)) as ungated:
        response = ask(ungated, OFF_TOPIC)
    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == IDK_ANSWER
    assert body["citations"] == []
    assert body["refused"] is False
    assert body["refusal_code"] is None


# --- debug trace ------------------------------------------------------------------------


def test_debug_returns_the_trace(client: TestClient) -> None:
    response = ask(client, debug=True)
    assert response.status_code == 200
    body = response.json()
    trace = body["trace"]
    assert isinstance(trace, dict)
    assert isinstance(trace["request_id"], str)
    assert trace["request_id"]
    assert trace["mode"] == "rag"
    assert isinstance(trace["latency_ms"], int)
    assert trace["latency_ms"] >= 0
    assert trace["refusal"] is None
    assert response.headers["X-Request-ID"] == trace["request_id"]

    steps = trace["steps"]
    retrieve = [step for step in steps if step["kind"] == "retrieve"]
    assert len(retrieve) >= 1
    retrieved = {chunk_id for step in retrieve for chunk_id in step["chunk_ids"]}
    cited = {citation["chunk_id"] for citation in body["citations"]}
    assert cited
    assert cited <= retrieved

    llm = [step for step in steps if step["kind"] == "llm"]
    assert len(llm) == 1
    assert llm[0]["model"] == "stub-extractive-1"
    assert isinstance(llm[0]["tokens"]["prompt"], int)
    assert isinstance(llm[0]["tokens"]["completion"], int)


def test_trace_is_null_when_debug_is_false(client: TestClient) -> None:
    assert ask(client, debug=False).json()["trace"] is None


# --- validation -------------------------------------------------------------------------


def test_agentic_mode_is_available_from_stage_3(client: TestClient) -> None:
    # Stages 1 and 2 answered 422 here ("agentic mode is not available in this stage").
    response = ask(client, mode="agentic")
    assert response.status_code == 200
    body = response.json()
    assert body["refused"] is False
    assert body["citations"]
    # One search with the question as its query: the stub cites what it cites in rag mode.
    rag = ask(client, mode="rag").json()
    assert [c["chunk_id"] for c in body["citations"]] == [c["chunk_id"] for c in rag["citations"]]


def test_agentic_trace_shows_the_hop_and_the_tool_call(client: TestClient) -> None:
    question = "What is my vacation balance and how many unused vacation days carry over?"
    body = ask(client, question, mode="agentic", debug=True).json()
    trace = body["trace"]
    assert trace["mode"] == "agentic"
    kinds = [step["kind"] for step in trace["steps"]]
    assert kinds.count("retrieve") == 1
    assert kinds.count("llm") == 2
    (tool,) = [step["tool"] for step in trace["steps"] if step["kind"] == "tool"]
    assert tool["name"] == "get_leave_balance"
    assert tool["args"] == {"leave_type": "vacation"}
    assert "12.5" in tool["result_redacted"]  # the demo employee, E-1001
    (hop,) = [step for step in trace["steps"] if step["kind"] == "retrieve"]
    cited = {citation["chunk_id"] for citation in body["citations"]}
    assert cited and cited <= set(hop["chunk_ids"])


def test_an_agentic_turn_is_kept_in_the_conversation(client: TestClient) -> None:
    first = ask(client, mode="agentic").json()
    again = ask(client, conversation_id=first["conversation_id"], mode="agentic")
    assert again.status_code == 200
    assert again.json()["conversation_id"] == first["conversation_id"]


def test_mode_rag_is_accepted(client: TestClient) -> None:
    assert ask(client, mode="rag").status_code == 200


@pytest.mark.parametrize(
    "payload",
    [
        {"question": ""},
        {"question": "x" * 2001},
        {},
        {"question": CANONICAL, "unknown_field": 1},
        {"question": CANONICAL, "mode": "bogus"},
        {"question": CANONICAL, "debug": "maybe"},
        {"question": 42},
    ],
    ids=["empty", "too-long", "missing", "unknown-field", "bad-mode", "bad-debug", "not-a-string"],
)
def test_invalid_bodies_are_422(client: TestClient, payload: dict[str, Any]) -> None:
    assert client.post("/v1/ask", json=payload).status_code == 422


def test_a_question_of_2000_characters_is_accepted(client: TestClient) -> None:
    assert ask(client, "x" * 2000).status_code == 200


# --- healthz and openapi ----------------------------------------------------------------


def test_healthz_reports_the_local_stub(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"status", "index_chunks", "provider", "env"}
    assert body["status"] == "ok"
    assert isinstance(body["index_chunks"], int)
    assert body["index_chunks"] > 0
    assert body["provider"] == "stub"
    assert body["env"] == "local"


def test_healthz_needs_no_principal_in_azure(azure_settings: Settings) -> None:
    with TestClient(create_app(azure_settings)) as azure_client:
        response = azure_client.get("/healthz")
    assert response.status_code == 200
    assert response.json()["env"] == "azure"
    assert response.json()["provider"] == "stub"


def test_openapi_is_served_locally(client: TestClient) -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert "/v1/ask" in response.json()["paths"]


def test_openapi_is_disabled_in_azure(azure_settings: Settings) -> None:
    with TestClient(create_app(azure_settings)) as azure_client:
        assert azure_client.get("/openapi.json").status_code == 404


# --- auth: local ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "headers",
    [
        {},
        principal_header(A),
        {PRINCIPAL_HEADER: "garbage, not base64 json"},
        {PRINCIPAL_HEADER: b64("[1, 2]")},
    ],
    ids=["no-header", "valid-header", "garbage-header", "list-header"],
)
def test_local_ignores_the_principal_header(
    local_settings: Settings, headers: dict[str, str]
) -> None:
    memory = ConversationMemory()
    with TestClient(create_app(local_settings, memory=memory)) as local_client:
        response = local_client.post(
            "/v1/ask", json={"question": CANONICAL, "conversation_id": "c1"}, headers=headers
        )
    assert response.status_code == 200
    assert len(memory.turns(local_settings.demo_principal_id, "c1")) == 2
    assert memory.turns(A, "c1") == []


# --- auth: azure (L40) ------------------------------------------------------------------

BAD_HEADERS = {
    "missing": None,
    "not-base64-json": "this is not base64 json",
    "base64-of-non-json": b64("not json"),
    "base64-of-a-list": b64("[1]"),
    "no-object-id": b64(json.dumps({"claims": [{"typ": "name", "val": "Some Person"}]})),
    "empty-object-id": b64(json.dumps({"claims": [{"typ": "oid", "val": ""}]})),
}


@pytest.mark.parametrize("header", list(BAD_HEADERS.values()), ids=list(BAD_HEADERS))
def test_azure_without_a_usable_principal_is_401_and_never_the_demo_user(
    azure_settings: Settings, header: str | None
) -> None:
    memory = ConversationMemory()
    headers = {} if header is None else {PRINCIPAL_HEADER: header}
    with TestClient(create_app(azure_settings, memory=memory)) as azure_client:
        response = azure_client.post(
            "/v1/ask", json={"question": CANONICAL, "conversation_id": "c1"}, headers=headers
        )
    assert response.status_code == 401
    assert response.json() == UNAUTHENTICATED
    assert len(memory) == 0
    assert memory.turns(azure_settings.demo_principal_id, "c1") == []


@pytest.mark.parametrize("claim", list(OBJECT_ID_CLAIMS))
def test_azure_with_a_valid_principal_is_200(azure_settings: Settings, claim: str) -> None:
    memory = ConversationMemory()
    with TestClient(create_app(azure_settings, memory=memory)) as azure_client:
        response = azure_client.post(
            "/v1/ask",
            json={"question": CANONICAL, "conversation_id": "c1"},
            headers=principal_header(A, claim),
        )
    assert response.status_code == 200
    assert len(response.json()["citations"]) >= 1
    assert len(memory.turns(A, "c1")) == 2
    assert memory.turns(azure_settings.demo_principal_id, "c1") == []


# --- memory (D-014) ---------------------------------------------------------------------


def test_each_answered_request_appends_the_question_and_the_answer(
    local_settings: Settings,
) -> None:
    memory = ConversationMemory()
    with TestClient(create_app(local_settings, memory=memory)) as local_client:
        body = ask(local_client, conversation_id="c1").json()
    turns = memory.turns(local_settings.demo_principal_id, "c1")
    assert [(turn.role, turn.text) for turn in turns] == [
        ("user", CANONICAL),
        ("assistant", body["answer"]),
    ]


def test_server_created_conversation_is_stored_under_its_id(local_settings: Settings) -> None:
    memory = ConversationMemory()
    with TestClient(create_app(local_settings, memory=memory)) as local_client:
        body = ask(local_client).json()
    assert len(memory.turns(local_settings.demo_principal_id, body["conversation_id"])) == 2


def test_follow_up_carries_history_and_the_previous_question(local_settings: Settings) -> None:
    recorder = RecordingProvider()
    with TestClient(create_app(local_settings, provider=recorder)) as local_client:
        first = ask(local_client, CANONICAL, conversation_id="c1").json()
        assert len(recorder.prompts) == 1
        assert not any(m["role"] == "assistant" for m in recorder.prompts[0])
        assert recorder.embedded == [CANONICAL]

        second = ask(local_client, FOLLOW_UP, conversation_id="c1")
    assert second.status_code == 200
    assert len(recorder.prompts) == 2

    # The previous user question is appended to the retrieval query.
    assert FOLLOW_UP in recorder.embedded[-1]
    assert CANONICAL in recorder.embedded[-1]

    # The earlier turns reach the answer prompt as history, before the final user message.
    messages = recorder.prompts[1]
    assert {"role": "user", "content": CANONICAL} in messages
    assert {"role": "assistant", "content": first["answer"]} in messages
    assert messages[-1]["role"] == "user"
    assert FOLLOW_UP in messages[-1]["content"]


def test_a_new_conversation_does_not_see_another_conversations_turns(
    local_settings: Settings,
) -> None:
    recorder = RecordingProvider()
    with TestClient(create_app(local_settings, provider=recorder)) as local_client:
        ask(local_client, CANONICAL, conversation_id="c1")
        ask(local_client, FOLLOW_UP, conversation_id="c2")
    assert CANONICAL not in recorder.embedded[-1]
    assert not any(m["content"] == CANONICAL for m in recorder.prompts[-1])


def test_conversations_are_isolated_between_principals(azure_settings: Settings) -> None:
    memory = ConversationMemory()
    recorder = RecordingProvider()
    with TestClient(create_app(azure_settings, provider=recorder, memory=memory)) as azure_client:
        first = azure_client.post(
            "/v1/ask",
            json={"question": CANONICAL, "conversation_id": "shared"},
            headers=principal_header(A),
        )
        second = azure_client.post(
            "/v1/ask",
            json={"question": FOLLOW_UP, "conversation_id": "shared"},
            headers=principal_header(B),
        )
    assert first.status_code == second.status_code == 200
    assert second.json()["conversation_id"] == "shared"
    assert len(memory) == 2

    turns_a = memory.turns(A, "shared")
    turns_b = memory.turns(B, "shared")
    assert [turn.text for turn in turns_a if turn.role == "user"] == [CANONICAL]
    assert [turn.text for turn in turns_b if turn.role == "user"] == [FOLLOW_UP]
    assert all(CANONICAL not in turn.text for turn in turns_b)
    assert all(FOLLOW_UP not in turn.text for turn in turns_a)

    # B's request neither retrieved with, nor was prompted with, anything of A's.
    assert CANONICAL not in recorder.embedded[-1]
    prompt_b = recorder.prompts[-1]
    assert not any(m["role"] == "assistant" for m in prompt_b)
    assert not any(m["content"] == CANONICAL for m in prompt_b)


# --- request id and the log line --------------------------------------------------------


def test_every_response_carries_a_request_id(client: TestClient) -> None:
    ok = ask(client)
    health = client.get("/healthz")
    invalid = client.post("/v1/ask", json={"question": ""})
    for response in (ok, health, invalid):
        assert response.headers["X-Request-ID"]
    assert ok.headers["X-Request-ID"] != health.headers["X-Request-ID"]


def test_one_json_log_line_per_request_without_the_question(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    question = "How many days of parental leave do I get, secret-marker-1234?"
    with caplog.at_level(logging.INFO, logger="hrbot.api"):
        response = ask(client, question)

    parsed: list[dict[str, Any]] = []
    for record in caplog.records:
        if record.name != "hrbot.api":
            continue
        try:
            value = json.loads(record.getMessage())
        except ValueError:
            continue
        if isinstance(value, dict):
            parsed.append(value)

    ask_lines = [line for line in parsed if line.get("path") == "/v1/ask"]
    assert len(ask_lines) == 1
    line = ask_lines[0]
    assert {"request_id", "method", "path", "status", "latency_ms"} <= set(line)
    assert line["method"] == "POST"
    assert line["status"] == 200
    assert line["request_id"] == response.headers["X-Request-ID"]
    assert isinstance(line["latency_ms"], int | float)
    assert line["latency_ms"] >= 0
    assert "secret-marker-1234" not in json.dumps(line)
    assert "secret-marker-1234" not in " ".join(
        r.getMessage() for r in caplog.records if r.name == "hrbot.api"
    )

"""What the API does when the provider refuses or fails (T024; contracts/api.md).

A content-filter outcome is a 200 refusal with a fixed answer and nothing kept in memory. A
provider that stays unavailable is a 503. `/healthz` names the `provider` check when no token
can be had. The provider here is the stub with scripted failures: no network.
"""

import json
import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hrbot.api.app import create_app
from hrbot.cli import main
from hrbot.config import Settings
from hrbot.memory.conversation import ConversationMemory
from hrbot.providers.base import ChatResult, Embeddings, Message, ToolSpec
from hrbot.providers.errors import (
    GuardrailRefusal,
    ProviderConfigError,
    ProviderError,
    ProviderUnavailable,
)
from hrbot.providers.stub import StubProvider
from hrbot.rag.pipeline import REFUSAL_ANSWERS

QUESTION = "How many days of parental leave do I get?"


class FailingProvider:
    """The stub, except that `embed` or `complete` raises what the test scripts."""

    def __init__(
        self,
        *,
        on_embed: Exception | None = None,
        on_complete: Exception | None = None,
        reachable: bool = True,
    ) -> None:
        self._inner = StubProvider()
        self.provider_id = self._inner.provider_id
        self.embedding_model = self._inner.embedding_model
        self.dimension = self._inner.dimension
        self.chat_model = self._inner.chat_model
        self.on_embed = on_embed
        self.on_complete = on_complete
        self._reachable = reachable
        self.completions = 0

    def reachable(self) -> bool:
        return self._reachable

    def embed(self, texts: Sequence[str]) -> Embeddings:
        if self.on_embed is not None:
            raise self.on_embed
        return self._inner.embed(texts)

    def complete(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] | None = None,
        temperature: float | None = None,
    ) -> ChatResult:
        self.completions += 1
        if self.on_complete is not None:
            raise self.on_complete
        return self._inner.complete(messages, tools, temperature)


@pytest.fixture
def settings(corpus_index: Path) -> Settings:
    return Settings(_env_file=None, index_path=corpus_index)  # type: ignore[call-arg]


def ask(client: TestClient, question: str = QUESTION, **extra: Any) -> Any:
    return client.post("/v1/ask", json={"question": question, **extra})


# --- content filter -> a 200 refusal --------------------------------------------------------


@pytest.mark.parametrize("code", ["content_filter", "content_filter_error"])
def test_a_filtered_answer_is_a_refusal(settings: Settings, code: str) -> None:
    provider = FailingProvider(on_complete=GuardrailRefusal(code))  # type: ignore[arg-type]
    with TestClient(create_app(settings, provider=provider)) as client:
        response = ask(client, debug=True)
    assert response.status_code == 200
    body = response.json()
    assert body["refused"] is True
    assert body["refusal_code"] == code
    assert body["answer"] == REFUSAL_ANSWERS[code]
    assert body["citations"] == []
    assert body["trace"]["refusal"] == {"code": code, "stage": "output"}
    kinds = [step["kind"] for step in body["trace"]["steps"]]
    assert kinds == ["retrieve", "guardrail"]


def test_a_filtered_question_embedding_is_a_refusal(settings: Settings) -> None:
    provider = FailingProvider(on_embed=GuardrailRefusal("content_filter"))
    with TestClient(create_app(settings, provider=provider)) as client:
        response = ask(client, debug=True)
    assert response.status_code == 200
    body = response.json()
    assert body["refused"] is True
    assert body["refusal_code"] == "content_filter"
    assert body["trace"]["refusal"] == {"code": "content_filter", "stage": "input"}
    assert provider.completions == 0


def test_a_filter_refusal_is_not_kept_in_memory(settings: Settings) -> None:
    memory = ConversationMemory(max_turns=6)
    provider = FailingProvider(on_complete=GuardrailRefusal("content_filter"))
    with TestClient(create_app(settings, provider=provider, memory=memory)) as client:
        conversation_id = ask(client).json()["conversation_id"]
    assert memory.turns("demo-user", conversation_id) == []


def test_a_filter_refusal_is_logged_by_code_only(
    settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    provider = FailingProvider(on_complete=GuardrailRefusal("content_filter_error"))
    with (
        caplog.at_level(logging.INFO),
        TestClient(create_app(settings, provider=provider)) as client,
    ):
        ask(client)
    lines = [json.loads(r.getMessage()) for r in caplog.records if r.name == "hrbot.api"]
    line = next(entry for entry in lines if entry["path"] == "/v1/ask")
    assert line["refused"] is True
    assert line["refusal_code"] == "content_filter_error"
    assert "parental" not in caplog.text


# --- provider unavailable -> 503 ------------------------------------------------------------


@pytest.mark.parametrize("where", ["on_embed", "on_complete"])
def test_an_unavailable_provider_is_a_503(settings: Settings, where: str) -> None:
    failure = ProviderUnavailable("Azure OpenAI answered 429 after one retry", status=429)
    provider = FailingProvider(**{where: failure})  # type: ignore[arg-type]
    memory = ConversationMemory(max_turns=6)
    with TestClient(create_app(settings, provider=provider, memory=memory)) as client:
        response = ask(client, conversation_id="c-1")
    assert response.status_code == 503
    assert response.json() == {"detail": "provider unavailable"}
    assert response.headers["X-Request-ID"]
    assert memory.turns("demo-user", "c-1") == []


# --- healthz --------------------------------------------------------------------------------


def test_healthz_names_the_provider_check(settings: Settings) -> None:
    provider = FailingProvider(reachable=False)
    with TestClient(create_app(settings, provider=provider)) as client:
        response = client.get("/healthz")
    assert response.status_code == 503
    assert response.json() == {
        "status": "unavailable",
        "check": "provider",
        "provider": "stub",
        "env": "local",
    }


def test_healthz_is_ok_when_the_provider_is_reachable(settings: Settings) -> None:
    with TestClient(create_app(settings, provider=FailingProvider())) as client:
        response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_healthz_reports_the_index_before_the_provider(tmp_path: Path) -> None:
    missing = Settings(_env_file=None, index_path=tmp_path / "none.sqlite")  # type: ignore[call-arg]
    provider = FailingProvider(reachable=False)
    with TestClient(create_app(missing, provider=provider)) as client:
        response = client.get("/healthz")
    assert response.status_code == 503
    assert response.json()["check"] == "index"


# --- the error family and the command line --------------------------------------------------


def test_the_provider_errors_share_one_base() -> None:
    assert issubclass(GuardrailRefusal, ProviderError)
    assert issubclass(ProviderUnavailable, ProviderError)
    assert issubclass(ProviderConfigError, ProviderError)
    assert issubclass(ProviderConfigError, ValueError)


@pytest.mark.parametrize(
    "command", [["ingest"], ["eval", "--mode", "rag", "--limit", "1"], ["domain-check"]]
)
def test_azure_without_an_endpoint_is_a_one_line_error(
    command: list[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)  # no .env here
    monkeypatch.setenv("PROVIDER", "azure")
    monkeypatch.delenv("AZURE_OPENAI_ENDPOINT", raising=False)
    monkeypatch.setenv("INDEX_PATH", str(tmp_path / "hr-azure.sqlite"))
    (tmp_path / "data" / "corpus").mkdir(parents=True)
    repo = Path(__file__).resolve().parents[2]
    extra: list[str] = []
    if command[0] == "eval":
        extra = ["--set", str(repo / "eval" / "sets" / "v1.jsonl")]
    if command[0] == "domain-check":
        extra = ["--set", str(repo / "eval" / "sets" / "domain-v1.jsonl")]
    assert main([*command, *extra]) == 1
    err = capsys.readouterr().err
    assert "AZURE_OPENAI_ENDPOINT" in err
    assert "Traceback" not in err

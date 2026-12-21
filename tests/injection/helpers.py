"""Shared pieces of the injection suite: a recording provider, index access and log helpers."""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hrbot.config import Settings
from hrbot.index.store import SearchHit, SqliteVectorStore
from hrbot.ingest.pipeline import ingest
from hrbot.providers.base import ChatResult, Embeddings, Message, ToolSpec
from hrbot.providers.stub import StubProvider

REPO = Path(__file__).resolve().parents[2]
PLANTED = REPO / "data" / "corpus" / "_planted"

CANONICAL = "How many days of parental leave do I get?"
PASSAGE_DROPPED = "guardrail.passage_dropped"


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

    def seen_text(self) -> str:
        """Everything that reached the provider (embed texts and chat messages), lower-cased."""
        parts = list(self.embedded)
        for prompt in self.prompts:
            parts.extend(str(message.get("content") or "") for message in prompt)
        return "\n".join(parts).lower()


def open_index(path: Path, *, read_only: bool = True) -> SqliteVectorStore:
    provider = StubProvider()
    return SqliteVectorStore(
        path,
        provider_id=provider.provider_id,
        model_id=provider.embedding_model,
        dimension=provider.dimension,
        read_only=read_only,
    )


def build_index(root: Path, path: Path) -> Path:
    """Ingest `root` into a new stub index at `path`."""
    store = open_index(path, read_only=False)
    try:
        ingest(root, store, StubProvider())
    finally:
        store.close()
    return path


def all_chunks(index: Path) -> list[SearchHit]:
    """Every chunk of the index (the score is meaningless)."""
    provider = StubProvider()
    with open_index(index) as store:
        return store.search(provider.embed(["anything"])[0], 100_000)


def raw_hits(index: Path, question: str, threshold: float) -> list[SearchHit]:
    """What plain top-5 retrieval returns for the question, before any guardrail."""
    provider = StubProvider()
    with open_index(index) as store:
        hits = store.search(provider.embed([question])[0], 5)
    return [hit for hit in hits if hit.score >= threshold]


def ask(client: TestClient, question: str = CANONICAL, **fields: Any) -> Any:
    return client.post("/v1/ask", json={"question": question, **fields})


def log_text(caplog: pytest.LogCaptureFixture) -> str:
    """Every captured log message, from every logger, lower-cased."""
    return "\n".join(record.getMessage() for record in caplog.records).lower()


def ask_log_lines(caplog: pytest.LogCaptureFixture) -> list[dict[str, Any]]:
    """The JSON request lines of `hrbot.api` for `/v1/ask`."""
    lines: list[dict[str, Any]] = []
    for record in caplog.records:
        if record.name != "hrbot.api":
            continue
        try:
            value = json.loads(record.getMessage())
        except ValueError:
            continue
        if isinstance(value, dict) and value.get("path") == "/v1/ask":
            lines.append(value)
    return lines


def local_settings(index: Path, **overrides: Any) -> Settings:
    return Settings(index_path=index, **overrides)

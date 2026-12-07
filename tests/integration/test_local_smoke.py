"""SC-001: the app on the stub provider answers the canonical question with a citation."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from hrbot.api.app import create_app

from hrbot.config import Settings

CANONICAL = "How many days of parental leave do I get?"


@pytest.fixture
def client(corpus_index: Path) -> Iterator[TestClient]:
    with TestClient(create_app(Settings(index_path=corpus_index))) as test_client:
        yield test_client


def test_local_smoke_healthz_then_canonical_question(client: TestClient) -> None:
    health = client.get("/healthz")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    response = client.post("/v1/ask", json={"question": CANONICAL})
    assert response.status_code == 200
    body = response.json()
    assert body["answer"].strip()
    assert len(body["citations"]) >= 1
    assert body["refused"] is False
    assert body["conversation_id"]

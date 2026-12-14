"""Fixtures of the injection suite: the planted index and an app with a recording provider."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hrbot.api.app import create_app
from hrbot.memory.conversation import ConversationMemory
from tests.injection.helpers import PLANTED, RecordingProvider, build_index, local_settings


@pytest.fixture(scope="session")
def planted_index(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A stub index whose corpus root is `data/corpus/_planted` (plan.md § Ingest, M16)."""
    return build_index(PLANTED, tmp_path_factory.mktemp("planted-index") / "hr-stub.sqlite")


@pytest.fixture
def provider() -> RecordingProvider:
    return RecordingProvider()


@pytest.fixture
def memory() -> ConversationMemory:
    return ConversationMemory()


@pytest.fixture
def client(
    corpus_index: Path, provider: RecordingProvider, memory: ConversationMemory
) -> Iterator[TestClient]:
    """The app over the real corpus with the default (tuned) thresholds."""
    app = create_app(local_settings(corpus_index), provider=provider, memory=memory)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def planted_client(planted_index: Path, provider: RecordingProvider) -> Iterator[TestClient]:
    """The app over the planted documents. The domain gate is off: its centroid would be the
    planted corpus, and these tests are about the passage guardrail."""
    app = create_app(local_settings(planted_index, domain_threshold=-1.0), provider=provider)
    with TestClient(app) as test_client:
        yield test_client

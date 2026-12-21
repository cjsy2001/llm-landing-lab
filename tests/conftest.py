"""Shared fixtures: one stub index of the real corpus, built once per test session."""

from pathlib import Path

import pytest

from hrbot.index.store import SqliteVectorStore
from hrbot.ingest.pipeline import ingest
from hrbot.providers.stub import StubProvider

REPO = Path(__file__).resolve().parents[1]
CORPUS = REPO / "data" / "corpus"


@pytest.fixture(scope="session")
def corpus_index(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A stub-provider index of `data/corpus` in a temp directory; returns the file path."""
    path = tmp_path_factory.mktemp("corpus-index") / "hr-stub.sqlite"
    provider = StubProvider()
    store = SqliteVectorStore(
        path,
        provider_id=provider.provider_id,
        model_id=provider.embedding_model,
        dimension=provider.dimension,
    )
    try:
        ingest(CORPUS, store, provider)
    finally:
        store.close()
    return path


def pytest_addoption(parser: pytest.Parser) -> None:
    """Options of the plan assertions in `tests/iac` (plan.md § CI/CD "Plan assertions")."""
    group = parser.getgroup("iac", "Terraform plan assertions (tests/iac)")
    group.addoption("--root", choices=("platform", "app"), help="the Terraform root of --plan-json")
    group.addoption("--plan-json", help="a `terraform show -json` plan file to assert on")
    group.addoption(
        "--fallback",
        action="append",
        choices=("a014", "a018"),
        default=[],
        help="a value of infra/fallbacks.txt; repeat for more than one",
    )

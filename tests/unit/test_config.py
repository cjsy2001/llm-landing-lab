"""Settings: every variable of plan.md § Azure resources ("Runtime settings", "Other settings")."""

from pathlib import Path

import pytest
from hrbot.config import Settings

from hrbot import config

ENV_NAMES = [
    "ENV",
    "PROVIDER",
    "AZURE_OPENAI_ENDPOINT",
    "AZURE_OPENAI_CHAT_DEPLOYMENT",
    "AZURE_OPENAI_EMBED_DEPLOYMENT",
    "AZURE_CLIENT_ID",
    "APPLICATIONINSIGHTS_CONNECTION_STRING",
    "INDEX_PATH",
    "RELEVANCE_THRESHOLD",
    "DOMAIN_THRESHOLD",
    "TEMPERATURE",
    "MEMORY_MAX_TURNS",
    "AGENT_MAX_STEPS",
    "DEMO_PRINCIPAL_ID",
    "DEMO_EMPLOYEE_ID",
]

# Settings whose default never changes after this task: (variable, local default).
FIXED_DEFAULTS = [
    ("ENV", "local"),
    ("PROVIDER", "stub"),
    ("AZURE_OPENAI_ENDPOINT", None),
    ("AZURE_OPENAI_CHAT_DEPLOYMENT", "chat"),
    ("AZURE_OPENAI_EMBED_DEPLOYMENT", "embed"),
    ("AZURE_CLIENT_ID", None),
    ("APPLICATIONINSIGHTS_CONNECTION_STRING", None),
    ("TEMPERATURE", 0),
    ("MEMORY_MAX_TURNS", 6),
    ("AGENT_MAX_STEPS", 6),
    ("DEMO_PRINCIPAL_ID", "demo-user"),
    ("DEMO_EMPLOYEE_ID", "E-1001"),
]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)


def load(**env: str) -> Settings:
    """Settings from the process environment only; a developer's .env never leaks into a test."""
    return Settings(_env_file=None, **env)  # type: ignore[call-arg]


def test_every_plan_variable_is_a_field() -> None:
    fields = {name.upper() for name in Settings.model_fields}
    assert fields == set(ENV_NAMES)


@pytest.mark.parametrize(("name", "default"), FIXED_DEFAULTS)
def test_fixed_defaults(name: str, default: object) -> None:
    assert getattr(load(), name.lower()) == default


def test_index_path_default_is_per_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    assert load().index_path == Path("data/index/hr-stub.sqlite")
    monkeypatch.setenv("PROVIDER", "azure")
    assert load().index_path == Path("data/index/hr-azure.sqlite")


def test_index_path_can_be_overridden(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INDEX_PATH", "/tmp/other.sqlite")  # noqa: S108
    assert load().index_path == Path("/tmp/other.sqlite")  # noqa: S108


@pytest.mark.parametrize("provider", ["stub", "azure"])
def test_thresholds_default_per_provider(monkeypatch: pytest.MonkeyPatch, provider: str) -> None:
    # The values are tuned by later tasks (T014, T020, T023, T044), so this test pins where
    # they come from and their range, not the numbers themselves (analysis finding L51).
    monkeypatch.setenv("PROVIDER", provider)
    settings = load()
    assert settings.relevance_threshold == config.RELEVANCE_THRESHOLD_DEFAULTS[provider]
    assert settings.domain_threshold == config.DOMAIN_THRESHOLD_DEFAULTS[provider]
    assert isinstance(settings.relevance_threshold, float)
    assert isinstance(settings.domain_threshold, float)
    assert -1.0 <= settings.relevance_threshold <= 1.0
    assert -1.0 <= settings.domain_threshold <= 1.0


def test_threshold_defaults_cover_exactly_the_providers() -> None:
    assert set(config.RELEVANCE_THRESHOLD_DEFAULTS) == {"stub", "azure"}
    assert set(config.DOMAIN_THRESHOLD_DEFAULTS) == {"stub", "azure"}


def test_thresholds_can_be_overridden(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RELEVANCE_THRESHOLD", "0.33")
    monkeypatch.setenv("DOMAIN_THRESHOLD", "0.05")
    settings = load()
    assert settings.relevance_threshold == pytest.approx(0.33)
    assert settings.domain_threshold == pytest.approx(0.05)


def test_environment_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENV", "azure")
    monkeypatch.setenv("PROVIDER", "azure")
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://example.invalid/openai/v1/")
    monkeypatch.setenv("AGENT_MAX_STEPS", "3")
    settings = load()
    assert settings.env == "azure"
    assert settings.provider == "azure"
    assert settings.azure_openai_endpoint == "https://example.invalid/openai/v1/"
    assert settings.agent_max_steps == 3


def test_unknown_provider_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROVIDER", "other")
    with pytest.raises(ValueError, match="provider"):
        load()


def test_empty_optional_values_are_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    # .env.example ships `AZURE_CLIENT_ID=`: an empty value means "not set".
    monkeypatch.setenv("AZURE_CLIENT_ID", "")
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "")
    monkeypatch.setenv("APPLICATIONINSIGHTS_CONNECTION_STRING", "")
    settings = load()
    assert settings.azure_client_id is None
    assert settings.azure_openai_endpoint is None
    assert settings.applicationinsights_connection_string is None


def test_no_secret_fields() -> None:
    forbidden = ("key", "secret", "password", "token", "credential")
    for name in Settings.model_fields:
        assert not any(word in name.lower() for word in forbidden), name


def test_chat_temperature_follows_a031(monkeypatch: pytest.MonkeyPatch) -> None:
    # verification.md A-031 (failed): gpt-5.4-mini takes no `temperature`, so the Azure
    # provider gets None (the parameter is omitted) and reports record "default".
    stub = load()
    assert stub.chat_temperature == 0
    assert stub.temperature_label == 0
    monkeypatch.setenv("PROVIDER", "azure")
    azure = load()
    assert azure.temperature == 0
    assert azure.chat_temperature is None
    assert azure.temperature_label == "default"


def test_get_settings_is_cached() -> None:
    config.get_settings.cache_clear()
    assert config.get_settings() is config.get_settings()
    config.get_settings.cache_clear()

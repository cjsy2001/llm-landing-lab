"""Runtime settings (plan.md § Azure resources: "Runtime settings" and "Other settings").

Every value comes from the environment or a local `.env` file. None of them is a secret:
Azure OpenAI is reached with a managed identity, never with a key.
"""

from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ProviderName = Literal["stub", "azure"]

# Per-provider defaults. Later tasks tune them on the `dev` split of the eval and domain sets:
# the stub values in T014/T020 (relevance) and T023 (domain), the Azure values in T044.
# Stub relevance (T020): on the 10 `dev` cases the retrieval hit rate is 10/10 for every
# threshold from 0.0 to 0.30 and falls from 0.35, so 0.10 is kept (nothing measured gains from
# a higher value).
# Azure relevance (T044, text-embedding-3-small, measured 2026-12-21): on the 10 `dev` cases
# every expected source that reaches the top 5 scores 0.483 to 0.749, and the best chunk of the
# six off-topic `dev` questions of the domain set scores 0.057 to 0.283. 0.35 lies between the
# two: it keeps every one of those sources and all five chunks, and gives an off-topic question
# no passage.
RELEVANCE_THRESHOLD_DEFAULTS: dict[str, float] = {"stub": 0.10, "azure": 0.35}
# HR-domain gate: a threshold of -1.0 would mean the similarity signal never refuses.
# Stub (T023): on the `dev` half of eval/sets/domain-v1.jsonl the six on-topic questions have a
# centroid similarity of 0.166 to 0.519 and the six off-topic ones -0.172 to 0.154, so 0.16 is
# the largest value, to two decimals, at which no on-topic `dev` question is refused.
# Azure (T044, measured 2026-12-21): the six on-topic questions have a centroid similarity of
# 0.404 to 0.546 and the six off-topic ones -0.028 to 0.234, so 0.40 by the same rule.
DOMAIN_THRESHOLD_DEFAULTS: dict[str, float] = {"stub": 0.16, "azure": 0.40}

_OPTIONAL_TEXT = (
    "azure_openai_endpoint",
    "azure_client_id",
    "applicationinsights_connection_string",
)


class Settings(BaseSettings):
    """The application's settings. Field names are the environment variable names, lower-cased."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Runtime settings: the container app sets exactly these seven.
    env: str = "local"
    provider: ProviderName = "stub"
    azure_openai_endpoint: str | None = None
    azure_openai_chat_deployment: str = "chat"
    azure_openai_embed_deployment: str = "embed"
    azure_client_id: str | None = None
    applicationinsights_connection_string: str | None = None

    # Other settings: the defaults below apply in Azure and locally.
    # The first three depend on `PROVIDER`; `_per_provider_defaults` fills them in, so the
    # defaults written here (the stub's) are only what a type checker sees.
    index_path: Path = Path("data/index/hr-stub.sqlite")
    relevance_threshold: float = RELEVANCE_THRESHOLD_DEFAULTS["stub"]
    domain_threshold: float = DOMAIN_THRESHOLD_DEFAULTS["stub"]
    temperature: float = 0.0
    memory_max_turns: int = 6
    agent_max_steps: int = 6
    demo_principal_id: str = "demo-user"
    demo_employee_id: str = "E-1001"

    @model_validator(mode="before")
    @classmethod
    def _per_provider_defaults(cls, data: Any) -> Any:
        """Fill the three settings whose default depends on `PROVIDER`."""
        if not isinstance(data, dict):
            return data
        values = {str(key).lower(): value for key, value in data.items()}
        provider = str(values.get("provider", "stub"))
        if provider not in RELEVANCE_THRESHOLD_DEFAULTS:
            return values  # the `provider` field rejects the value with its own message
        values.setdefault("index_path", Path(f"data/index/hr-{provider}.sqlite"))
        values.setdefault("relevance_threshold", RELEVANCE_THRESHOLD_DEFAULTS[provider])
        values.setdefault("domain_threshold", DOMAIN_THRESHOLD_DEFAULTS[provider])
        return values

    @field_validator(*_OPTIONAL_TEXT, mode="before")
    @classmethod
    def _empty_is_unset(cls, value: Any) -> Any:
        """`.env.example` ships `AZURE_CLIENT_ID=`: an empty value means "not set"."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def chat_temperature(self) -> float | None:
        """The `temperature` to pass to the chat provider, or None to omit the parameter.

        gpt-5.4-mini takes no `temperature` (verification.md A-031, failed), so the Azure
        provider never gets one; the stub gets `TEMPERATURE`.
        """
        return None if self.provider == "azure" else self.temperature

    @property
    def temperature_label(self) -> float | str:
        """What an eval report records as `params.temperature`."""
        value = self.chat_temperature
        return "default" if value is None else value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """The process-wide settings, read once."""
    return Settings()

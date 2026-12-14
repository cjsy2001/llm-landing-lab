"""Chat and embedding providers behind one interface."""

from typing import TYPE_CHECKING

from hrbot.config import Settings
from hrbot.providers.base import (
    ChatProvider,
    ChatResult,
    EmbeddingProvider,
    Embeddings,
    Message,
    ToolCall,
    ToolSpec,
    Usage,
)
from hrbot.providers.errors import (
    GuardrailRefusal,
    ProviderConfigError,
    ProviderError,
    ProviderUnavailable,
)
from hrbot.providers.stub import StubProvider

if TYPE_CHECKING:
    from hrbot.providers.azure_openai import AzureOpenAIProvider

__all__ = [
    "ChatProvider",
    "ChatResult",
    "EmbeddingProvider",
    "Embeddings",
    "GuardrailRefusal",
    "Message",
    "ProviderConfigError",
    "ProviderError",
    "ProviderUnavailable",
    "StubProvider",
    "ToolCall",
    "ToolSpec",
    "Usage",
    "get_provider",
]


def get_provider(settings: Settings) -> "StubProvider | AzureOpenAIProvider":
    """The provider `PROVIDER` selects. It serves both the chat and the embedding interface.

    The Azure module is imported only when asked for, so the stub path never loads the SDKs.
    """
    if settings.provider == "stub":
        return StubProvider()
    from hrbot.providers.azure_openai import AzureOpenAIProvider

    return AzureOpenAIProvider.from_settings(settings)

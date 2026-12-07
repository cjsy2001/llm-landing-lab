"""Chat and embedding providers behind one interface."""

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
from hrbot.providers.stub import StubProvider

__all__ = [
    "ChatProvider",
    "ChatResult",
    "EmbeddingProvider",
    "Embeddings",
    "Message",
    "StubProvider",
    "ToolCall",
    "ToolSpec",
    "Usage",
    "get_provider",
]


def get_provider(settings: Settings) -> StubProvider:
    """The provider `PROVIDER` selects. It serves both the chat and the embedding interface."""
    if settings.provider == "stub":
        return StubProvider()
    raise NotImplementedError("PROVIDER=azure is not available yet; use PROVIDER=stub")

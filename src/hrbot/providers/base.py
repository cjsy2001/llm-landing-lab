"""The provider interface: one shape for the stub and for Azure OpenAI.

See plan.md § Provider interface.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

import numpy as np
from numpy.typing import NDArray

Message = Mapping[str, Any]
"""A chat message in the Chat Completions shape: `role`, `content`, and for tools `tool_call_id`."""

ToolSpec = Mapping[str, Any]
"""A tool definition in the Chat Completions shape: `{"type": "function", "function": {...}}`."""

Embeddings = NDArray[np.float32]


@dataclass(frozen=True)
class ToolCall:
    """One tool call the model asked for."""

    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class Usage:
    """Token usage of one call, recorded into the trace."""

    prompt_tokens: int = 0
    completion_tokens: int = 0


@dataclass(frozen=True)
class ChatResult:
    """The outcome of one chat call: an answer, or the tool calls to run first."""

    content: str | None
    model: str
    tool_calls: tuple[ToolCall, ...] = ()
    usage: Usage = field(default_factory=Usage)
    finish_reason: str = "stop"


@runtime_checkable
class ChatProvider(Protocol):
    """Answers a conversation, optionally asking for tool calls."""

    chat_model: str

    def complete(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] | None = None,
        temperature: float | None = None,
    ) -> ChatResult:
        """Run one chat call. `temperature=None` leaves the parameter out of the request."""
        ...


@runtime_checkable
class EmbeddingProvider(Protocol):
    """Turns texts into vectors.

    An index records `provider_id`, `embedding_model` and `dimension` and refuses another provider.
    """

    provider_id: str
    embedding_model: str
    dimension: int

    def embed(self, texts: Sequence[str]) -> Embeddings:
        """One row per text, shape `(len(texts), dimension)`, dtype float32."""
        ...

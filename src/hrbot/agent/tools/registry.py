"""The tool registry, and the `search_hr_docs` tool (plan.md § Agent loop).

A tool is a Chat Completions function spec plus a handler. The handler gets only the arguments
its spec declares, and a `ToolContext` that the server builds: the index, the embedder, the
settings and the authenticated caller. Nothing the model writes can change the context.

A handler never raises for a bad argument. It returns a `ToolOutput` whose text starts with
`Error:`, which the model reads and can correct.
"""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from hrbot.api.principal import Principal
from hrbot.config import Settings
from hrbot.guardrails.injection import detect
from hrbot.index.store import SearchHit, VectorStore
from hrbot.providers.base import EmbeddingProvider, ToolSpec
from hrbot.providers.errors import GuardrailRefusal
from hrbot.rag.retrieve import search

MAX_QUERY_CHARS = 500


@dataclass(frozen=True)
class ToolContext:
    """What the server gives a tool. The caller comes from `api/principal.py`, never the model."""

    store: VectorStore
    provider: EmbeddingProvider
    settings: Settings
    principal: Principal


@dataclass(frozen=True)
class ToolOutput:
    """What a tool returned.

    `hits` is set by a retrieval tool (an empty tuple when it found nothing); the loop numbers
    the passages and writes the tool message itself. Any other tool sets `text`. `grounds` says
    that the text is a fact an answer may rest on without a passage (a leave balance).
    """

    text: str = ""
    hits: tuple[SearchHit, ...] | None = None
    sub_query: str | None = None
    grounds: bool = False


Handler = Callable[[dict[str, Any], ToolContext], ToolOutput]


@dataclass(frozen=True)
class Tool:
    """A function the model may call."""

    name: str
    spec: ToolSpec
    handler: Handler

    @property
    def parameters(self) -> frozenset[str]:
        """The argument names the spec declares; every other argument is dropped."""
        function = self.spec.get("function") or {}
        properties = (function.get("parameters") or {}).get("properties") or {}
        return frozenset(str(name) for name in properties)


class ToolRegistry:
    """The tools of one request, by name."""

    def __init__(self, tools: Iterable[Tool] = ()) -> None:
        self._tools: dict[str, Tool] = {tool.name: tool for tool in tools}

    def get(self, name: str) -> Tool:
        """The tool called `name`; `KeyError` if there is none."""
        return self._tools[name]

    def find(self, name: str) -> Tool | None:
        """The tool called `name`, or None."""
        return self._tools.get(name)

    def with_tool(self, tool: Tool) -> "ToolRegistry":
        """A new registry with `tool` added (or replaced)."""
        return ToolRegistry([*self._tools.values(), tool])

    def specs(self) -> list[ToolSpec]:
        """The specs to offer to the model."""
        return [tool.spec for tool in self._tools.values()]

    def names(self) -> list[str]:
        """The tool names, in registration order."""
        return list(self._tools)


SEARCH_SPEC: Mapping[str, Any] = {
    "type": "function",
    "function": {
        "name": "search_hr_docs",
        "description": (
            "Search the HR policy documents. Returns numbered passages. "
            "Search for one fact at a time."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "What to look for, in the words a policy would use.",
                }
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
}


def search_hr_docs(args: dict[str, Any], context: ToolContext) -> ToolOutput:
    """RAG retrieval for one sub-query: top-k above the relevance threshold.

    A query that matches an injection rule is not embedded and not searched.
    """
    query = args.get("query")
    if not isinstance(query, str) or not query.strip():
        return ToolOutput(text="Error: `query` must be a non-empty string.")
    query = query.strip()[:MAX_QUERY_CHARS]
    if detect(query) is not None:
        return ToolOutput(text="Error: the query was rejected.")
    try:
        vector = context.provider.embed([query])[0]
    except GuardrailRefusal:
        return ToolOutput(text="Error: the query was rejected.")
    hits = search(vector, store=context.store, threshold=context.settings.relevance_threshold)
    return ToolOutput(hits=tuple(hits), sub_query=query)


def default_registry() -> ToolRegistry:
    """The two tools of plan.md § Agent loop: `search_hr_docs` and `get_leave_balance`."""
    from hrbot.agent.tools.leave_balance import LEAVE_BALANCE_SPEC, get_leave_balance

    return ToolRegistry(
        [
            Tool("search_hr_docs", SEARCH_SPEC, search_hr_docs),
            Tool("get_leave_balance", LEAVE_BALANCE_SPEC, get_leave_balance),
        ]
    )

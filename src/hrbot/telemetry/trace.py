"""The Trace returned with `debug: true` (data-model.md § Trace; contracts/api.md)."""

from typing import Any, Literal

from pydantic import BaseModel, Field


class Tokens(BaseModel):
    """Token usage of one LLM call."""

    prompt: int
    completion: int


class ToolTrace(BaseModel):
    """A tool call: its name, its arguments and a redacted form of the result."""

    name: str
    args: dict[str, Any]
    result_redacted: str


class TraceStep(BaseModel):
    """One step of a request: a retrieval, a tool call, an LLM call or a guardrail check."""

    kind: Literal["retrieve", "tool", "llm", "guardrail"]
    sub_query: str | None = None
    chunk_ids: list[str] = Field(default_factory=list)
    tool: ToolTrace | None = None
    tokens: Tokens | None = None
    model: str | None = None


class Refusal(BaseModel):
    """Why and where a guardrail refused the request."""

    code: Literal["injection", "off_topic", "content_filter", "content_filter_error"]
    stage: Literal["input", "passage", "output"]


class Trace(BaseModel):
    """What happened while answering one request."""

    request_id: str
    mode: Literal["rag", "agentic"]
    latency_ms: int
    steps: list[TraceStep]
    refusal: Refusal | None = None

"""One request through the agent loop (plan.md § Agent loop, § Guardrails; D-007).

`mode=agentic`: the model gets the registry's tools and calls them until it can answer. The
order is fixed, and the first four steps are the ones of the RAG pipeline:

1. the injection rules on the question: a match refuses the request before any provider call;
2. stored turns that match a rule are left out of the conversation;
3. one embedding of the question (with the previous user question, D-014);
4. the HR-domain gate on that text and that embedding;
5. up to `AGENT_MAX_STEPS` model turns with tools. Each tool call runs on the server with the
   arguments its spec declares and nothing else. Every result passes the passage guardrail
   before it re-enters the context: an injected passage is dropped and logged, any other
   injected tool text is withheld, and a sub-query that matches a rule is not searched;
6. if the model still asks for tools after the last turn, one call without tools forces the
   answer (the synthesis turn).

The answer is kept only if it rests on something: at least one valid `[n]` marker of a passage
the model was given, or a result of a data tool (a leave balance has no passage to cite).
Otherwise it is the fixed "I don't know" answer. Citations are the passages the answer marks.

Each model turn, each hop (a search) and each tool call is a `TraceStep`; sub-queries, tool
arguments and tool results are PII-redacted before they enter a step. Nothing here logs the
question, a passage, a tool result or an answer. A `ProviderUnavailable` is not handled here:
the API turns it into a 503.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from hrbot.agent import planner
from hrbot.agent.tools.registry import Tool, ToolContext, ToolOutput, ToolRegistry, default_registry
from hrbot.api.principal import Principal
from hrbot.config import Settings
from hrbot.guardrails.domain import DomainGate, DomainVerdict
from hrbot.guardrails.injection import detect
from hrbot.guardrails.pii import redact
from hrbot.index.store import SearchHit, VectorStore
from hrbot.memory.conversation import Turn
from hrbot.providers.base import ChatResult, ToolCall
from hrbot.providers.errors import GuardrailRefusal
from hrbot.rag.answer import IDK_ANSWER, Citation, resolve_citations
from hrbot.rag.pipeline import (
    REFUSAL_ANSWERS,
    Provider,
    clean_history,
    guard_passages,
    log_refusal,
)
from hrbot.rag.retrieve import build_query
from hrbot.telemetry.trace import Tokens, ToolTrace, TraceStep

UNKNOWN_TOOL = "Error: unknown tool. Use only the tools you were given."
WITHHELD_IN_TRACE = "[withheld]"


@dataclass(frozen=True)
class AgentResult:
    """What one agentic request produced, and what the guardrails did on the way."""

    text: str
    citations: tuple[Citation, ...] = ()
    hits: tuple[SearchHit, ...] = ()  # the passages the model was given; `[n]` is hits[n - 1]
    dropped: tuple[SearchHit, ...] = ()  # the passages an injection rule removed
    steps: tuple[TraceStep, ...] = ()
    refused: bool = False
    refusal_code: str | None = None
    refusal_stage: str | None = None
    domain: DomainVerdict | None = None


class _Run:
    """The state of one request: the conversation, the numbered passages and the trace."""

    def __init__(self, registry: ToolRegistry, context: ToolContext) -> None:
        self.registry = registry
        self.context = context
        self.hits: list[SearchHit] = []
        self.dropped: list[SearchHit] = []
        self.steps: list[TraceStep] = []
        self.grounded_by_tool = False

    def llm_step(self, result: ChatResult) -> None:
        usage = result.usage
        self.steps.append(
            TraceStep(
                kind="llm",
                model=result.model,
                tokens=Tokens(prompt=usage.prompt_tokens, completion=usage.completion_tokens),
            )
        )

    def call(self, call: ToolCall) -> str:
        """Run one tool call and return the text of its tool message."""
        tool = self.registry.find(call.name)
        if tool is None:
            self._tool_step(redact(call.name)[:64], {}, UNKNOWN_TOOL)
            return UNKNOWN_TOOL
        # Only the declared arguments: an `employee_id` the model adds stops here.
        args = {name: value for name, value in call.arguments.items() if name in tool.parameters}
        output = tool.handler(args, self.context)
        if output.hits is not None:
            return self._passages(output)
        return self._text(tool, args, output)

    def _passages(self, output: ToolOutput) -> str:
        """A hop: guard the passages, number the new ones and build the tool message."""
        retrieved = output.hits or ()
        kept, dropped = guard_passages(retrieved)
        self.steps.append(
            TraceStep(
                kind="retrieve",
                sub_query=redact(output.sub_query) if output.sub_query is not None else None,
                chunk_ids=[hit.chunk_id for hit in retrieved],
            )
        )
        known = {hit.chunk_id for hit in self.dropped}
        new_dropped = [hit for hit in dropped if hit.chunk_id not in known]
        if new_dropped:
            self.dropped.extend(new_dropped)
        if dropped:
            self.steps.append(
                TraceStep(kind="guardrail", chunk_ids=[hit.chunk_id for hit in dropped])
            )
        seen = {hit.chunk_id for hit in self.hits}
        new = [hit for hit in kept if hit.chunk_id not in seen]
        block = planner.passages_block(new, first_number=len(self.hits) + 1)
        self.hits.extend(new)
        return block

    def _text(self, tool: Tool, args: dict[str, Any], output: ToolOutput) -> str:
        """A tool result that is not passages: withheld if an injection rule matches it."""
        if detect(output.text) is not None:
            self._tool_step(tool.name, args, WITHHELD_IN_TRACE)
            self.steps.append(TraceStep(kind="guardrail"))
            return planner.WITHHELD
        if output.grounds:
            self.grounded_by_tool = True
        self._tool_step(tool.name, args, output.text)
        return output.text

    def _tool_step(self, name: str, args: dict[str, Any], result: str) -> None:
        shown = {
            key: redact(value) if isinstance(value, str) else value for key, value in args.items()
        }
        self.steps.append(
            TraceStep(
                kind="tool", tool=ToolTrace(name=name, args=shown, result_redacted=redact(result))
            )
        )


def _refusal(
    code: str,
    stage: str,
    *,
    domain: DomainVerdict | None = None,
    state: _Run | None = None,
) -> AgentResult:
    log_refusal(code, stage)
    steps = [*(state.steps if state else ()), TraceStep(kind="guardrail")]
    return AgentResult(
        text=REFUSAL_ANSWERS[code],
        refused=True,
        refusal_code=code,
        refusal_stage=stage,
        domain=domain,
        hits=tuple(state.hits) if state else (),
        dropped=tuple(state.dropped) if state else (),
        steps=tuple(steps),
    )


def run(
    question: str,
    *,
    store: VectorStore,
    provider: Provider,
    settings: Settings,
    gate: DomainGate,
    principal: Principal,
    history: Sequence[Turn] = (),
    registry: ToolRegistry | None = None,
) -> AgentResult:
    """Answer `question` with tools, or refuse it, with every guardrail applied."""
    if detect(question) is not None:
        return _refusal("injection", "input")

    turns = clean_history(history)
    previous = next((turn.text for turn in reversed(turns) if turn.role == "user"), None)
    query = build_query(question, previous)
    try:
        vector = provider.embed([query])[0]
    except GuardrailRefusal as refusal:
        return _refusal(refusal.code, "input")
    verdict = gate.check(query, vector)
    if not verdict.allowed:
        return _refusal("off_topic", "input", domain=verdict)

    registry = registry if registry is not None else default_registry()
    state = _Run(registry, ToolContext(store, provider, settings, principal))
    messages = planner.first_messages(question, turns)
    temperature = settings.chat_temperature
    specs = registry.specs()

    text: str | None = None
    try:
        for _ in range(max(0, settings.agent_max_steps)):
            result = provider.complete(messages, tools=specs, temperature=temperature)
            state.llm_step(result)
            if not result.tool_calls:
                text = (result.content or "").strip()
                break
            messages.append(planner.assistant_message(result.content, result.tool_calls))
            for call in result.tool_calls:
                messages.append(planner.tool_message(call, state.call(call)))
        else:
            # The cap is reached and the model still wants tools: it must answer now.
            result = provider.complete(messages, temperature=temperature)
            state.llm_step(result)
            text = (result.content or "").strip()
    except GuardrailRefusal as refusal:
        return _refusal(refusal.code, "output", domain=verdict, state=state)

    citations = resolve_citations(text, state.hits) if text else ()
    if not text or not (citations or state.grounded_by_tool):
        text, citations = IDK_ANSWER, ()
    return AgentResult(
        text=text,
        citations=citations,
        hits=tuple(state.hits),
        dropped=tuple(state.dropped),
        steps=tuple(state.steps),
        domain=verdict,
    )

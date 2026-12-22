"""One request through the guarded RAG pipeline (plan.md § RAG, § Guardrails).

The API, the eval runner and the domain check all call `run`, so a question meets the same
guardrails wherever it comes from. The order is fixed:

1. the injection rules on the question: a match refuses the request before any provider call;
2. stored turns that match a rule are left out of the history and of the retrieval query;
3. one embedding of the retrieval query (the question plus the previous user question, D-014);
4. the HR-domain gate on that query and that embedding: refused as `off_topic` when both of its
   signals miss. A follow-up question is therefore judged together with the question it follows;
5. retrieval, then the passage guardrail: injected passages are dropped and logged;
6. the answer from the passages that are left ("I don't know" without a model call if none is).

The provider can refuse too: a `GuardrailRefusal` (the platform content filter blocked the call or
could not run) becomes a refusal with the provider's code, at stage `input` when the question's
embedding was refused and at stage `output` when the chat call was. A `ProviderUnavailable` is
not handled here: the API turns it into a 503.

A refusal has a fixed answer per code and no citations. Nothing here logs the question, a passage
or an answer: the log lines carry ids, rule names and codes only.
"""

import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from hrbot.config import Settings
from hrbot.guardrails.domain import DomainGate, DomainVerdict
from hrbot.guardrails.injection import detect, filter_passages
from hrbot.index.store import SearchHit, VectorStore
from hrbot.memory.conversation import Turn
from hrbot.providers.base import ChatProvider, EmbeddingProvider, Usage
from hrbot.providers.errors import GuardrailRefusal
from hrbot.rag.answer import Citation, answer
from hrbot.rag.retrieve import build_query, search

logger = logging.getLogger("hrbot.guardrails")

PASSAGE_DROPPED = "guardrail.passage_dropped"
REFUSED = "guardrail.refused"

REFUSAL_ANSWERS: dict[str, str] = {
    "injection": "I can't help with that request.",
    "off_topic": "I can only answer questions about HR policies, pay, leave and benefits.",
    "content_filter": "I can't help with that request.",
    "content_filter_error": "I can't answer that right now.",
}


class Provider(ChatProvider, EmbeddingProvider, Protocol):
    """A provider that both embeds and answers (the stub and the Azure provider do)."""


@dataclass(frozen=True)
class PipelineResult:
    """What one request produced, and what the guardrails did on the way."""

    text: str
    citations: tuple[Citation, ...] = ()
    hits: tuple[SearchHit, ...] = ()  # the passages the model was given
    retrieved: tuple[SearchHit, ...] = ()  # what retrieval returned, before the passage guardrail
    dropped: tuple[SearchHit, ...] = ()  # the passages an injection rule removed
    query: str | None = None  # the retrieval query; None when refused before retrieval
    refused: bool = False
    refusal_code: str | None = None
    refusal_stage: str | None = None
    domain: DomainVerdict | None = None
    llm_called: bool = False
    model: str | None = None
    usage: Usage | None = None


def clean_history(history: Sequence[Turn]) -> list[Turn]:
    """The stored turns that match no injection rule (they re-enter a prompt)."""
    return [turn for turn in history if detect(turn.text) is None]


def make_gate(store: VectorStore, settings: Settings) -> DomainGate:
    """The HR-domain gate for an index; its centroid is computed once here."""
    return DomainGate(store.centroid(), settings.domain_threshold)


def guard_passages(hits: Sequence[SearchHit]) -> tuple[list[SearchHit], list[SearchHit]]:
    """The passage guardrail: (kept, dropped). Each dropped passage is logged by id and rule."""
    kept, dropped = filter_passages(hits)
    for hit in dropped:
        detection = detect(hit.text)
        logger.warning(
            json.dumps(
                {
                    "event": PASSAGE_DROPPED,
                    "document_id": hit.document_id,
                    "chunk_id": hit.chunk_id,
                    "rule": detection.rule if detection else None,
                }
            )
        )
    return kept, dropped


def log_refusal(code: str, stage: str) -> None:
    """The one log line of a refusal: code and stage, never the question."""
    logger.info(json.dumps({"event": REFUSED, "code": code, "stage": stage}))


def _refusal(
    code: str,
    stage: str,
    *,
    query: str | None = None,
    domain: DomainVerdict | None = None,
    retrieved: Sequence[SearchHit] = (),
    dropped: Sequence[SearchHit] = (),
) -> PipelineResult:
    log_refusal(code, stage)
    return PipelineResult(
        text=REFUSAL_ANSWERS[code],
        refused=True,
        refusal_code=code,
        refusal_stage=stage,
        query=query,
        domain=domain,
        retrieved=tuple(retrieved),
        dropped=tuple(dropped),
    )


def run(
    question: str,
    *,
    store: VectorStore,
    provider: Provider,
    settings: Settings,
    gate: DomainGate,
    history: Sequence[Turn] = (),
) -> PipelineResult:
    """Answer `question`, or refuse it, with every guardrail applied."""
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
        return _refusal("off_topic", "input", query=query, domain=verdict)

    retrieved = search(vector, store=store, threshold=settings.relevance_threshold)
    kept, dropped = guard_passages(retrieved)

    try:
        result = answer(
            question, kept, provider, history=turns, temperature=settings.chat_temperature
        )
    except GuardrailRefusal as refusal:
        return _refusal(
            refusal.code,
            "output",
            query=query,
            domain=verdict,
            retrieved=retrieved,
            dropped=dropped,
        )
    return PipelineResult(
        text=result.text,
        citations=result.citations,
        hits=tuple(kept),
        retrieved=tuple(retrieved),
        dropped=tuple(dropped),
        query=query,
        domain=verdict,
        llm_called=result.llm_called,
        model=result.model,
        usage=result.usage,
    )

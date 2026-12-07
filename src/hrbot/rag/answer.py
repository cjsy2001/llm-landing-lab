"""Grounded answering (plan.md § RAG): the answer prompt, citation resolution and the IDK path.

Passages go into the prompt as `[n] text` entries inside one `<documents>` block (R-09). A reply
is kept only if it carries at least one valid `[n]` marker; otherwise it is the fixed IDK answer.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from importlib.resources import files

from hrbot.index.store import SearchHit
from hrbot.memory.conversation import Turn
from hrbot.providers.base import ChatProvider, Usage

IDK_ANSWER = "I don't know."
PROMPT_VERSION = "v1"
SNIPPET_MAX_CHARS = 240

_MARKER = re.compile(r"\[(\d+)\]")
_DELIMITER = re.compile(r"<(/?)documents\s*>", re.IGNORECASE)


@dataclass(frozen=True)
class Citation:
    """A passage an answer rests on: where it is and an excerpt of its text."""

    document_id: str
    chunk_id: str
    snippet: str


@dataclass(frozen=True)
class AnswerResult:
    """The outcome of answering: text, its citations and what the LLM call (if any) was."""

    text: str
    citations: tuple[Citation, ...]
    llm_called: bool
    model: str | None = None
    usage: Usage | None = None


@cache
def system_prompt() -> str:
    """The `answer_v1.md` system prompt, read from the package."""
    return files("hrbot.rag.prompts").joinpath(f"answer_{PROMPT_VERSION}.md").read_text("utf-8")


def _neutralize(text: str) -> str:
    """Turn `<documents>` and `</documents>` in passage text into harmless entities."""
    return _DELIMITER.sub(lambda m: f"&lt;{m.group(1)}documents&gt;", text)


def build_messages(
    question: str, passages: Sequence[SearchHit], history: Sequence[Turn] = ()
) -> list[dict[str, str]]:
    """System prompt, the prior turns, then the passages and the question as the last message."""
    messages = [{"role": "system", "content": system_prompt()}]
    messages.extend({"role": turn.role, "content": turn.text} for turn in history)
    block = "\n".join(f"[{n}] {_neutralize(p.text)}" for n, p in enumerate(passages, start=1))
    messages.append(
        {"role": "user", "content": f"<documents>\n{block}\n</documents>\n\nQuestion: {question}"}
    )
    return messages


def _snippet(text: str) -> str:
    """An excerpt of the passage: whitespace collapsed, at most `SNIPPET_MAX_CHARS` characters."""
    flat = " ".join(text.split())
    if len(flat) <= SNIPPET_MAX_CHARS:
        return flat
    cut = flat[: SNIPPET_MAX_CHARS - 1]
    head, _, tail = cut.rpartition(" ")
    if head and len(tail) < 20:
        cut = head
    return cut.rstrip() + "…"


def resolve_citations(text: str, passages: Sequence[SearchHit]) -> tuple[Citation, ...]:
    """One citation per passage with a valid `[n]` marker, in order of first appearance."""
    seen: set[int] = set()
    citations: list[Citation] = []
    for match in _MARKER.finditer(text):
        number = int(match.group(1))
        if not 1 <= number <= len(passages) or number in seen:
            continue
        seen.add(number)
        passage = passages[number - 1]
        citations.append(
            Citation(
                document_id=passage.document_id,
                chunk_id=passage.chunk_id,
                snippet=_snippet(passage.text),
            )
        )
    return tuple(citations)


def answer(
    question: str,
    passages: Sequence[SearchHit],
    provider: ChatProvider,
    *,
    history: Sequence[Turn] = (),
    temperature: float | None = None,
) -> AnswerResult:
    """Answer from the passages. No passages: IDK without a model call."""
    if not passages:
        return AnswerResult(IDK_ANSWER, (), llm_called=False)
    messages = build_messages(question, passages, history)
    result = provider.complete(messages, temperature=temperature)
    text = (result.content or "").strip()
    citations = resolve_citations(text, passages) if text else ()
    if not citations:
        return AnswerResult(IDK_ANSWER, (), True, result.model, result.usage)
    return AnswerResult(text, citations, True, result.model, result.usage)

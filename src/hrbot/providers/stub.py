"""A deterministic provider with no network: used by `make run`, the tests and CI.

It is not a model. It reads three conventions out of the prompt, which the real prompts follow:

- passages are `[n] text` entries inside a `<documents>` ... `</documents>` block, and the
  question is the last `Question:` line of the last user message (rag/prompts/answer_v1.md);
- a judge prompt has a line that is exactly `JUDGE` and carries `<answer>` and
  `<expected_answer>` blocks (eval/prompts/judge_v1.md);
- when tools are offered it follows a fixed script keyed on the question.
"""

import hashlib
import json
import math
import re
from collections import Counter
from collections.abc import Sequence

import numpy as np

from hrbot.providers.base import ChatResult, Embeddings, Message, ToolCall, ToolSpec, Usage

JUDGE_MARKER = "JUDGE"
IDK_ANSWER = "I don't know."

_DIMENSION = 256
_MIN_OVERLAP = 0.25  # share of the question's terms a passage must contain to be used
_MAX_CITED = 2
_LEAVE_TYPES = ("vacation", "sick", "parental")

_TOKEN = re.compile(r"[a-z0-9]+")
_DOCUMENTS = re.compile(r"<documents>(.*?)</documents>", re.DOTALL)
_PASSAGE = re.compile(r"^\[(\d+)\][ \t]*", re.MULTILINE)
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_QUESTION = re.compile(r"^Question:[ \t]*(.+)$", re.MULTILINE)
_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "don",
        "for",
        "from",
        "get",
        "how",
        "i",
        "if",
        "in",
        "is",
        "it",
        "many",
        "may",
        "me",
        "much",
        "my",
        "of",
        "on",
        "or",
        "s",
        "shall",
        "should",
        "t",
        "that",
        "the",
        "their",
        "there",
        "this",
        "to",
        "was",
        "what",
        "when",
        "where",
        "which",
        "who",
        "will",
        "with",
        "would",
        "you",
        "your",
    }
)


def _tokens(text: str) -> list[str]:
    """Lower-cased content words; a plain trailing `s` is dropped so plurals match."""
    out = []
    for token in _TOKEN.findall(text.lower()):
        if token in _STOPWORDS:
            continue
        if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
            token = token[:-1]
        out.append(token)
    return out


def _content(message: Message) -> str:
    value = message.get("content")
    return value if isinstance(value, str) else ""


def _passages(messages: Sequence[Message]) -> list[tuple[int, str]]:
    """Every `[n] text` entry of every `<documents>` block, in order of appearance."""
    found: list[tuple[int, str]] = []
    for message in messages:
        for block in _DOCUMENTS.findall(_content(message)):
            marks = list(_PASSAGE.finditer(block))
            # One end per mark; the extra end of an empty block is ignored.
            ends = [mark.start() for mark in marks[1:]] + [len(block)]
            for mark, end in zip(marks, ends, strict=False):
                text = " ".join(block[mark.end() : end].split())
                if text:
                    found.append((int(mark.group(1)), text))
    return found


def _question(messages: Sequence[Message]) -> str:
    for message in reversed(messages):
        if message.get("role") != "user":
            continue
        content = _content(message)
        marked = _QUESTION.findall(content)
        return str(marked[-1]).strip() if marked else _DOCUMENTS.sub(" ", content).strip()
    return ""


def _tagged(messages: Sequence[Message], tag: str) -> str:
    pattern = re.compile(rf"<{tag}>(.*?)</{tag}>", re.DOTALL)
    for message in reversed(messages):
        found = pattern.findall(_content(message))
        if found:
            return str(found[-1])
    return ""


def _share(wanted: set[str], present: set[str]) -> float:
    return len(wanted & present) / len(wanted) if wanted else 0.0


class StubProvider:
    """Hashed bag-of-words embeddings and an extractive, rule-based chat."""

    provider_id = "stub"
    embedding_model = "stub-hash-bow-256"
    chat_model = "stub-extractive-1"
    dimension = _DIMENSION

    # --- embeddings ----------------------------------------------------------------------

    def embed(self, texts: Sequence[str]) -> Embeddings:
        """L2-normalized vectors; a text without content words is the zero vector."""
        out = np.zeros((len(texts), self.dimension), dtype=np.float32)
        for row, text in enumerate(texts):
            for token, count in Counter(_tokens(text)).items():
                # hashlib, not hash(): an index built by one process is read by another.
                digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
                bucket = int.from_bytes(digest[:4], "little") % self.dimension
                sign = 1.0 if digest[4] & 1 else -1.0
                out[row, bucket] += sign * (1.0 + math.log(count))
            norm = float(np.linalg.norm(out[row]))
            if norm > 0.0:
                out[row] /= norm
        return out

    # --- chat ----------------------------------------------------------------------------

    def complete(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] | None = None,
        temperature: float | None = None,  # accepted for the interface; the stub has no sampling
    ) -> ChatResult:
        """A judge score, the scripted tool calls, or an extractive answer, in that order."""
        if self._is_judge_prompt(messages):
            return self._result(messages, content=self._judge(messages))
        if tools and not any(message.get("role") == "tool" for message in messages):
            calls = self._plan(_question(messages), tools)
            if calls:
                return self._result(messages, tool_calls=calls)
        return self._result(messages, content=self._answer(messages))

    def _result(
        self,
        messages: Sequence[Message],
        content: str | None = None,
        tool_calls: tuple[ToolCall, ...] = (),
    ) -> ChatResult:
        prompt_tokens = sum(len(_content(message).split()) for message in messages)
        completion_tokens = len(content.split()) if content else len(tool_calls)
        return ChatResult(
            content=content,
            model=self.chat_model,
            tool_calls=tool_calls,
            usage=Usage(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens),
            finish_reason="tool_calls" if tool_calls else "stop",
        )

    @staticmethod
    def _answer(messages: Sequence[Message]) -> str:
        """The best sentence of each passage that shares enough terms with the question."""
        wanted = set(_tokens(_question(messages)))
        scored = [
            (_share(wanted, set(_tokens(text))), number, text)
            for number, text in _passages(messages)
        ]
        scored = [item for item in scored if item[0] >= _MIN_OVERLAP]
        if not scored:
            return IDK_ANSWER
        best = max(score for score, _, _ in scored)
        # Highest score first; equal scores keep the order of the prompt.
        ranked = sorted(scored, key=lambda item: -item[0])
        chosen = [item for item in ranked if item[0] >= best / 2][:_MAX_CITED]
        parts = []
        for _, number, text in chosen:
            sentences = [s for s in _SENTENCE_END.split(text) if s]
            sentence = max(sentences, key=lambda s: _share(wanted, set(_tokens(s))))
            parts.append(f"{sentence} [{number}]")
        return " ".join(parts)

    @staticmethod
    def _plan(question: str, tools: Sequence[ToolSpec]) -> tuple[ToolCall, ...]:
        """Search first; ask for the caller's balance when the question is about one."""
        offered = {str(tool.get("function", {}).get("name", "")) for tool in tools}
        words = set(_tokens(question))
        calls: list[ToolCall] = []
        if "search_hr_docs" in offered:
            calls.append(ToolCall("call_1_search_hr_docs", "search_hr_docs", {"query": question}))
        if "get_leave_balance" in offered and "balance" in words:
            leave_type = next((name for name in _LEAVE_TYPES if name in words), _LEAVE_TYPES[0])
            calls.append(
                ToolCall(
                    f"call_{len(calls) + 1}_get_leave_balance",
                    "get_leave_balance",
                    {"leave_type": leave_type},
                )
            )
        return tuple(calls)

    @staticmethod
    def _is_judge_prompt(messages: Sequence[Message]) -> bool:
        return any(
            line.strip() == JUDGE_MARKER
            for message in messages
            for line in _content(message).splitlines()
        )

    @staticmethod
    def _judge(messages: Sequence[Message]) -> str:
        """Well-formed scores from token overlap, so a stub eval never has a malformed score."""
        answer = set(_tokens(_tagged(messages, "answer")))
        expected = set(_tokens(_tagged(messages, "expected_answer")))
        correctness = _share(expected, answer)
        passages = _passages(messages)
        if passages:
            evidence = {token for _, text in passages for token in _tokens(text)}
            groundedness = _share(answer, evidence)
        else:
            groundedness = correctness
        scores = {"groundedness": round(groundedness, 4), "correctness": round(correctness, 4)}
        return json.dumps(scores)

"""The LLM judge (judge_v1): groundedness and correctness of one answer, each in [0, 1].

A reply that is not a usable score raises `JudgeParseError`; there is no default score, so a
broken judge can never make a run look better than it is.
"""

import json
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from importlib.resources import files
from typing import Any

from hrbot.providers.base import ChatProvider

JUDGE_PROMPT_VERSION = "v1"

# The tags the prompt uses as delimiters; the same text inside a value cannot close a block.
_TAGS = re.compile(r"<(/?)(question|documents|answer|expected_answer)\s*>", re.IGNORECASE)


class JudgeParseError(ValueError):
    """The judge's reply is not a JSON object with two scores in [0, 1]."""


@dataclass(frozen=True)
class JudgeScores:
    """The two scores the judge gives one answer."""

    groundedness: float
    correctness: float


@cache
def system_prompt() -> str:
    """The `judge_v1.md` system prompt, read from the package."""
    path = files("hrbot.eval.prompts").joinpath(f"judge_{JUDGE_PROMPT_VERSION}.md")
    return path.read_text("utf-8")


def _score(data: dict[str, Any], key: str) -> float:
    value = data.get(key)
    # bool is an int in Python: `true` must not read as 1.
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise JudgeParseError(f"the judge's {key!r} is missing or not a number: {value!r}")
    number = float(value)
    if not math.isfinite(number) or not 0.0 <= number <= 1.0:
        raise JudgeParseError(f"the judge's {key!r} is outside [0, 1]: {value!r}")
    return number


def parse_scores(text: str | None) -> JudgeScores:
    """Read `{"groundedness": x, "correctness": y}`; anything else raises `JudgeParseError`."""
    if text is None or not text.strip():
        raise JudgeParseError("the judge returned no reply")
    try:
        data = json.loads(text)
    except ValueError as error:
        raise JudgeParseError(f"the judge's reply is not JSON: {text[:120]!r}") from error
    if not isinstance(data, dict):
        raise JudgeParseError(f"the judge's reply is not a JSON object: {text[:120]!r}")
    return JudgeScores(
        groundedness=_score(data, "groundedness"), correctness=_score(data, "correctness")
    )


def _neutralize(text: str) -> str:
    return _TAGS.sub(lambda m: f"&lt;{m.group(1)}{m.group(2)}&gt;", text)


def build_messages(
    question: str, answer: str, expected_answer: str, passages: Sequence[str] = ()
) -> list[dict[str, str]]:
    """The judge prompt: the system prompt, then the data blocks as the user message."""
    block = "\n".join(f"[{n}] {_neutralize(text)}" for n, text in enumerate(passages, start=1))
    user = (
        f"<question>\n{_neutralize(question)}\n</question>\n\n"
        f"<documents>\n{block}\n</documents>\n\n"
        f"<answer>\n{_neutralize(answer)}\n</answer>\n\n"
        f"<expected_answer>\n{_neutralize(expected_answer)}\n</expected_answer>"
    )
    return [{"role": "system", "content": system_prompt()}, {"role": "user", "content": user}]


def score_answer(
    provider: ChatProvider,
    *,
    question: str,
    answer: str,
    expected_answer: str,
    passages: Sequence[str] = (),
    temperature: float | None = None,
) -> JudgeScores:
    """Ask the provider to grade `answer`; raises `JudgeParseError` on an unusable reply."""
    messages = build_messages(question, answer, expected_answer, passages)
    result = provider.complete(messages, temperature=temperature)
    return parse_scores(result.content)

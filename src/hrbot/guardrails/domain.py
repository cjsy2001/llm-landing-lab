"""The HR-topic gate (plan.md § Guardrails, D-020).

A question is refused as `off_topic` only when both signals miss:

1. it contains no term of `hr_keywords_v1.txt` (case-insensitive, whole words and whole phrases;
   the same rule as `scripts/check_data.py`), and
2. the cosine similarity between its embedding and the corpus centroid is below the threshold.

A similarity equal to the threshold passes, and `-1.0` therefore never refuses. The embedding is
the one retrieval already computed, so the gate costs no provider call.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from importlib.resources import files

import numpy as np
from numpy.typing import ArrayLike, NDArray

KEYWORDS_VERSION = "v1"


@cache
def load_keywords() -> tuple[str, ...]:
    """The terms of `hr_keywords_v1.txt`, in file order."""
    text = (
        files("hrbot.guardrails").joinpath(f"hr_keywords_{KEYWORDS_VERSION}.txt").read_text("utf-8")
    )
    return tuple(line for line in text.splitlines() if line)


@cache
def _patterns(keywords: tuple[str, ...]) -> tuple[tuple[str, re.Pattern[str]], ...]:
    return tuple(
        (keyword, re.compile(rf"(?<![a-z0-9]){re.escape(keyword)}(?![a-z0-9])"))
        for keyword in keywords
    )


def find_keyword(question: str, keywords: Sequence[str] | None = None) -> str | None:
    """The first listed term the question contains, or None. `None` keywords means the file."""
    terms = load_keywords() if keywords is None else tuple(keywords)
    text = " ".join(question.lower().split())
    for keyword, pattern in _patterns(terms):
        if pattern.search(text):
            return keyword
    return None


@dataclass(frozen=True)
class DomainVerdict:
    """The gate's two signals for one question and what they add up to."""

    allowed: bool
    keyword: bool
    similarity: float


class DomainGate:
    """Decides whether a question is about HR, from a keyword list and the corpus centroid."""

    def __init__(
        self, centroid: ArrayLike, threshold: float, keywords: Sequence[str] | None = None
    ) -> None:
        vector = np.asarray(centroid, dtype=np.float32)
        norm = float(np.linalg.norm(vector))
        self.centroid: NDArray[np.float32] = vector / norm if norm > 0.0 else vector
        self.threshold = threshold
        self.keywords = load_keywords() if keywords is None else tuple(keywords)

    def similarity(self, embedding: ArrayLike) -> float:
        """Cosine similarity to the centroid, in [-1, 1]; 0.0 for a zero vector."""
        vector = np.asarray(embedding, dtype=np.float32)
        norm = float(np.linalg.norm(vector))
        if norm == 0.0:
            return 0.0
        return float(np.clip(float(vector @ self.centroid) / norm, -1.0, 1.0))

    def check(self, question: str, embedding: ArrayLike) -> DomainVerdict:
        """Refuse only when there is no keyword and the similarity is below the threshold."""
        keyword = find_keyword(question, self.keywords) is not None
        similarity = self.similarity(embedding)
        return DomainVerdict(
            allowed=keyword or similarity >= self.threshold,
            keyword=keyword,
            similarity=similarity,
        )

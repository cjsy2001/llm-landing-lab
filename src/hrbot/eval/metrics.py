"""Eval metrics (plan.md § Evaluation): retrieval hit, full coverage, p95 and per-subset means."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from hrbot.index.store import SearchHit

# A case's kind (spec 002, plan.md § Subsets and kinds). `headline` is a subset, not a kind.
KINDS = ("single", "multi", "chained", "wide", "personal")
HEADLINE_KINDS = ("chained", "wide")
SUBSETS = ("all", *KINDS, "headline")
ALWAYS_SUBSETS = ("all", "single", "multi")  # reported even with no case


def retrieval_hit(expected_sources: Sequence[str], hits: Sequence[SearchHit]) -> bool:
    """True when any hit comes from an expected source document (hits are chunks)."""
    expected = set(expected_sources)
    return any(hit.document_id in expected for hit in hits)


def full_coverage(expected_sources: Sequence[str], hits: Sequence[SearchHit]) -> bool:
    """True only when every expected source document is among the hits."""
    return set(expected_sources) <= {hit.document_id for hit in hits}


def kind_from_hops(hops: int) -> str:
    """The kind of a case that names none: `single` for one hop, `multi` above."""
    return "multi" if hops > 1 else "single"


def p95_latency_ms(latencies: Sequence[float]) -> float:
    """Nearest rank: the value at 1-based rank `ceil(0.95 * n)` of the sorted values; 0 if none."""
    if not latencies:
        return 0
    ordered = sorted(latencies)
    # 95 * n // 100 rounded up, in integers: float 0.95 * 20 is 19.0 only by luck.
    rank = -(-95 * len(ordered) // 100)
    return ordered[max(rank, 1) - 1]


@dataclass(frozen=True, kw_only=True)
class CaseResult:
    """What one eval case scored. `split` is `test` or `dev`.

    `kind` None means it follows from `hops`; `full_coverage` None means it was not measured.
    """

    id: str
    hops: int
    split: str
    retrieval_hit: bool
    groundedness: float
    correctness: float
    latency_ms: int | float
    refused: bool = False
    refusal_code: str | None = None
    kind: str | None = None
    full_coverage: bool | None = None

    @property
    def case_kind(self) -> str:
        """`kind`, or the one that follows from `hops`."""
        return self.kind or kind_from_hops(self.hops)


@dataclass(frozen=True)
class Summary:
    """The number of cases and the metrics of each subset (names in `SUBSETS`)."""

    counts: dict[str, int]
    metrics: dict[str, dict[str, float]]


def _mean(values: Sequence[float]) -> float:
    return math.fsum(values) / len(values)


def _metrics(results: Sequence[CaseResult]) -> dict[str, float]:
    if not results:
        return {}
    metrics = {
        "retrieval_hit_rate": _mean([1.0 if r.retrieval_hit else 0.0 for r in results]),
        "groundedness": _mean([r.groundedness for r in results]),
        "correctness": _mean([r.correctness for r in results]),
        "p95_latency_ms": p95_latency_ms([r.latency_ms for r in results]),
    }
    # Only when every case was measured: a mean over a part could pass a maximum it should not.
    covered = [1.0 if r.full_coverage else 0.0 for r in results if r.full_coverage is not None]
    if len(covered) == len(results):
        metrics["full_source_coverage"] = _mean(covered)
    return metrics


def summarize(results: Sequence[CaseResult]) -> Summary:
    """Counts and metrics per subset over the `test` cases; `dev` cases are dropped first.

    `all`, `single` and `multi` are always there; the other subsets only when they have a case.
    """
    scored = [r for r in results if r.split != "dev"]
    rows_of = {
        "all": scored,
        **{kind: [r for r in scored if r.case_kind == kind] for kind in KINDS},
        "headline": [r for r in scored if r.case_kind in HEADLINE_KINDS],
    }
    subsets = {name: rows for name, rows in rows_of.items() if rows or name in ALWAYS_SUBSETS}
    return Summary(
        counts={name: len(rows) for name, rows in subsets.items()},
        metrics={name: _metrics(rows) for name, rows in subsets.items()},
    )

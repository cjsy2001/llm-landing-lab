"""Eval metrics (plan.md § Evaluation): retrieval hit, nearest-rank p95 and per-subset means."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from hrbot.index.store import SearchHit

SUBSETS = ("all", "single", "multi")


def retrieval_hit(expected_sources: Sequence[str], hits: Sequence[SearchHit]) -> bool:
    """True when any hit comes from an expected source document (hits are chunks)."""
    expected = set(expected_sources)
    return any(hit.document_id in expected for hit in hits)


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
    """What one eval case scored. `split` is `test` or `dev`; `hops > 1` is multi-hop."""

    id: str
    hops: int
    split: str
    retrieval_hit: bool
    groundedness: float
    correctness: float
    latency_ms: int | float
    refused: bool = False
    refusal_code: str | None = None


@dataclass(frozen=True)
class Summary:
    """The number of cases and the metrics of each subset: `all`, `single` and `multi`."""

    counts: dict[str, int]
    metrics: dict[str, dict[str, float]]


def _mean(values: Sequence[float]) -> float:
    return math.fsum(values) / len(values)


def _metrics(results: Sequence[CaseResult]) -> dict[str, float]:
    if not results:
        return {}
    return {
        "retrieval_hit_rate": _mean([1.0 if r.retrieval_hit else 0.0 for r in results]),
        "groundedness": _mean([r.groundedness for r in results]),
        "correctness": _mean([r.correctness for r in results]),
        "p95_latency_ms": p95_latency_ms([r.latency_ms for r in results]),
    }


def summarize(results: Sequence[CaseResult]) -> Summary:
    """Counts and metrics per subset over the `test` cases; `dev` cases are dropped first."""
    scored = [r for r in results if r.split != "dev"]
    subsets = {
        "all": scored,
        "single": [r for r in scored if r.hops <= 1],
        "multi": [r for r in scored if r.hops > 1],
    }
    return Summary(
        counts={name: len(rows) for name, rows in subsets.items()},
        metrics={name: _metrics(rows) for name, rows in subsets.items()},
    )

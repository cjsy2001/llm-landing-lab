"""A series of eval runs (plan.md § Series identity and layout): the identity and the summary.

Standard library only, so the scripts that read series files can use it without the application.
"""

import statistics
from collections.abc import Mapping, Sequence
from typing import Any

# The report keys that every run of a series must share (research.md R-04).
IDENTITY_FIELDS = (
    "mode",
    "provider",
    "models",
    "prompt_versions",
    "corpus_hash",
    "eval_set",
    "eval_set_sha256",
    "git_sha",
    "params",
)
# Only these are summarised, so nothing else of a run can reach a committed summary.
METRICS = (
    "retrieval_hit_rate",
    "groundedness",
    "correctness",
    "full_source_coverage",
    "p95_latency_ms",
)


class SeriesError(Exception):
    """A run does not belong to the series, or there is no run to summarise."""


def check_run(
    file: str, report: Mapping[str, Any], expected: Mapping[str, Any], case_ids: Sequence[str]
) -> None:
    """Raise `SeriesError` naming the first identity field, or `case_ids`, that differs."""
    for field in IDENTITY_FIELDS:
        if report.get(field) != expected.get(field):
            raise SeriesError(f"{file}: {field} differs from the series")
    if [case["id"] for case in report["cases"]] != list(case_ids):
        raise SeriesError(f"{file}: case_ids differ from the series")


def _stats(values: Sequence[float]) -> dict[str, float]:
    return {
        "mean": statistics.fmean(values),
        "min": min(values),
        "max": max(values),
        "stdev": statistics.stdev(values) if len(values) > 1 else 0.0,
    }


def summarize_series(name: str, runs: Sequence[tuple[str, Mapping[str, Any]]]) -> dict[str, Any]:
    """The summary of `runs`, each (run file name, run report), as a JSON-serialisable dict.

    A metric is summarised only when every run has it, and a subset without any is left out.
    """
    if not runs:
        raise SeriesError("a series needs at least one run")
    first = runs[0][1]
    case_ids = [case["id"] for case in first["cases"]]
    for file, report in runs:
        check_run(file, report, first, case_ids)

    subsets: dict[str, dict[str, dict[str, float]]] = {}
    for subset in first["metrics"]:
        rows = [report["metrics"].get(subset) or {} for _, report in runs]
        metrics = {
            metric: _stats([row[metric] for row in rows])
            for metric in METRICS
            if all(metric in row for row in rows)
        }
        if metrics:
            subsets[subset] = metrics

    cases = {}
    for entries in zip(*(report["cases"] for _, report in runs), strict=True):
        covered = entries[0]["full_coverage"]
        cases[entries[0]["id"]] = {
            "kind": entries[0]["kind"],
            "correctness": statistics.fmean(e["correctness"] for e in entries),
            "groundedness": statistics.fmean(e["groundedness"] for e in entries),
            # None (not measured) when the runs do not agree.
            "full_coverage": covered
            if all(e["full_coverage"] == covered for e in entries)
            else None,
        }

    return {
        "name": name,
        **{field: first[field] for field in IDENTITY_FIELDS},
        "n_runs": len(runs),
        "runs": [{"file": file, "run_id": report["run_id"]} for file, report in runs],
        "case_ids": case_ids,
        "subsets": subsets,
        "cases": cases,
    }


def _cell(metric: str, stats: Mapping[str, float] | None) -> str:
    if stats is None:
        return "-"
    digits = 0 if metric == "p95_latency_ms" else 3
    mean, stdev, low, high = (f"{stats[key]:.{digits}f}" for key in ("mean", "stdev", "min", "max"))
    return f"{mean} ± {stdev} ({low} to {high})"


def render_series_markdown(summary: Mapping[str, Any]) -> str:
    """A readable view of the summary: the identity, then one row per subset."""
    lines = [
        f"# Eval series {summary['name']}",
        "",
        f"- mode: {summary['mode']}",
        f"- provider: {summary['provider']}",
        f"- eval set: {summary['eval_set']}",
        f"- git sha: {summary['git_sha']}",
        f"- corpus hash: {summary['corpus_hash']}",
        f"- temperature: {summary['params']['temperature']}",
        "- models: " + ", ".join(f"{k}={v}" for k, v in summary["models"].items()),
        "- prompt versions: "
        + ", ".join(f"{k}={v}" for k, v in summary["prompt_versions"].items()),
        f"- n_runs: {summary['n_runs']}",
        f"- cases: {len(summary['case_ids'])}",
        "",
        "Each cell is the mean over the runs ± the sample standard deviation (min to max).",
        "",
        "| subset | " + " | ".join(metric.replace("_", " ") for metric in METRICS) + " |",
        "|---" * (len(METRICS) + 1) + "|",
    ]
    for subset, metrics in summary["subsets"].items():
        cells = " | ".join(_cell(metric, metrics.get(metric)) for metric in METRICS)
        lines.append(f"| {subset} | {cells} |")
    return "\n".join(lines) + "\n"

#!/usr/bin/env python3
"""Gate an eval report (FR-009): the schema first, then the thresholds that were asked for.

    python scripts/check_eval.py [--schema-only] [--min-hit X] [--subset all|single|multi]
        [--compare OTHER] [--max-p95-ms N] [--max-refused N] REPORT

Standard library only, so the CI gate has no import surprises. The schema is the one in
specs/001-llm-landing-lab/data-model.md (EvalReport), duplicated here on purpose.

Fails closed: an unreadable, unparseable or schema-invalid REPORT (or OTHER) exits 1, and so
does any check that does not hold, including a threshold on a subset that has no metrics.
Exit 0 only when every check passes.
"""

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

SUBSETS = ("all", "single", "multi")
METRIC_KEYS = ("retrieval_hit_rate", "groundedness", "correctness", "p95_latency_ms")
TOP_LEVEL = (
    "run_id",
    "mode",
    "git_sha",
    "models",
    "prompt_versions",
    "provider",
    "corpus_hash",
    "eval_set",
    "params",
    "counts",
    "metrics",
    "cases",
)
CASE_KEYS = (
    "id",
    "retrieval_hit",
    "groundedness",
    "correctness",
    "latency_ms",
    "refused",
    "refusal_code",
)


class CheckError(Exception):
    """A report is unusable or a check does not hold."""


def _number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value)


def load(path: Path) -> dict[str, Any]:
    """Read and validate one report; raises `CheckError` naming the first problem."""
    try:
        text = path.read_text("utf-8")
    except (OSError, UnicodeError) as error:
        raise CheckError(f"{path}: cannot read the report: {error}") from error
    try:
        data = json.loads(text)
    except ValueError as error:
        raise CheckError(f"{path}: not valid JSON: {error}") from error
    problem = schema_problem(data)
    if problem:
        raise CheckError(f"{path}: invalid report: {problem}")
    return dict(data)


def schema_problem(data: Any) -> str | None:
    """The first schema violation of `data`, or None when it is a valid report."""
    if not isinstance(data, dict):
        return "the report is not a JSON object"
    for key in TOP_LEVEL:
        if key not in data:
            return f"missing key {key!r}"
    for key in ("run_id", "mode", "git_sha", "provider", "corpus_hash", "eval_set"):
        if not _text(data[key]):
            return f"{key!r} must be a non-empty string"
    if data["mode"] not in ("rag", "agentic"):
        return "'mode' must be 'rag' or 'agentic'"
    models = data["models"]
    if not isinstance(models, dict) or not all(
        _text(models.get(k)) for k in ("chat", "embed", "judge")
    ):
        return "'models' needs non-empty 'chat', 'embed' and 'judge'"
    versions = data["prompt_versions"]
    if not isinstance(versions, dict) or not all(
        _text(versions.get(k)) for k in ("answer", "judge")
    ):
        return "'prompt_versions' needs non-empty 'answer' and 'judge'"
    if "planner" not in versions or not (versions["planner"] is None or _text(versions["planner"])):
        return "'prompt_versions.planner' must be present, a string or null"
    if data["mode"] == "agentic" and versions["planner"] is None:
        return "an agentic report needs 'prompt_versions.planner'"
    params = data["params"]
    if not isinstance(params, dict) or "temperature" not in params:
        return "'params.temperature' is missing"
    temperature = params["temperature"]
    if not (temperature == "default" or _number(temperature)):
        return "'params.temperature' must be a number or \"default\""
    counts, metrics = data["counts"], data["metrics"]
    if not isinstance(counts, dict) or not isinstance(metrics, dict):
        return "'counts' and 'metrics' must be objects"
    for name in SUBSETS:
        count, row = counts.get(name), metrics.get(name)
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            return f"'counts.{name}' must be a non-negative integer"
        if not isinstance(row, dict):
            return f"'metrics.{name}' must be an object"
        if (count == 0) != (not row):
            return f"'counts.{name}' and 'metrics.{name}' disagree about an empty subset"
        if row and not all(_number(row.get(k)) for k in METRIC_KEYS):
            return f"'metrics.{name}' needs numeric {', '.join(METRIC_KEYS)}"
    cases = data["cases"]
    if not isinstance(cases, list):
        return "'cases' must be a list"
    if counts["all"] != len(cases):
        return "'counts.all' is not the number of 'cases'"
    for index, case in enumerate(cases):
        problem = _case_problem(case)
        if problem:
            return f"cases[{index}]: {problem}"
    return None


def _case_problem(case: Any) -> str | None:
    if not isinstance(case, dict):
        return "not an object"
    for key in CASE_KEYS:
        if key not in case:
            return f"missing key {key!r}"
    if not _text(case["id"]):
        return "'id' must be a non-empty string"
    if not isinstance(case["retrieval_hit"], bool) or not isinstance(case["refused"], bool):
        return "'retrieval_hit' and 'refused' must be booleans"
    for key in ("groundedness", "correctness"):
        if not _number(case[key]) or not 0 <= case[key] <= 1:
            return f"{key!r} must be a number in [0, 1]"
    if not _number(case["latency_ms"]) or case["latency_ms"] < 0:
        return "'latency_ms' must be a non-negative number"
    code = case["refusal_code"]
    if case["refused"] == (code is None) or not (code is None or _text(code)):
        return "'refusal_code' must be a non-empty string when refused and null otherwise"
    return None


def subset_metrics(report: dict[str, Any], subset: str) -> dict[str, float]:
    """The metrics of one subset; a subset without cases has none, which fails the check."""
    row: dict[str, float] = report["metrics"][subset]
    if not row:
        raise CheckError(f"the report has no cases in the {subset!r} subset, so it has no metrics")
    return row


def run_checks(args: argparse.Namespace) -> list[str]:
    """Run every requested check; return what passed, raise `CheckError` on the first failure."""
    report = load(args.report)
    passed = [f"schema ok ({args.report})"]
    if args.min_hit is not None:
        rate = subset_metrics(report, args.subset)["retrieval_hit_rate"]
        if not rate >= args.min_hit:
            raise CheckError(f"retrieval_hit_rate[{args.subset}] {rate} is below {args.min_hit}")
        passed.append(f"retrieval_hit_rate[{args.subset}] {rate} >= {args.min_hit}")
    if args.max_p95_ms is not None:
        p95 = subset_metrics(report, args.subset)["p95_latency_ms"]
        if not p95 <= args.max_p95_ms:
            raise CheckError(f"p95_latency_ms[{args.subset}] {p95} is above {args.max_p95_ms}")
        passed.append(f"p95_latency_ms[{args.subset}] {p95} <= {args.max_p95_ms}")
    if args.max_refused is not None:
        refused = sum(1 for case in report["cases"] if case["refused"])
        if refused > args.max_refused:
            raise CheckError(f"{refused} cases were refused, more than {args.max_refused}")
        passed.append(f"refused {refused} <= {args.max_refused}")
    if args.compare is not None:
        other = load(args.compare)
        ours = subset_metrics(report, "multi")["correctness"]
        theirs = subset_metrics(other, "multi")["correctness"]
        if not ours > theirs:
            raise CheckError(
                f"multi correctness {ours} ({args.report}) is not above {theirs} ({args.compare})"
            )
        passed.append(f"multi correctness {ours} > {theirs}")
    return passed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gate an eval report; exit 1 on any failure.")
    parser.add_argument("report", type=Path, help="the report to check")
    parser.add_argument("--schema-only", action="store_true", help="check the schema, no threshold")
    parser.add_argument("--min-hit", type=float, help="minimum retrieval_hit_rate of --subset")
    parser.add_argument(
        "--subset", choices=SUBSETS, default="all", help="for --min-hit, --max-p95-ms"
    )
    parser.add_argument(
        "--compare", type=Path, help="OTHER: REPORT's multi correctness must beat it"
    )
    parser.add_argument("--max-p95-ms", type=float, help="maximum p95_latency_ms of --subset")
    parser.add_argument("--max-refused", type=int, help="maximum number of refused cases")
    args = parser.parse_args(argv)
    try:
        passed = run_checks(args)
    except CheckError as error:
        print(f"check_eval: FAIL: {error}", file=sys.stderr)
        return 1
    except Exception as error:  # noqa: BLE001 - fail closed on anything unexpected
        print(f"check_eval: FAIL: unexpected {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    for line in passed:
        print(f"check_eval: {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

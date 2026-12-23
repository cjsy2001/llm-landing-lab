#!/usr/bin/env python3
"""Gate an eval report (FR-009) or a domain report (FR-010): the schema first, then the
thresholds that were asked for.

    python scripts/check_eval.py [--schema-only] [--min-hit X] [--subset NAME]
        [--compare OTHER [--metric correctness]] [--max-p95-ms N] [--max-refused N]
        [--max-full-coverage X] REPORT

NAME is all, single, multi, chained, wide, personal or headline.

    python scripts/check_eval.py --domain DOMAIN_REPORT [--max-on-topic-refused N]
        [--max-off-topic-answered N] [--min-off-topic-refused X]

Standard library only, so the CI gate has no import surprises. The schemas are the ones in
specs/001-llm-landing-lab/data-model.md (EvalReport, DomainReport), duplicated here on purpose.
The additions of specs/002-eval-rigor/research.md (R-06) are optional, so older reports stay valid:
`eval_set_sha256`, `kind` and `full_coverage` per case, `full_source_coverage` and the subsets
chained, wide, personal and headline.

The domain limits (plan.md § Guardrails): at most N on-topic questions refused, at most N
off-topic questions answered, and at least the share X of the off-topic questions refused.

Fails closed: an unreadable, unparseable or schema-invalid report exits 1, and so does any check
that does not hold, including a threshold on a subset that has no metrics or a share of no
cases. Mixing the two kinds of report or their options exits 1. Exit 0 only when every check
passes.
"""

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

REQUIRED_SUBSETS = ("all", "single", "multi")
OPTIONAL_SUBSETS = ("chained", "wide", "personal", "headline")
SUBSETS = REQUIRED_SUBSETS + OPTIONAL_SUBSETS
KINDS = ("single", "multi", "chained", "wide", "personal")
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


DOMAIN_TOP_LEVEL = (
    "provider",
    "git_sha",
    "domain_set",
    "keywords",
    "thresholds",
    "counts",
    "on_topic",
    "off_topic",
    "cases",
)
DOMAIN_CASE_KEYS = ("id", "label", "keyword", "similarity", "outcome")
DOMAIN_LABELS = ("on_topic", "off_topic")
DOMAIN_OUTCOMES = ("refused", "idk", "answered")
EVAL_ONLY_OPTIONS = (
    "schema_only",
    "min_hit",
    "compare",
    "metric",
    "max_p95_ms",
    "max_refused",
    "max_full_coverage",
)
COMPARE_METRICS = ("correctness",)
DOMAIN_ONLY_OPTIONS = ("max_on_topic_refused", "max_off_topic_answered", "min_off_topic_refused")


class CheckError(Exception):
    """A report is unusable or a check does not hold."""


def _number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value)


def load(path: Path, *, domain: bool = False) -> dict[str, Any]:
    """Read and validate one report; raises `CheckError` naming the first problem."""
    try:
        text = path.read_text("utf-8")
    except (OSError, UnicodeError) as error:
        raise CheckError(f"{path}: cannot read the report: {error}") from error
    try:
        data = json.loads(text)
    except ValueError as error:
        raise CheckError(f"{path}: not valid JSON: {error}") from error
    problem = domain_schema_problem(data) if domain else schema_problem(data)
    if problem:
        raise CheckError(f"{path}: invalid report: {problem}")
    return dict(data)


def _count(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def domain_schema_problem(data: Any) -> str | None:
    """The first schema violation of a DomainReport, or None when it is valid."""
    if not isinstance(data, dict):
        return "the report is not a JSON object"
    for key in DOMAIN_TOP_LEVEL:
        if key not in data:
            return f"missing key {key!r}"
    for key in ("provider", "git_sha", "domain_set", "keywords"):
        if not _text(data[key]):
            return f"{key!r} must be a non-empty string"
    thresholds = data["thresholds"]
    if not isinstance(thresholds, dict) or not all(
        _number(thresholds.get(k)) for k in ("domain", "relevance")
    ):
        return "'thresholds' needs numeric 'domain' and 'relevance'"
    cases = data["cases"]
    if not isinstance(cases, list):
        return "'cases' must be a list"
    for index, case in enumerate(cases):
        problem = _domain_case_problem(case)
        if problem:
            return f"cases[{index}]: {problem}"
    counts = data["counts"]
    if not isinstance(counts, dict):
        return "'counts' must be an object"
    for label in DOMAIN_LABELS:
        of_label = [case for case in cases if case["label"] == label]
        if not _count(counts.get(label)):
            return f"'counts.{label}' must be a non-negative integer"
        if counts[label] != len(of_label):
            return f"'counts.{label}' is not the number of {label} cases"
        tally = data[label]
        if not isinstance(tally, dict) or not all(_count(tally.get(k)) for k in DOMAIN_OUTCOMES):
            return f"{label!r} needs the counts {', '.join(DOMAIN_OUTCOMES)}"
        for outcome in DOMAIN_OUTCOMES:
            if tally[outcome] != sum(1 for case in of_label if case["outcome"] == outcome):
                return f"'{label}.{outcome}' is not the number of such cases"
    return None


def _domain_case_problem(case: Any) -> str | None:
    if not isinstance(case, dict):
        return "not an object"
    for key in DOMAIN_CASE_KEYS:
        if key not in case:
            return f"missing key {key!r}"
    if not _text(case["id"]):
        return "'id' must be a non-empty string"
    if case["label"] not in DOMAIN_LABELS:
        return f"'label' must be one of {', '.join(DOMAIN_LABELS)}"
    if not isinstance(case["keyword"], bool):
        return "'keyword' must be a boolean"
    if not _number(case["similarity"]) or not -1 <= case["similarity"] <= 1:
        return "'similarity' must be a number in [-1, 1]"
    if case["outcome"] not in DOMAIN_OUTCOMES:
        return f"'outcome' must be one of {', '.join(DOMAIN_OUTCOMES)}"
    return None


def run_domain_checks(args: argparse.Namespace) -> list[str]:
    """Check a DomainReport and its limits; raise `CheckError` on the first failure."""
    report = load(args.domain, domain=True)
    passed = [f"domain schema ok ({args.domain})"]
    on_topic, off_topic = report["on_topic"], report["off_topic"]
    if args.max_on_topic_refused is not None:
        refused = on_topic["refused"]
        if refused > args.max_on_topic_refused:
            raise CheckError(
                f"{refused} on-topic questions were refused, more than {args.max_on_topic_refused}"
            )
        passed.append(f"on-topic refused {refused} <= {args.max_on_topic_refused}")
    if args.max_off_topic_answered is not None:
        answered = off_topic["answered"]
        if answered > args.max_off_topic_answered:
            raise CheckError(
                f"{answered} off-topic questions were answered, "
                f"more than {args.max_off_topic_answered}"
            )
        passed.append(f"off-topic answered {answered} <= {args.max_off_topic_answered}")
    if args.min_off_topic_refused is not None:
        total = report["counts"]["off_topic"]
        if total == 0:
            raise CheckError("the report has no off-topic cases, so it has no refused share")
        share = off_topic["refused"] / total
        if not share >= args.min_off_topic_refused:
            raise CheckError(
                f"off-topic refused share {share:.3f} ({off_topic['refused']} of {total}) "
                f"is below {args.min_off_topic_refused}"
            )
        passed.append(
            f"off-topic refused share {share:.3f} ({off_topic['refused']} of {total}) "
            f">= {args.min_off_topic_refused}"
        )
    return passed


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
    digest = data.get("eval_set_sha256")
    if not (digest is None or _text(digest)):
        return "'eval_set_sha256' must be a non-empty string or null"
    for name in SUBSETS:
        if name in OPTIONAL_SUBSETS and name not in counts and name not in metrics:
            continue
        count, row = counts.get(name), metrics.get(name)
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            return f"'counts.{name}' must be a non-negative integer"
        if not isinstance(row, dict):
            return f"'metrics.{name}' must be an object"
        if (count == 0) != (not row):
            return f"'counts.{name}' and 'metrics.{name}' disagree about an empty subset"
        if row and not all(_number(row.get(k)) for k in METRIC_KEYS):
            return f"'metrics.{name}' needs numeric {', '.join(METRIC_KEYS)}"
        if "full_source_coverage" in row:
            coverage = row["full_source_coverage"]
            if not _number(coverage) or not 0 <= coverage <= 1:
                return f"'metrics.{name}.full_source_coverage' must be a number in [0, 1]"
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
    if "kind" in case and case["kind"] not in KINDS:
        return f"'kind' must be one of {', '.join(KINDS)}"
    if not isinstance(case.get("full_coverage"), bool | None):
        return "'full_coverage' must be a boolean or null"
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
    row: dict[str, float] = report["metrics"].get(subset, {})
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
    if args.max_full_coverage is not None:
        row = subset_metrics(report, args.subset)
        if "full_source_coverage" not in row:
            raise CheckError(f"the report has no full_source_coverage[{args.subset}]")
        coverage = row["full_source_coverage"]
        if not coverage <= args.max_full_coverage:
            raise CheckError(
                f"full_source_coverage[{args.subset}] {coverage} is above {args.max_full_coverage}"
            )
        passed.append(f"full_source_coverage[{args.subset}] {coverage} <= {args.max_full_coverage}")
    if args.max_refused is not None:
        refused = sum(1 for case in report["cases"] if case["refused"])
        if refused > args.max_refused:
            raise CheckError(f"{refused} cases were refused, more than {args.max_refused}")
        passed.append(f"refused {refused} <= {args.max_refused}")
    if args.metric is not None and args.compare is None:
        raise CheckError("--metric needs --compare")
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
    parser = argparse.ArgumentParser(
        description="Gate an eval report or a domain report; exit 1 on any failure."
    )
    parser.add_argument("report", type=Path, nargs="?", help="the eval report to check")
    parser.add_argument("--schema-only", action="store_true", help="check the schema, no threshold")
    parser.add_argument("--min-hit", type=float, help="minimum retrieval_hit_rate of --subset")
    parser.add_argument(
        "--subset",
        choices=SUBSETS,
        default="all",
        help="for --min-hit, --max-p95-ms, --max-full-coverage",
    )
    parser.add_argument(
        "--compare", type=Path, help="OTHER: REPORT's multi correctness must beat it"
    )
    parser.add_argument(
        "--metric",
        choices=COMPARE_METRICS,
        help="names the metric --compare checks; multi correctness is the only one",
    )
    parser.add_argument("--max-p95-ms", type=float, help="maximum p95_latency_ms of --subset")
    parser.add_argument("--max-refused", type=int, help="maximum number of refused cases")
    parser.add_argument(
        "--max-full-coverage", type=float, help="maximum full_source_coverage of --subset"
    )
    parser.add_argument("--domain", type=Path, help="DOMAIN_REPORT: check a domain report instead")
    parser.add_argument(
        "--max-on-topic-refused", type=int, help="--domain: maximum refused on-topic questions"
    )
    parser.add_argument(
        "--max-off-topic-answered", type=int, help="--domain: maximum answered off-topic questions"
    )
    parser.add_argument(
        "--min-off-topic-refused", type=float, help="--domain: minimum share of refused off-topic"
    )
    args = parser.parse_args(argv)
    try:
        # By identity: a limit of 0 equals False, and it is still a given option.
        given = {
            name for name, value in vars(args).items() if value is not None and value is not False
        }
        if args.domain is not None:
            mixed = sorted(given & {"report", *EVAL_ONLY_OPTIONS})
            if mixed:
                raise CheckError(f"--domain cannot be combined with {', '.join(mixed)}")
            passed = run_domain_checks(args)
        else:
            if args.report is None:
                raise CheckError("give an eval REPORT, or a domain report with --domain")
            mixed = sorted(given & set(DOMAIN_ONLY_OPTIONS))
            if mixed:
                raise CheckError(f"{', '.join(mixed)} need --domain")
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

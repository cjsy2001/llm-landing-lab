#!/usr/bin/env python3
"""Compare two eval series, B minus A: one verdict per subset (spec 002, FR-006 to FR-008).

    python scripts/eval_compare.py A B [--seed N] [--json OUT] [--not-worse MARGIN]

A and B are `series.json` files. Default mode compares the modes: A is rag, B is agentic, both
from one commit. `--not-worse` compares a baseline A with a candidate B of the same mode, prints
`accepted` or `rejected` as the last line, and exits 1 when the candidate is rejected.

The rule (specs/002-eval-rigor/research.md, R-05): per subset, take the difference in correctness
of each case, resample the cases 10,000 times with a fixed seed, and use the 2.5th and 97.5th
percentiles of the mean difference as the interval. `better` when the lower end is above 0,
`worse` when the upper end is below 0, else `no difference shown`; under 8 cases, `too few cases`
and no interval. A candidate is accepted when the lower end over all cases is above -MARGIN.

Standard library only. Fails closed: an unreadable or invalid file, or two series that cannot be
compared, exits 1 with a message on stderr, no table and no `--json` file. The output depends on
the two files and the options only, so equal input gives equal bytes.
"""

import argparse
import json
import math
import random
import sys
from pathlib import Path
from statistics import fmean
from typing import Any

DEFAULT_SEED = 20261223
RESAMPLES = 10_000
MIN_CASES = 8
UNKNOWN_COMMIT = "unknown"  # what the eval writes as `git_sha` when git is not there
LOW_RANK, HIGH_RANK = 250, 9750  # nearest rank: 2.5% and 97.5% of RESAMPLES

KINDS = ("single", "multi", "chained", "wide", "personal")
# The rows in print order, each with the kinds of its cases; `--not-worse` puts `all` first.
SUBSETS = {
    "single": ("single",),
    "multi": ("multi",),
    "chained": ("chained",),
    "wide": ("wide",),
    "headline": ("chained", "wide"),
    "personal": ("personal",),
}
TEXT_KEYS = (
    "name",
    "mode",
    "provider",
    "corpus_hash",
    "eval_set",
    "eval_set_sha256",
    "git_sha",
)
# What the output repeats of each series.
IDENTITY_KEYS = (*TEXT_KEYS, "models", "prompt_versions", "params", "n_runs")
# What must be equal in both modes, with the judge prompt version and `case_ids`.
SHARED_KEYS = ("eval_set", "eval_set_sha256", "corpus_hash", "provider", "models", "n_runs")


class CompareError(Exception):
    """A series file is unusable, or the two series cannot be compared."""


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value)


def _number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)


def series_problem(data: Any) -> str | None:
    """The first thing wrong with a series summary, or None when it can be used."""
    if not isinstance(data, dict):
        return "not a JSON object"
    for key in (*IDENTITY_KEYS, "case_ids", "cases"):
        if key not in data:
            return f"missing key {key!r}"
    for key in TEXT_KEYS:
        if not _text(data[key]):
            return f"{key!r} must be a non-empty string"
    if data["mode"] not in ("rag", "agentic"):
        return "'mode' must be 'rag' or 'agentic'"
    for key in ("models", "prompt_versions", "params"):
        if not isinstance(data[key], dict) or not data[key]:
            return f"{key!r} must be a non-empty object"
    if not _text(data["prompt_versions"].get("judge")):
        return "'prompt_versions.judge' must be a non-empty string"
    n_runs = data["n_runs"]
    if not isinstance(n_runs, int) or isinstance(n_runs, bool) or n_runs < 1:
        return "'n_runs' must be a positive integer"
    case_ids, cases = data["case_ids"], data["cases"]
    if not isinstance(case_ids, list) or not case_ids or not all(map(_text, case_ids)):
        return "'case_ids' must be a non-empty list of non-empty strings"
    if len(set(case_ids)) != len(case_ids):
        return "'case_ids' holds an id twice"
    if not isinstance(cases, dict) or set(cases) != set(case_ids):
        return "'cases' must be an object with one entry for each of 'case_ids'"
    for case_id, case in cases.items():
        if not isinstance(case, dict) or case.get("kind") not in KINDS:
            return f"case {case_id}: 'kind' must be one of {', '.join(KINDS)}"
        if not _number(case.get("correctness")):
            return f"case {case_id}: 'correctness' must be a finite number"
    return None


def load(path: Path) -> dict[str, Any]:
    """Read and validate one series file; raises `CompareError` naming the first problem."""
    try:
        data = json.loads(path.read_text("utf-8"))
    except OSError as error:
        raise CompareError(f"{path}: cannot read the series: {error}") from error
    except ValueError as error:  # also a file that is not UTF-8
        raise CompareError(f"{path}: not valid JSON: {error}") from error
    problem = series_problem(data)
    if problem:
        raise CompareError(f"{path}: invalid series: {problem}")
    return dict(data)


def check_comparable(a: dict[str, Any], b: dict[str, Any], *, not_worse: bool) -> None:
    """Raise `CompareError` naming the first field that makes the comparison meaningless."""
    pairs = [(key, a[key], b[key]) for key in SHARED_KEYS]
    judges = (a["prompt_versions"]["judge"], b["prompt_versions"]["judge"])
    pairs.append(("prompt_versions.judge", *judges))
    for name, in_a, in_b in pairs:
        if in_a != in_b:
            raise CompareError(f"{name} differs: {in_a!r} in A, {in_b!r} in B")
    if a["case_ids"] != b["case_ids"]:
        raise CompareError("case_ids differ: the two series need the same cases in the same order")
    for case_id in a["case_ids"]:
        if a["cases"][case_id]["kind"] != b["cases"][case_id]["kind"]:
            raise CompareError(f"case {case_id} has another kind in A than in B")
    modes = (a["mode"], b["mode"])
    if not_worse:
        if modes[0] != modes[1]:
            raise CompareError(f"--not-worse needs one mode: A is {modes[0]}, B is {modes[1]}")
        return
    if modes != ("rag", "agentic"):
        raise CompareError(
            f"mode must be rag for A and agentic for B: A is {modes[0]}, B is {modes[1]}"
        )
    if a["git_sha"] != b["git_sha"]:
        raise CompareError(f"git_sha differs: {a['git_sha']!r} in A, {b['git_sha']!r} in B")
    if a["git_sha"] == UNKNOWN_COMMIT:
        raise CompareError(
            f"git_sha is {UNKNOWN_COMMIT!r} in both series, so they show no common commit"
        )


def same_file(a: Path, b: Path) -> bool:
    """True when both paths lead to one existing file, whatever their spelling."""
    try:
        return a.samefile(b)
    except OSError:  # a missing file is reported when it is loaded
        return False


def bootstrap_interval(differences: list[float], seed: int) -> tuple[float, float]:
    """The 95% interval of the mean difference, from resampling the cases with replacement.

    Only `Random.random()` is used: its sequence for a seed is the same in every Python version.
    """
    rng = random.Random(seed)  # noqa: S311 - statistics, not security
    n = len(differences)
    means = sorted(
        fmean([differences[int(rng.random() * n)] for _ in range(n)]) for _ in range(RESAMPLES)
    )
    return means[LOW_RANK - 1], means[HIGH_RANK - 1]


def compare_subset(
    subset: str, kinds: tuple[str, ...], a: dict[str, Any], b: dict[str, Any], seed: int
) -> dict[str, Any] | None:
    """The row of one subset, or None when no case is in it."""
    ids = [case_id for case_id in a["case_ids"] if a["cases"][case_id]["kind"] in kinds]
    if not ids:
        return None
    in_a = [a["cases"][case_id]["correctness"] for case_id in ids]
    in_b = [b["cases"][case_id]["correctness"] for case_id in ids]
    differences = [y - x for x, y in zip(in_a, in_b, strict=True)]
    interval = None
    verdict = "too few cases"
    if len(ids) >= MIN_CASES:
        low, high = bootstrap_interval(differences, seed)
        interval = [low, high]
        verdict = "better" if low > 0 else "worse" if high < 0 else "no difference shown"
    return {
        "subset": subset,
        "n": len(ids),
        "mean_a": fmean(in_a),
        "mean_b": fmean(in_b),
        "difference": fmean(differences),
        "interval": interval,
        "verdict": verdict,
    }


def compare(
    a: dict[str, Any], b: dict[str, Any], seed: int, margin: float | None
) -> dict[str, Any]:
    """Everything the script reports, as written by `--json`; a `margin` means `--not-worse`."""
    if margin is not None and not (math.isfinite(margin) and margin >= 0):
        raise CompareError(f"--not-worse needs a finite margin of 0 or more, not {margin}")
    check_comparable(a, b, not_worse=margin is not None)
    subsets = SUBSETS if margin is None else {"all": KINDS, **SUBSETS}
    rows = [compare_subset(subset, kinds, a, b, seed) for subset, kinds in subsets.items()]
    found = [row for row in rows if row is not None]
    outcome = None
    if margin is not None:
        interval = found[0]["interval"]  # the `all` row: a series has at least one case
        accepted = interval is not None and interval[0] > -margin
        outcome = "accepted" if accepted else "rejected"
    return {
        "seed": seed,
        "resamples": RESAMPLES,
        "margin": margin,
        "outcome": outcome,
        "a": {key: a[key] for key in IDENTITY_KEYS},
        "b": {key: b[key] for key in IDENTITY_KEYS},
        "rows": found,
    }


def render(result: dict[str, Any]) -> str:
    """The table for stdout, with the outcome as the last line in `--not-worse` mode."""
    lines = []
    for label in ("a", "b"):
        side = result[label]
        params = json.dumps(side["params"], sort_keys=True)
        lines.append(
            f"{label.upper()}: {side['name']!r}, mode {side['mode']}, commit {side['git_sha']!r}, "
            f"n_runs {side['n_runs']}, params {params}"
        )
    lines.append(
        f"correctness, B minus A; 95% interval from {result['resamples']} resamples of the cases, "
        f"seed {result['seed']}"
    )
    lines.append("")
    header = ("subset", "n", "mean A", "mean B", "diff", "low", "high")
    lines.append("{:<8} {:>4} {:>7} {:>7} {:>7} {:>7} {:>7}  verdict".format(*header))
    for row in result["rows"]:
        low, high = (f"{end:+.3f}" for end in row["interval"]) if row["interval"] else ("-", "-")
        lines.append(
            f"{row['subset']:<8} {row['n']:>4} {row['mean_a']:>7.3f} {row['mean_b']:>7.3f} "
            f"{row['difference']:>+7.3f} {low:>7} {high:>7}  {row['verdict']}"
        )
    if result["outcome"] is not None:
        lines += ["", f"margin {result['margin']}, decided on the row of all cases", ""]
        lines.append(result["outcome"])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare two eval series, B minus A; exit 1 on a refusal or a rejection."
    )
    parser.add_argument("a", type=Path, metavar="A", help="series.json of rag, or the baseline")
    parser.add_argument(
        "b", type=Path, metavar="B", help="series.json of agentic, or the candidate"
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="default: %(default)s")
    parser.add_argument("--json", type=Path, metavar="OUT", help="also write the result as JSON")
    parser.add_argument(
        "--not-worse",
        type=float,
        metavar="MARGIN",
        help="accept B when the lower end over all cases is above -MARGIN",
    )
    args = parser.parse_args(argv)
    try:
        if args.not_worse is not None and same_file(args.a, args.b):
            # A series compared with itself is always accepted: fail closed on a mistyped path.
            raise CompareError(
                f"--not-worse needs two series, but A and B are the same file: {args.a}"
            )
        result = compare(load(args.a), load(args.b), args.seed, args.not_worse)
        table = render(result)
        # Written before the table is printed, so a failed write leaves stdout empty.
        if args.json is not None:
            args.json.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", "utf-8")
    except CompareError as error:
        print(f"eval_compare: FAIL: {error}", file=sys.stderr)
        return 1
    except Exception as error:  # noqa: BLE001 - fail closed on anything unexpected
        print(f"eval_compare: FAIL: unexpected {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    print(table)
    return 1 if result["outcome"] == "rejected" else 0


if __name__ == "__main__":
    sys.exit(main())

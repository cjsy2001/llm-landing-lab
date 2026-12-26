#!/usr/bin/env python3
"""Generate docs/04-results.md from the two series summaries and their comparison (FR-009).

    python scripts/gen_results.py [--rag SERIES] [--agentic SERIES] [--compare JSON]
                                  [--out FILE] [--check]

`--rag` and `--agentic` are `series.json` files, `--compare` is what `eval_compare.py --json`
writes. Without options it reads eval/reports/series/rag/series.json,
eval/reports/series/agentic/series.json and eval/reports/series/compare-modes.json, and writes
docs/04-results.md. The output depends on the three inputs only: no timestamp, no git call, no
environment. Running it twice gives the same bytes.

`--out FILE` writes (or, with `--check`, compares) another file. `--check` writes nothing and
exits 1 when the file is missing or differs from what would be generated.

Standard library only. Fails closed: an unreadable or incomplete input, a series of the wrong
mode, or a comparison that is not the one of the two series, exits 1 and writes nothing.
"""

import argparse
import json
import math
import sys
import textwrap
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SERIES_DIR = REPO_ROOT / "eval" / "reports" / "series"
DEFAULT_OUT = REPO_ROOT / "docs" / "04-results.md"

MIN_CASES = 8  # as in eval_compare.py: a subset with fewer cases has no interval
KINDS = ("single", "multi", "chained", "wide", "personal")
# The rows of the comparison, in its order, each with the kinds of its cases.
SUBSETS = {
    "single": ("single",),
    "multi": ("multi",),
    "chained": ("chained",),
    "wide": ("wide",),
    "headline": ("chained", "wide"),
    "personal": ("personal",),
}
# The order of the sentences: the main result first, `personal` last.
STORY = ("headline", "chained", "wide", "single", "multi", "personal")
MEANINGS = {
    "single": "the answer is in one document.",
    "multi": "the answer needs more than one document.",
    "chained": "the second fact can only be searched for once the first one is known.",
    "wide": "the answer needs three or more documents.",
    "headline": (
        "`chained` and `wide` together. This is the main comparison of the two ways to search."
    ),
    "personal": "one policy fact together with the caller's own leave balance.",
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
OBJECT_KEYS = ("models", "prompt_versions", "params")
IDENTITY_KEYS = (*TEXT_KEYS, *OBJECT_KEYS, "n_runs")
STATS = ("mean", "min", "max", "stdev")


class ResultsError(Exception):
    """An input cannot be used."""


def is_number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)


def is_count(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def read_object(path: Path, keys: tuple[str, ...]) -> dict[str, Any]:
    """The JSON object in `path`, which must have every one of `keys`."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:  # ValueError: not JSON, or not UTF-8
        raise ResultsError(f"{path}: cannot read the file: {error}") from error
    if not isinstance(data, dict):
        raise ResultsError(f"{path}: not a JSON object")
    missing = [key for key in keys if key not in data]
    if missing:
        raise ResultsError(f"{path}: missing {', '.join(missing)}")
    return data


def load_series(path: Path, mode: str) -> dict[str, Any]:
    series = read_object(path, (*IDENTITY_KEYS, "subsets", "cases"))
    if series["mode"] != mode:
        raise ResultsError(f"{path}: mode is {series['mode']!r}, expected {mode!r}")
    for key in TEXT_KEYS:
        if not isinstance(series[key], str) or not series[key]:
            raise ResultsError(f"{path}: {key} is not a non-empty string")
    for key in OBJECT_KEYS:
        if not isinstance(series[key], dict) or not series[key]:
            raise ResultsError(f"{path}: {key} is not a non-empty object")
    if not is_count(series["n_runs"]) or series["n_runs"] < 1:
        raise ResultsError(f"{path}: n_runs is not a positive whole number")
    cases = series["cases"]
    if not isinstance(cases, dict) or not all(
        isinstance(case, dict) and case.get("kind") in KINDS for case in cases.values()
    ):
        raise ResultsError(f"{path}: cases is not an object of cases with a known kind")
    wanted = [(subset, "correctness", STATS) for subset in SUBSETS]
    wanted += [(kind, "full_source_coverage", ("mean",)) for kind in KINDS]
    for subset, metric, stats in wanted:
        for stat in stats:
            try:
                value = series["subsets"][subset][metric][stat]
            except (KeyError, TypeError):
                value = None
            if not is_number(value):
                raise ResultsError(f"{path}: subsets.{subset}.{metric}.{stat} is not a number")
    return series


def row_problem(row: dict[str, Any]) -> str | None:
    """Why the chapter cannot state this row of the comparison, or None."""
    if not is_count(row.get("n")):
        return "n is not a whole number"
    for key in ("mean_a", "mean_b", "difference"):
        if not is_number(row.get(key)):
            return f"{key} is not a number"
    verdict, interval = row.get("verdict"), row.get("interval")
    if verdict not in ("better", "worse", "no difference shown", "too few cases"):
        return f"unknown verdict {verdict!r}"
    if (verdict == "too few cases") != (row["n"] < MIN_CASES):
        return f"the verdict {verdict!r} does not fit {row['n']} cases"
    if verdict == "too few cases":
        return None if interval is None else "too few cases, but there is an interval"
    if not (isinstance(interval, list) and len(interval) == 2 and all(map(is_number, interval))):
        return "interval is not a pair of numbers"
    low, high = interval
    fits = {"better": low > 0, "worse": high < 0, "no difference shown": low <= 0 <= high}
    return None if fits[verdict] else f"the verdict {verdict!r} does not fit the interval"


def load_comparison(path: Path) -> dict[str, Any]:
    comparison = read_object(path, ("seed", "resamples", "a", "b", "rows"))
    for key in ("seed", "resamples"):
        if not is_count(comparison[key]):
            raise ResultsError(f"{path}: {key} is not a whole number")
    for side in ("a", "b"):
        if not isinstance(comparison[side], dict):
            raise ResultsError(f"{path}: {side} is not an object")
    rows = comparison["rows"]
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ResultsError(f"{path}: rows is not a list of objects")
    if [row.get("subset") for row in rows] != list(SUBSETS):
        raise ResultsError(f"{path}: rows must be the subsets {', '.join(SUBSETS)}, in this order")
    for row in rows:
        problem = row_problem(row)
        if problem:
            raise ResultsError(f"{path}: {row['subset']}: {problem}")
    return comparison


def check_together(
    paths: argparse.Namespace,
    rag: dict[str, Any],
    agentic: dict[str, Any],
    comparison: dict[str, Any],
) -> None:
    """Raise unless the two series can be compared and the comparison is the one of them."""
    for key in ("git_sha", "corpus_hash", "eval_set", "eval_set_sha256", "provider", "models"):
        if rag[key] != agentic[key]:
            raise ResultsError(f"{paths.rag} and {paths.agentic}: {key} differs")
    if rag["n_runs"] != agentic["n_runs"]:
        raise ResultsError(f"{paths.rag} and {paths.agentic}: n_runs differs")
    kinds = [
        {case_id: case["kind"] for case_id, case in s["cases"].items()} for s in (rag, agentic)
    ]
    if kinds[0] != kinds[1]:
        raise ResultsError(f"{paths.rag} and {paths.agentic}: cases differ")
    for side, name, series in (("a", "rag", rag), ("b", "agentic", agentic)):
        for key in IDENTITY_KEYS:
            if key not in comparison[side] or comparison[side][key] != series[key]:
                raise ResultsError(
                    f"{paths.compare}: {side}.{key} is not that of the {name} series"
                )
    for row in comparison["rows"]:
        subset = row["subset"]
        count = sum(case["kind"] in SUBSETS[subset] for case in rag["cases"].values())
        expected = {
            "n": count,
            "mean_a": rag["subsets"][subset]["correctness"]["mean"],
            "mean_b": agentic["subsets"][subset]["correctness"]["mean"],
        }
        for key, value in expected.items():
            # The two means are computed in different orders, so they differ in the last digits.
            if not math.isclose(row[key], value, rel_tol=0.0, abs_tol=1e-9):
                raise ResultsError(f"{paths.compare}: {subset}: {key} is not that of the series")


def pairs(mapping: dict[str, Any]) -> str:
    """`key=value` pairs in the order of the file; a null value is shown as `none`."""
    return ", ".join(
        f"{key}={'none' if value is None else value}" for key, value in mapping.items()
    )


def wrap(text: str, indent: str = "") -> list[str]:
    """One paragraph as lines of at most 100 characters; later lines start with `indent`."""
    return textwrap.wrap(
        text, width=100, subsequent_indent=indent, break_long_words=False, break_on_hyphens=False
    )


def bullet(text: str) -> list[str]:
    return wrap(f"- {text}", indent="  ")


def number(value: float) -> str:
    return f"{value:.3f}"


def signed(value: float) -> str:
    return f"{round(value, 3) + 0.0:+.3f}"  # adding 0.0 turns -0.0 into 0.0


def span(interval: list[float] | None) -> str:
    return "none" if interval is None else f"{signed(interval[0])} to {signed(interval[1])}"


def finding(row: dict[str, Any]) -> str:
    """What one row of the comparison says, in words; the verdict word is that of the row."""
    subset, verdict = row["subset"], row["verdict"]
    rag, agentic = number(row["mean_a"]), number(row["mean_b"])
    start = f"On `{subset}` ({row['n']} cases)"
    if verdict == "too few cases":
        return (
            f"{start}, there are {verdict} for a verdict: the rule needs at least {MIN_CASES},"
            f" so there is no interval. Mean correctness is {agentic} for agentic and {rag}"
            " for rag."
        )
    interval = span(row["interval"])
    if verdict == "no difference shown":
        return (
            f"{start}, there is {verdict} between the modes: mean correctness is {agentic} for"
            f" agentic and {rag} for rag, and the interval of the difference ({interval})"
            " contains zero."
        )
    side = "above" if verdict == "better" else "below"
    return (
        f"{start}, agentic is {verdict} than rag: mean correctness is {agentic} against {rag},"
        f" and the whole interval of the difference ({interval}) is {side} zero."
    )


def measured(rag: dict[str, Any], agentic: dict[str, Any], counts: dict[str, int]) -> list[str]:
    """The section that says which cases were run, how often and with what."""
    n_runs = rag["n_runs"]
    lines = [
        "## What was measured",
        "",
        *wrap(
            f"Each mode has one series of {n_runs} runs over the same {len(rag['cases'])} cases"
            f" of eval set `{rag['eval_set']}`. The score of a case is its mean over the"
            f" {n_runs} runs. Correctness is the judge's score of an answer, from 0 to 1. The"
            " cases are of five kinds, and `headline` is a group of two of them:"
        ),
        "",
    ]
    for subset in SUBSETS:
        lines += bullet(f"`{subset}` ({counts[subset]} cases): {MEANINGS[subset]}")
    lines += ["", "| | rag | agentic |", "|---|---|---|"]
    rows = (
        ("runs", "n_runs", str),
        ("git sha", "git_sha", str),
        ("provider", "provider", str),
        ("models", "models", pairs),
        ("prompt versions", "prompt_versions", pairs),
        ("parameters", "params", pairs),
        ("eval set", "eval_set", str),
        ("eval set hash", "eval_set_sha256", str),
        ("corpus hash", "corpus_hash", str),
    )
    for label, key, show in rows:
        lines.append(f"| {label} | `{show(rag[key])}` | `{show(agentic[key])}` |")
    lines += [
        "",
        *wrap(
            "The model names are the names of the deployments. Which model is behind each"
            " deployment is in [02-hardening.md](02-hardening.md#what-changes)."
        ),
    ]
    return lines


def limits(rag: dict[str, Any], agentic: dict[str, Any], counts: dict[str, int]) -> list[str]:
    """The section on what the numbers cannot be used for."""
    sizes = [counts[subset] for subset in SUBSETS]
    lines = [
        "## What the data does not show",
        "",
        *bullet(
            "`no difference shown` does not mean that the two modes score the same. It means"
            " that these cases cannot tell them apart."
        ),
        *bullet(
            "The interval covers which questions happen to be in the set. Averaging over"
            f" {rag['n_runs']} runs reduces the run-to-run noise in the score of each case, but"
            " the spread between runs is not added to the interval."
        ),
        *bullet(
            "Each interval is at 95% on its own, with no correction for reading six of them."
            " `headline` is made of the `chained` and `wide` cases, so its row is not a separate"
            " piece of evidence."
        ),
        *bullet(
            f"A subset has {min(sizes)} to {max(sizes)} cases. An interval from so few cases is"
            " rough, and that the method fits sets of this size is an assumption, not a test"
            " result."
        ),
        *bullet(
            "The `chained` and `wide` cases were written to be hard for one search. Their rows"
            " say nothing about how often real questions are like them."
        ),
    ]
    judge = "The corpus is small and synthetic. The judge is a model, and no person scored answers."
    if all(s["models"].get("judge") == s["models"].get("chat") for s in (rag, agentic)):
        judge += " The judge is the same deployment as the one that answers."
    if all(s["params"].get("temperature") == "default" for s in (rag, agentic)):
        judge += " The temperature of the model is not set, so answers change from run to run."
    lines += bullet(judge)
    lines += bullet(
        "Only correctness is compared here. Groundedness, retrieval hit rate and latency are in"
        " the series summaries, and this chapter draws no conclusion about cost or speed."
    )
    return lines


def render(rag: dict[str, Any], agentic: dict[str, Any], comparison: dict[str, Any]) -> str:
    n_runs = rag["n_runs"]
    rows = {row["subset"]: row for row in comparison["rows"]}
    counts = {subset: row["n"] for subset, row in rows.items()}
    lines = [
        "# 04. Results",
        "",
        "<!-- Generated by scripts/gen_results.py from eval/reports/series/rag/series.json,",
        "     eval/reports/series/agentic/series.json and eval/reports/series/compare-modes.json.",
        "     Do not edit: change the inputs, then run the script. -->",
        "",
        *wrap(
            "This chapter is generated by `scripts/gen_results.py` from two series summaries and"
            " their comparison. Do not edit it by hand: run"
            " `uv run python scripts/gen_results.py`."
        ),
        "",
        *wrap(
            "The question is whether the agent loop (mode `agentic`) gives more correct answers"
            " than one search and one answer (mode `rag`). What the modes are is in"
            " [02-hardening.md](02-hardening.md#eval) and [03-agentic.md](03-agentic.md#eval)."
            " What a series and a comparison are is in [05-eval-rigor.md](05-eval-rigor.md)."
        ),
        "",
        *measured(rag, agentic, counts),
        "",
        "## The rule",
        "",
        *wrap(
            "For each subset, take agentic minus rag in the mean correctness of each case. Draw"
            " the cases again at random, with replacement"
            f" ({comparison['resamples']:,} resamples, seed {comparison['seed']}), and take the"
            " middle 95% of the mean differences: that is the 95% interval. The verdict is"
            " `better` when the whole interval is above zero, `worse` when it is below zero and"
            " `no difference shown` when it contains zero. A subset with fewer than"
            f" {MIN_CASES} cases gets `too few cases` and no interval. The rule was written"
            " before the series were run."
        ),
        "",
        "## Correctness by subset",
        "",
        "The difference is agentic minus rag, so a positive number is in favour of agentic.",
        "",
        "| Subset | Cases | rag | agentic | Difference | 95% interval | Verdict |",
        "|---|---|---|---|---|---|---|",
    ]
    for subset, row in rows.items():
        lines.append(
            f"| `{subset}` | {row['n']} | {number(row['mean_a'])} | {number(row['mean_b'])}"
            f" | {signed(row['difference'])} | {span(row['interval'])} | {row['verdict']} |"
        )
    lines += ["", "## What the data shows", ""]
    for subset in STORY:
        text = finding(rows[subset])
        if subset == "personal":
            text += (
                " `personal` is not a retrieval result: the answer needs the caller's leave"
                " balance, and mode `rag` has no tool that reads the balance. That is why these"
                " cases are not part of `headline`."
            )
        lines += bullet(text)
    lines += [
        "",
        "## Spread between runs",
        "",
        *wrap(
            f"Each of the {n_runs} runs has its own mean correctness per subset. The table gives"
            " the standard deviation of those means, and the lowest and the highest of them."
        ),
        "",
        "| Subset | rag standard deviation | rag min to max | agentic standard deviation"
        " | agentic min to max |",
        "|---|---|---|---|---|",
    ]
    for subset in SUBSETS:
        cells = []
        for series in (rag, agentic):
            stats = series["subsets"][subset]["correctness"]
            cells.append(number(stats["stdev"]))
            cells.append(f"{number(stats['min'])} to {number(stats['max'])}")
        lines.append(f"| `{subset}` | {' | '.join(cells)} |")
    lines += [
        "",
        "## Full-source coverage of rag",
        "",
        *wrap(
            "Full-source coverage is the share of cases in which one search, with the question as"
            " the query, returned every document that the answer needs. A low share means that"
            " one search is often not enough. The share counts documents only, and a leave"
            " balance is not a document."
        ),
        "",
        "| Kind | Cases | Full-source coverage |",
        "|---|---|---|",
    ]
    for kind in KINDS:
        coverage = rag["subsets"][kind]["full_source_coverage"]["mean"]
        lines.append(f"| `{kind}` | {counts[kind]} | {number(coverage)} |")
    lines += [
        "",
        *limits(rag, agentic, counts),
        "",
        "## The committed files",
        "",
        "- [`series/rag/series.md`](../eval/reports/series/rag/series.md): the rag series",
        "- [`series/agentic/series.md`](../eval/reports/series/agentic/series.md): the agentic"
        " series",
        "- [`series/compare-modes.json`](../eval/reports/series/compare-modes.json): the"
        " comparison",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate docs/04-results.md from two eval series and their comparison."
    )
    parser.add_argument("--rag", type=Path, default=SERIES_DIR / "rag" / "series.json")
    parser.add_argument("--agentic", type=Path, default=SERIES_DIR / "agentic" / "series.json")
    parser.add_argument("--compare", type=Path, default=SERIES_DIR / "compare-modes.json")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="the file to write or check")
    parser.add_argument(
        "--check", action="store_true", help="write nothing; exit 1 if the file is not current"
    )
    args = parser.parse_args(argv)
    try:
        rag = load_series(args.rag, "rag")
        agentic = load_series(args.agentic, "agentic")
        comparison = load_comparison(args.compare)
        check_together(args, rag, agentic, comparison)
        text = render(rag, agentic, comparison)
    except ResultsError as error:
        print(f"gen_results: FAIL: {error}", file=sys.stderr)
        return 1
    except Exception as error:  # noqa: BLE001 - fail closed on anything unexpected
        print(f"gen_results: FAIL: unexpected {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    if args.check:
        try:
            current = args.out.read_text(encoding="utf-8")
        except (OSError, ValueError) as error:
            print(f"gen_results: FAIL: cannot read {args.out}: {error}", file=sys.stderr)
            return 1
        if current != text:
            print(
                f"gen_results: FAIL: {args.out} is not what the series and the comparison"
                " generate; run scripts/gen_results.py",
                file=sys.stderr,
            )
            return 1
        print(f"gen_results: {args.out} is current")
        return 0
    args.out.write_text(text, encoding="utf-8")
    print(f"gen_results: wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

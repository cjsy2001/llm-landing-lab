"""scripts/eval_compare.py: two series in, one verdict per subset out (spec 002, FR-006, FR-007,
FR-008, NFR-001, SC-006; plan.md § Comparison output; research.md R-05).

Written before the code (T011); T012 implements exactly this contract.

Contract under test
-------------------

The script uses the standard library only and imports nothing from `hrbot`. The text
`random.choices` does not appear in it, not even in a comment.

`main(argv: list[str] | None = None) -> int`, and `python scripts/eval_compare.py ...`:

    eval_compare.py A B [--seed N] [--json OUT] [--not-worse MARGIN]

A and B are paths of `series.json` files. The return value is the exit code.

Needed keys of a series file: `name`, `mode`, `provider`, `models`, `prompt_versions` (with
`judge`), `corpus_hash`, `eval_set`, `eval_set_sha256`, `git_sha`, `params`, `n_runs`,
`case_ids`, `cases`; and for each id of `case_ids` an entry in `cases` with `kind` (`single`,
`multi`, `chained`, `wide` or `personal`) and `correctness` (a finite number).

Refusals: return 1, write a message to stderr, write nothing to stdout and no `--json` file.

- An unreadable or invalid file: not there, not UTF-8 JSON, a needed key missing or of the
  wrong value. The message holds the file name.
- A difference in `eval_set`, `eval_set_sha256`, `corpus_hash`, `provider`, `models`,
  `prompt_versions.judge`, `n_runs` or `case_ids`, in both modes. The message holds that name,
  written like this, and none of the other underscore or dotted names.
- Default mode: A must be `mode` rag and B `mode` agentic (equal modes, and the two swapped,
  are refused; the message holds the word `mode`), and `git_sha` must be equal (`git_sha` in
  the message). The planner and answer prompt versions may differ.
- `--not-worse`: the two modes must be equal (`mode` in the message). `git_sha` and the
  planner and answer prompt versions may differ. A and B must be two files: one file given
  twice, also through a link or another spelling of its path, is refused (`same file` in the
  message).
- Default mode: a `git_sha` of `unknown` (a series written without git) is refused, since it
  shows no common commit (`git_sha` in the message). `--not-worse` allows it.

Subsets, picked from `cases` by kind: `single`, `multi`, `chained`, `wide`, `personal` are the
kind of that name, `headline` is chained and wide, `all` is every case. Rows, in this order:
`single`, `multi`, `chained`, `wide`, `headline`, `personal`; `--not-worse` puts `all` first.
A subset with no case has no row.

Per row: `n` cases; `mean_a` and `mean_b`, the means of the per-case `correctness`;
`difference`, B minus A. With 8 cases or more, an interval: the cases of the row are taken in
`case_ids` order, each row starts its own `random.Random(seed)`, and each of 10,000 resamples
draws n indices with `int(rng.random() * n)` and takes the mean of the paired differences;
the ends are the nearest-rank 2.5th and 97.5th percentiles (the 250th and 9750th of the sorted
means). Verdict: `better` when the lower end is above 0, `worse` when the upper end is below 0,
else `no difference shown`. With 1 to 7 cases: `too few cases` and no interval. The default
seed is 20261223.

`--not-worse MARGIN`: the last stdout line is `accepted` or `rejected`. Accepted (return 0) when
the lower end of the `all` row is above -MARGIN; else rejected (return 1), also when `all` has
fewer than 8 cases. No other row changes the outcome. The default mode returns 0 whatever the
verdicts are, and prints neither word as a line.

Table (stdout): one line per row, starting with the subset name (a leading `|` and spaces are
allowed); no other line starts with a subset name. The line holds `n` as an integer, then the
numbers in the order mean A, mean B, difference, lower end, upper end, each with exactly three
decimals (the last two only when there is an interval), and the verdict words.

`--json OUT` (also written when the candidate is rejected) holds nothing but the following,
with numbers not rounded and no path or time, so equal input gives equal bytes:

    {"seed": int, "resamples": 10000,
     "margin": float | null, "outcome": "accepted" | "rejected" | null,   # null: default mode
     "a": {"name", "mode", "provider", "models", "prompt_versions", "corpus_hash",
           "eval_set", "eval_set_sha256", "git_sha", "params", "n_runs"},  # copied from A
     "b": {the same keys, from B},
     "rows": [{"subset": str, "n": int, "mean_a": float, "mean_b": float,
               "difference": float, "interval": [low, high] | null, "verdict": str}, ...]}
"""

import ast
import copy
import importlib.util
import json
import random
import re
import statistics
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from hrbot.eval.metrics import CaseResult
from hrbot.eval.report import build_report
from hrbot.eval.series import summarize_series

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "eval_compare.py"

DEFAULT_SEED = 20261223
RESAMPLES = 10_000
MARGIN = 0.03
SUBSET_KINDS = {
    "all": ("single", "multi", "chained", "wide", "personal"),
    "single": ("single",),
    "multi": ("multi",),
    "chained": ("chained",),
    "wide": ("wide",),
    "headline": ("chained", "wide"),
    "personal": ("personal",),
}
MODE_ROWS = ["single", "multi", "chained", "wide", "headline", "personal"]
NOT_WORSE_ROWS = ["all", *MODE_ROWS]
VERDICTS = ("better", "worse", "no difference shown", "too few cases")
JSON_KEYS = {"seed", "resamples", "margin", "outcome", "a", "b", "rows"}
ROW_KEYS = {"subset", "n", "mean_a", "mean_b", "difference", "interval", "verdict"}
SIDE_KEYS = (
    "name",
    "mode",
    "provider",
    "models",
    "prompt_versions",
    "corpus_hash",
    "eval_set",
    "eval_set_sha256",
    "git_sha",
    "params",
    "n_runs",
)
NEEDED_KEYS = (*SIDE_KEYS, "case_ids", "cases")
# The names that only the message about that very field may hold.
EXACT_NAMES = (
    "eval_set",
    "eval_set_sha256",
    "corpus_hash",
    "n_runs",
    "case_ids",
    "git_sha",
    "prompt_versions.judge",
)
ROW_LINE = re.compile(r"^\s*\|?\s*(all|single|multi|chained|wide|headline|personal)(?![\w-])")
DECIMAL = re.compile(r"[+-]?\d+\.\d{3}(?!\d)")

Series = dict[str, Any]
# One case: (kind, correctness in A, correctness in B).
Case = tuple[str, float, float]


# --------------------------------------------------------------------------- the script


def script_path() -> Path:
    """Checked inside the tests, so every test is listed and fails while there is no script."""
    assert SCRIPT.is_file(), "scripts/eval_compare.py does not exist"
    return SCRIPT


@dataclass
class Result:
    code: int
    out: str
    err: str
    data: Any  # the parsed `--json` file, or None when none was written
    raw: bytes | None  # its bytes

    @property
    def rows(self) -> dict[str, dict[str, Any]]:
        return {row["subset"]: row for row in self.data["rows"]}

    @property
    def table(self) -> list[tuple[str, str]]:
        """(subset name, line) of each table row on stdout, in order."""
        found = ((ROW_LINE.match(line), line) for line in self.out.splitlines())
        return [(match[1], line) for match, line in found if match]

    @property
    def last_line(self) -> str:
        lines = self.out.strip().splitlines()
        return lines[-1].strip() if lines else ""


Run = Callable[..., Result]


@pytest.fixture
def run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> Run:
    """`main([a, b, *options, "--json", <new file>])`, with the temp path cut out of stderr."""
    loaded: list[ModuleType] = []
    calls: list[int] = []

    def load() -> ModuleType:
        if not loaded:
            spec = importlib.util.spec_from_file_location("eval_compare_under_test", script_path())
            assert spec is not None and spec.loader is not None
            module = importlib.util.module_from_spec(spec)
            monkeypatch.setitem(sys.modules, spec.name, module)
            spec.loader.exec_module(module)
            loaded.append(module)
        return loaded[0]

    def call(a: Path, b: Path, *options: str) -> Result:
        module = load()
        calls.append(1)
        out = tmp_path / f"compare-{len(calls)}.json"
        capsys.readouterr()
        code = module.main([str(a), str(b), *options, "--json", str(out)])
        printed = capsys.readouterr()
        raw = out.read_bytes() if out.exists() else None
        return Result(
            code=code,
            out=printed.out,
            err=printed.err.replace(str(tmp_path), "<tmp>"),
            data=None if raw is None else json.loads(raw),
            raw=raw,
        )

    return call


# --------------------------------------------------------------------------- fixture series


def case_id(index: int) -> str:
    return f"HC-{index + 1:03d}"


def series(mode: str, cases: Sequence[tuple[str, float]], **changes: Any) -> Series:
    """A series summary of the shape `hrbot.eval.series` writes, from (kind, correctness)."""
    entries = {
        case_id(index): {
            "kind": kind,
            "correctness": correctness,
            "groundedness": 1.0,
            "full_coverage": False,
        }
        for index, (kind, correctness) in enumerate(cases)
    }
    subsets = {}
    for subset, kinds in SUBSET_KINDS.items():
        values = [correctness for kind, correctness in cases if kind in kinds]
        if values:
            mean = statistics.fmean(values)
            subsets[subset] = {
                "correctness": {"mean": mean, "min": mean, "max": mean, "stdev": 0.0}
            }
    summary: Series = {
        "name": f"fixture-{mode}",
        "mode": mode,
        "provider": "stub",
        "models": {"chat": "chat-1", "embed": "embed-1", "judge": "chat-1"},
        "prompt_versions": {
            "answer": "v1",
            "judge": "v1",
            "planner": "v1" if mode == "agentic" else None,
        },
        "corpus_hash": "f" * 64,
        "eval_set": "v2",
        "eval_set_sha256": "e" * 64,
        "git_sha": "a" * 40,
        "params": {"temperature": 0.0},
        "n_runs": 5,
        "runs": [{"file": f"run-{n:02d}.json", "run_id": f"run-{n}-{mode}"} for n in range(1, 6)],
        "case_ids": list(entries),
        "subsets": subsets,
        "cases": entries,
    }
    return summary | changes


def pair(cases: Sequence[Case], modes: tuple[str, str] = ("rag", "agentic")) -> list[Series]:
    return [
        series(modes[0], [(kind, a) for kind, a, _ in cases]),
        series(modes[1], [(kind, b) for kind, _, b in cases]),
    ]


def write(tmp_path: Path, a: Series, b: Series) -> tuple[Path, Path]:
    paths = (tmp_path / "series-a.json", tmp_path / "series-b.json")
    for path, summary in zip(paths, (a, b), strict=True):
        path.write_text(json.dumps(summary), "utf-8")
    return paths


def files(tmp_path: Path, cases: Sequence[Case], *, same_mode: bool = False) -> tuple[Path, Path]:
    modes = ("agentic", "agentic") if same_mode else ("rag", "agentic")
    return write(tmp_path, *pair(cases, modes))


def constant(kind: str, n: int, a: float, b: float) -> list[Case]:
    return [(kind, a, b)] * n


def spread(kind: str, n: int) -> list[Case]:
    """Differences with many distinct values, of both signs."""
    return [(kind, (i * 7 % 13) / 13, (i * 5 % 17) / 17) for i in range(1, n + 1)]


def reference_interval(cases: Sequence[Case], seed: int) -> list[float]:
    """The interval of the contract, computed here to compare with."""
    differences = [b - a for _, a, b in cases]
    n = len(differences)
    rng = random.Random(seed)  # noqa: S311
    means = sorted(
        sum(differences[int(rng.random() * n)] for _ in range(n)) / n for _ in range(RESAMPLES)
    )
    return [means[250 - 1], means[9750 - 1]]


MIXED: list[Case] = [
    *constant("single", 9, 0.5, 0.75),
    *constant("multi", 8, 0.25, 0.25),
    *constant("chained", 10, 0.0, 0.5),
    *constant("wide", 8, 0.5, 1.0),
    *constant("personal", 11, 0.0, 1.0),
]


def assert_table_matches_json(result: Result) -> None:
    assert [name for name, _ in result.table] == [row["subset"] for row in result.data["rows"]]
    for (_, line), row in zip(result.table, result.data["rows"], strict=True):
        expected = [row["mean_a"], row["mean_b"], row["difference"], *(row["interval"] or [])]
        printed = [float(token) for token in DECIMAL.findall(line)]
        assert printed == pytest.approx(expected, abs=0.000501), line
        assert re.search(rf"(?<![\d.]){row['n']}(?![\d.])", line), line
        assert [v for v in VERDICTS if v in line] == [row["verdict"]], line


# --------------------------------------------------------------------------- verdicts


BETTER: list[Case] = [
    ("chained", i / 16, i / 16 + gain)
    for i, gain in enumerate([0.125, 0.25, 0.0625, 0.375, 0.125, 0.5, 0.1875, 0.25])
]
SYMMETRIC: list[Case] = [("chained", 0.5, 1.0), ("chained", 0.5, 0.0)] * 4


@pytest.mark.parametrize(
    ("cases", "verdict"),
    [
        pytest.param(BETTER, "better", id="all-gains"),
        pytest.param([(k, b, a) for k, a, b in BETTER], "worse", id="all-losses"),
        pytest.param(SYMMETRIC, "no difference shown", id="symmetric"),
        pytest.param(constant("chained", 8, 0.5, 0.5), "no difference shown", id="no-change"),
        # One case of 8 differs: many resamples miss it, so that end of the interval is 0.
        pytest.param(
            [*constant("chained", 7, 0.5, 0.5), ("chained", 0.25, 0.75)],
            "no difference shown",
            id="lower-end-is-0",
        ),
        pytest.param(
            [*constant("chained", 7, 0.5, 0.5), ("chained", 0.75, 0.25)],
            "no difference shown",
            id="upper-end-is-0",
        ),
    ],
)
def test_verdict_of_a_constructed_difference(
    run: Run, tmp_path: Path, cases: list[Case], verdict: str
) -> None:
    result = run(*files(tmp_path, cases))
    assert result.code == 0, result.err
    assert [name for name, _ in result.table] == ["chained", "headline"]
    assert all(verdict in line for _, line in result.table), result.out
    for row in result.rows.values():
        assert row["verdict"] == verdict
        assert row["n"] == 8
        low, high = row["interval"]
        assert low <= row["difference"] <= high
        assert (low > 0) == (verdict == "better")
        assert (high < 0) == (verdict == "worse")
    assert_table_matches_json(result)


@pytest.mark.parametrize("n", range(1, 8))
def test_1_to_7_cases_are_too_few_and_get_no_interval(run: Run, tmp_path: Path, n: int) -> None:
    cases = [*constant("single", 8, 0.5, 0.75), *constant("personal", n, 0.25, 1.0)]
    result = run(*files(tmp_path, cases))
    assert result.code == 0, result.err
    assert result.rows["personal"] == {
        "subset": "personal",
        "n": n,
        "mean_a": 0.25,
        "mean_b": 1.0,
        "difference": 0.75,
        "interval": None,
        "verdict": "too few cases",
    }
    assert result.rows["single"]["verdict"] == "better"
    assert_table_matches_json(result)


@pytest.mark.parametrize(
    ("kinds", "rows"),
    [
        (("single",), ["single"]),
        (("single", "multi"), ["single", "multi"]),
        (("chained",), ["chained", "headline"]),
        (("wide",), ["wide", "headline"]),
        (("personal",), ["personal"]),
        (("multi", "personal"), ["multi", "personal"]),
    ],
)
@pytest.mark.parametrize("not_worse", [False, True], ids=["modes", "not-worse"])
def test_a_subset_without_a_case_has_no_row(
    run: Run, tmp_path: Path, kinds: tuple[str, ...], rows: list[str], not_worse: bool
) -> None:
    cases = [case for kind in kinds for case in constant(kind, 8, 0.5, 0.5)]
    options = ["--not-worse", str(MARGIN)] if not_worse else []
    result = run(*files(tmp_path, cases, same_mode=not_worse), *options)
    assert result.code == 0, result.err
    expected = ["all", *rows] if not_worse else rows
    assert [name for name, _ in result.table] == expected
    assert [row["subset"] for row in result.data["rows"]] == expected


# --------------------------------------------------------------------------- rows and numbers


@pytest.mark.parametrize("not_worse", [False, True], ids=["modes", "not-worse"])
def test_rows_their_order_and_their_cases_by_kind(
    run: Run, tmp_path: Path, not_worse: bool
) -> None:
    options = ["--not-worse", str(MARGIN)] if not_worse else []
    result = run(*files(tmp_path, MIXED, same_mode=not_worse), *options)
    assert result.code == 0, result.err
    names = NOT_WORSE_ROWS if not_worse else MODE_ROWS
    assert [name for name, _ in result.table] == names
    assert [row["subset"] for row in result.data["rows"]] == names
    for row in result.data["rows"]:
        assert set(row) == ROW_KEYS
        chosen = [case for case in MIXED if case[0] in SUBSET_KINDS[row["subset"]]]
        assert row["n"] == len(chosen), row
        mean_a = statistics.fmean(a for _, a, _ in chosen)
        mean_b = statistics.fmean(b for _, _, b in chosen)
        assert row["mean_a"] == pytest.approx(mean_a, abs=1e-12), row
        assert row["mean_b"] == pytest.approx(mean_b, abs=1e-12), row
        assert row["difference"] == pytest.approx(mean_b - mean_a, abs=1e-12), row
    assert result.rows["headline"]["n"] == 18  # never the personal cases (FR-011)
    assert_table_matches_json(result)


def test_default_mode_prints_no_all_row_and_no_outcome(run: Run, tmp_path: Path) -> None:
    worse = [(kind, b, a) for kind, a, b in MIXED]
    result = run(*files(tmp_path, worse))
    assert result.code == 0, result.err  # a `worse` verdict is a result, not a failure
    assert "all" not in [name for name, _ in result.table]
    assert "all" not in result.rows
    assert not {"accepted", "rejected"} & {line.strip() for line in result.out.splitlines()}
    assert result.data["margin"] is None
    assert result.data["outcome"] is None


@pytest.mark.parametrize("difference", [0.25, -0.25, 0.0])
def test_interval_of_a_constant_difference_is_that_constant(
    run: Run, tmp_path: Path, difference: float
) -> None:
    """The cases differ a lot and their paired differences not at all: resampling is paired."""
    cases = [("wide", a, a + difference) for a in (0.25, 0.75, 0.5, 0.25, 0.75, 0.5)] * 2
    result = run(*files(tmp_path, cases))
    assert result.code == 0, result.err
    assert result.rows["wide"]["difference"] == difference
    assert result.rows["wide"]["interval"] == [difference, difference]


def test_interval_follows_the_rule_of_the_contract(run: Run, tmp_path: Path) -> None:
    """Seeded `int(rng.random() * n)` draws, a generator per row, nearest-rank percentiles."""
    single, chained = spread("single", 11), spread("chained", 14)
    result = run(*files(tmp_path, [*single, *chained]))
    assert result.code == 0, result.err
    for name, cases in (("single", single), ("chained", chained), ("headline", chained)):
        expected = reference_interval(cases, DEFAULT_SEED)
        assert result.rows[name]["interval"] == pytest.approx(expected, rel=0, abs=1e-12), name
    assert_table_matches_json(result)


# --------------------------------------------------------------------------- seed, JSON


def test_json_holds_the_seed_the_resamples_and_both_identities(run: Run, tmp_path: Path) -> None:
    a, b = pair(MIXED)
    result = run(*write(tmp_path, a, b))
    assert result.code == 0, result.err
    assert set(result.data) == JSON_KEYS
    assert result.data["seed"] == DEFAULT_SEED
    assert result.data["resamples"] == RESAMPLES
    assert result.data["a"] == {key: a[key] for key in SIDE_KEYS}
    assert result.data["b"] == {key: b[key] for key in SIDE_KEYS}


def test_same_seed_gives_byte_identical_json_and_table(run: Run, tmp_path: Path) -> None:
    cases = spread("chained", 20)
    paths = files(tmp_path, cases)
    first = run(*paths)
    second = run(*paths)
    explicit = run(*paths, "--seed", str(DEFAULT_SEED))
    assert first.code == 0, first.err
    assert first.raw is not None
    assert first.raw == second.raw == explicit.raw
    assert first.out == second.out == explicit.out
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    moved = run(*files(elsewhere, cases))
    assert moved.raw == first.raw, "the output depends on the input files, not on their paths"


def test_another_seed_gives_another_interval(run: Run, tmp_path: Path) -> None:
    cases = spread("chained", 20)
    paths = files(tmp_path, cases)
    one = run(*paths, "--seed", "1")
    two = run(*paths, "--seed", "2")
    assert (one.code, two.code) == (0, 0), one.err + two.err
    assert (one.data["seed"], two.data["seed"]) == (1, 2)
    assert one.rows["chained"]["interval"] != two.rows["chained"]["interval"]
    for seed, result in ((1, one), (2, two)):
        expected = reference_interval(cases, seed)
        assert result.rows["chained"]["interval"] == pytest.approx(expected, rel=0, abs=1e-12)
    assert one.rows["chained"]["difference"] == two.rows["chained"]["difference"]


# --------------------------------------------------------------------------- refusals


def assert_refused(result: Result) -> None:
    assert result.code == 1, result.out + result.err
    assert result.err.strip(), "a refusal says why on stderr"
    assert result.out == ""
    assert result.raw is None, "a refusal writes no --json file"


def names(message: str, word: str) -> bool:
    return re.search(rf"(?<![\w.]){re.escape(word)}(?!\w)", message) is not None


def rename_last_case(summary: Series) -> None:
    last = summary["case_ids"][-1]
    summary["case_ids"][-1] = "HC-999"
    summary["cases"]["HC-999"] = summary["cases"].pop(last)


def drop_last_case(summary: Series) -> None:
    del summary["cases"][summary["case_ids"].pop()]


OTHER: dict[str, tuple[str, Callable[[Series], object]]] = {
    "eval_set": ("eval_set", lambda s: s.update(eval_set="v3")),
    "eval_set_sha256": ("eval_set_sha256", lambda s: s.update(eval_set_sha256="0" * 64)),
    "corpus_hash": ("corpus_hash", lambda s: s.update(corpus_hash="0" * 64)),
    "provider": ("provider", lambda s: s.update(provider="azure")),
    "models": ("models", lambda s: s["models"].update(chat="chat-2")),
    "judge-prompt": ("prompt_versions.judge", lambda s: s["prompt_versions"].update(judge="v2")),
    "n_runs": ("n_runs", lambda s: s.update(n_runs=3)),
    "case-renamed": ("case_ids", rename_last_case),
    "case-missing": ("case_ids", drop_last_case),
}


@pytest.mark.parametrize("not_worse", [False, True], ids=["modes", "not-worse"])
@pytest.mark.parametrize("change", OTHER)
def test_series_that_differ_are_refused_and_the_field_is_named(
    run: Run, tmp_path: Path, change: str, not_worse: bool
) -> None:
    field, edit = OTHER[change]
    a, b = pair(MIXED, ("agentic", "agentic") if not_worse else ("rag", "agentic"))
    b = copy.deepcopy(b)
    edit(b)
    options = ["--not-worse", str(MARGIN)] if not_worse else []
    result = run(*write(tmp_path, a, b), *options)
    assert_refused(result)
    assert names(result.err, field), result.err
    others = [name for name in EXACT_NAMES if name != field and names(result.err, name)]
    assert others == [], result.err


@pytest.mark.parametrize(
    "modes",
    [("rag", "rag"), ("agentic", "agentic"), ("agentic", "rag")],
    ids=["rag-rag", "agentic-agentic", "swapped"],
)
def test_default_mode_needs_rag_then_agentic(
    run: Run, tmp_path: Path, modes: tuple[str, str]
) -> None:
    result = run(*write(tmp_path, *pair(MIXED, modes)))
    assert_refused(result)
    assert names(result.err, "mode"), result.err


def test_default_mode_refuses_two_commits(run: Run, tmp_path: Path) -> None:
    a, b = pair(MIXED)
    result = run(*write(tmp_path, a, b | {"git_sha": "b" * 40}))
    assert_refused(result)
    assert names(result.err, "git_sha"), result.err


def test_default_mode_refuses_an_unknown_commit(run: Run, tmp_path: Path) -> None:
    """Two series written without git both say `unknown`, which proves no common commit."""
    a, b = pair(MIXED)
    result = run(*write(tmp_path, a | {"git_sha": "unknown"}, b | {"git_sha": "unknown"}))
    assert_refused(result)
    assert names(result.err, "git_sha"), result.err


def test_not_worse_allows_an_unknown_commit(run: Run, tmp_path: Path) -> None:
    a, b = pair(MIXED, ("agentic", "agentic"))
    paths = write(tmp_path, a | {"git_sha": "unknown"}, b | {"git_sha": "unknown"})
    result = run(*paths, "--not-worse", str(MARGIN))
    assert result.code == 0, result.err
    assert result.last_line == "accepted"


@pytest.mark.parametrize("spelling", ["same", "dotted", "link"])
def test_not_worse_refuses_one_file_given_twice(run: Run, tmp_path: Path, spelling: str) -> None:
    """A baseline compared with itself is always `accepted`, so a mistyped path must not pass."""
    path, _ = write(tmp_path, *pair(MIXED, ("agentic", "agentic")))
    other = path
    if spelling == "dotted":
        other = path.parent / "." / path.name
    elif spelling == "link":
        other = tmp_path / "link.json"
        other.symlink_to(path)
    result = run(path, other, "--not-worse", str(MARGIN))
    assert_refused(result)
    assert "same file" in result.err, result.err


@pytest.mark.parametrize("modes", [("rag", "agentic"), ("agentic", "rag")], ids=["up", "down"])
def test_not_worse_refuses_two_modes(run: Run, tmp_path: Path, modes: tuple[str, str]) -> None:
    result = run(*write(tmp_path, *pair(MIXED, modes)), "--not-worse", str(MARGIN))
    assert_refused(result)
    assert names(result.err, "mode"), result.err


@pytest.mark.parametrize("mode", ["rag", "agentic"])
def test_not_worse_accepts_other_commits_and_prompt_versions(
    run: Run, tmp_path: Path, mode: str
) -> None:
    a, b = pair(MIXED, (mode, mode))
    b = copy.deepcopy(b)
    b["git_sha"] = "b" * 40
    b["prompt_versions"].update(planner="v2", answer="v2")
    result = run(*write(tmp_path, a, b), "--not-worse", str(MARGIN))
    assert result.code == 0, result.err
    assert result.last_line == "accepted"
    assert result.data["b"]["git_sha"] == "b" * 40
    assert result.data["b"]["prompt_versions"]["planner"] == "v2"


def assert_bad_file(result: Result, *file_names: str) -> None:
    assert_refused(result)
    assert any(name in result.err for name in file_names), result.err


@pytest.mark.parametrize("position", [0, 1], ids=["a", "b"])
@pytest.mark.parametrize(
    "content",
    [
        pytest.param(None, id="missing"),
        pytest.param("a directory", id="directory"),
        pytest.param(b"", id="empty"),
        pytest.param(b"not json {", id="not-json"),
        pytest.param(b"\xff\xfe\x00", id="not-utf-8"),
        pytest.param(b"[]", id="a-list"),
        pytest.param(b"{}", id="no-keys"),
    ],
)
def test_an_unreadable_or_invalid_file_is_refused(
    run: Run, tmp_path: Path, content: bytes | str | None, position: int
) -> None:
    paths = list(files(tmp_path, MIXED))
    bad = tmp_path / "bad-series.json"
    if isinstance(content, str):
        bad.mkdir()
    elif content is not None:
        bad.write_bytes(content)
    paths[position] = bad
    assert_bad_file(run(*paths), bad.name)


@pytest.mark.parametrize("key", [*NEEDED_KEYS, "prompt_versions.judge"])
def test_a_file_without_a_needed_key_is_refused(run: Run, tmp_path: Path, key: str) -> None:
    """Removed from both files, so that two equal gaps cannot pass as equal values."""
    both = copy.deepcopy(pair(MIXED))
    for summary in both:
        if key == "prompt_versions.judge":
            del summary["prompt_versions"]["judge"]
        else:
            del summary[key]
    assert_bad_file(run(*write(tmp_path, *both)), "series-a.json", "series-b.json")


CORRUPT: dict[str, Callable[[Series], object]] = {
    "no-kind": lambda s: s["cases"]["HC-001"].pop("kind"),
    "unknown-kind": lambda s: s["cases"]["HC-001"].update(kind="tricky"),
    "no-correctness": lambda s: s["cases"]["HC-001"].pop("correctness"),
    "null-correctness": lambda s: s["cases"]["HC-001"].update(correctness=None),
    "text-correctness": lambda s: s["cases"]["HC-001"].update(correctness="1.0"),
    "nan-correctness": lambda s: s["cases"]["HC-001"].update(correctness=float("nan")),
    "case-without-entry": lambda s: s["cases"].pop("HC-001"),
    "cases-not-a-dict": lambda s: s.update(cases=list(s["cases"].values())),
}


@pytest.mark.parametrize("change", CORRUPT)
def test_a_file_with_a_broken_case_is_refused(run: Run, tmp_path: Path, change: str) -> None:
    a, b = copy.deepcopy(pair(MIXED))
    CORRUPT[change](b)
    assert_bad_file(run(*write(tmp_path, a, b)), "series-b.json")


# --------------------------------------------------------------------------- not worse


def not_worse(run: Run, tmp_path: Path, cases: list[Case], margin: float = MARGIN) -> Result:
    return run(*files(tmp_path, cases, same_mode=True), "--not-worse", str(margin))


def assert_outcome(result: Result, outcome: str, margin: float = MARGIN) -> None:
    assert result.code == (0 if outcome == "accepted" else 1), result.out + result.err
    assert result.last_line == outcome, result.out
    assert result.table[0][0] == "all"
    assert set(result.data) == JSON_KEYS  # written for a rejected candidate too
    assert result.data["outcome"] == outcome
    assert result.data["margin"] == margin
    assert_table_matches_json(result)


def test_not_worse_accepts_when_only_a_small_subset_is_below_the_margin(
    run: Run, tmp_path: Path
) -> None:
    cases = [*constant("single", 100, 0.5, 0.5), *constant("chained", 8, 0.5, 0.375)]
    result = not_worse(run, tmp_path, cases)
    assert [name for name, _ in result.table] == ["all", "single", "chained", "headline"]
    assert result.rows["chained"]["interval"] == [-0.125, -0.125]
    assert result.rows["chained"]["verdict"] == "worse"
    assert result.rows["all"]["interval"][0] > -MARGIN
    assert_outcome(result, "accepted")


@pytest.mark.parametrize(
    "cases",
    [
        pytest.param(constant("single", 20, 0.75, 0.5), id="every-case-lower"),
        # The mean difference is 0: it is the lower end of the interval that decides.
        pytest.param(
            [*constant("single", 10, 0.0, 1.0), *constant("single", 10, 1.0, 0.0)],
            id="wide-interval",
        ),
        # A subset that is better does not help.
        pytest.param(
            [*constant("single", 40, 0.75, 0.5), *constant("chained", 8, 0.5, 0.75)],
            id="a-better-subset",
        ),
    ],
)
def test_not_worse_rejects_when_all_is_not_above_minus_the_margin(
    run: Run, tmp_path: Path, cases: list[Case]
) -> None:
    result = not_worse(run, tmp_path, cases)
    assert result.rows["all"]["interval"][0] < -MARGIN
    assert_outcome(result, "rejected")


@pytest.mark.parametrize(
    ("margin", "outcome"), [(0.25, "rejected"), (0.3, "accepted"), (0.2, "rejected")]
)
def test_not_worse_needs_the_lower_end_strictly_above_minus_the_margin(
    run: Run, tmp_path: Path, margin: float, outcome: str
) -> None:
    result = not_worse(run, tmp_path, constant("single", 8, 0.75, 0.5), margin)
    assert result.rows["all"]["interval"] == [-0.25, -0.25]
    assert_outcome(result, outcome, margin)


@pytest.mark.parametrize("n", [1, 7])
def test_not_worse_rejects_fewer_than_8_cases_even_when_better(
    run: Run, tmp_path: Path, n: int
) -> None:
    result = not_worse(run, tmp_path, constant("single", n, 0.25, 0.75))
    assert result.rows["all"]["verdict"] == "too few cases"
    assert result.rows["all"]["interval"] is None
    assert_outcome(result, "rejected")


# --------------------------------------------------------------------------- the real shape


def real_summary(mode: str, correctness: float) -> Series:
    """A summary made by `hrbot.eval.series` itself from two run reports."""
    results = [
        CaseResult(
            id=case_id(index),
            hops=2,
            split="test",
            kind="chained",
            full_coverage=False,
            retrieval_hit=True,
            groundedness=1.0,
            correctness=correctness,
            latency_ms=100,
        )
        for index in range(8)
    ]
    report = build_report(
        run_id=f"2026-12-23T10-00-00Z-{mode}",
        mode=mode,
        git_sha="a" * 40,
        models={"chat": "chat-1", "embed": "embed-1", "judge": "chat-1"},
        prompt_versions={
            "answer": "v1",
            "judge": "v1",
            "planner": "v1" if mode == "agentic" else None,
        },
        provider="stub",
        corpus_hash="f" * 64,
        eval_set="v2",
        temperature=0.0,
        results=results,
        eval_set_sha256="e" * 64,
    )
    return summarize_series(mode, [("run-01.json", report), ("run-02.json", report)])


def test_summaries_written_by_the_series_module_are_read(run: Run, tmp_path: Path) -> None:
    a, b = real_summary("rag", 0.5), real_summary("agentic", 0.75)
    result = run(*write(tmp_path, a, b))
    assert result.code == 0, result.err
    assert [name for name, _ in result.table] == ["chained", "headline"]
    assert result.rows["chained"]["interval"] == [0.25, 0.25]
    assert result.rows["chained"]["verdict"] == "better"


# --------------------------------------------------------------------------- the script itself


@pytest.mark.parametrize("refused", [False, True], ids=["compares", "refuses"])
def test_runs_as_a_script_and_exits_with_the_code(tmp_path: Path, refused: bool) -> None:
    script = script_path()
    modes = ("rag", "rag") if refused else ("rag", "agentic")
    a, b = write(tmp_path, *pair(MIXED, modes))
    done = subprocess.run(  # noqa: S603
        [sys.executable, str(script), str(a), str(b)],
        capture_output=True,
        text=True,
        cwd=tmp_path,
        timeout=120,
        check=False,
    )
    assert done.returncode == (1 if refused else 0), done.stderr
    assert bool(done.stderr.strip()) is refused
    assert bool(done.stdout.strip()) is not refused
    assert {p.name for p in tmp_path.iterdir()} == {a.name, b.name}  # no --json, no file


def test_script_does_not_use_random_choices_or_hrbot() -> None:
    source = script_path().read_text("utf-8")
    assert "random.choices" not in source
    assert "import hrbot" not in source
    assert "from hrbot" not in source


def test_script_imports_the_standard_library_only() -> None:
    imported: set[str] = set()
    for node in ast.walk(ast.parse(script_path().read_text("utf-8"))):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "no relative import in a script"
            imported.add(str(node.module))
    assert {name for name in imported if name.split(".")[0] not in sys.stdlib_module_names} == set()

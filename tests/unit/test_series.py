"""Series of eval runs (spec 002, FR-004, FR-005; plan.md § Series identity and layout).

Written before the code (T008); T009 implements exactly this API. Names and signatures assumed:

`hrbot.eval.series` (standard library imports only)
- `IDENTITY_FIELDS`: the report keys every run of a series must share.
- `SeriesError(Exception)`: its message names the differing field (`case_ids` for the case ids).
- `summarize_series(name: str, runs: Sequence[tuple[str, Mapping[str, Any]]]) -> dict`, each item
  being (run file name, run report). The result has exactly `SUMMARY_KEYS` below. `runs` is a list
  of `{"file", "run_id"}`; `case_ids` is in run order; `subsets[subset][metric]` is
  `{"mean", "min", "max", "stdev"}` (sample standard deviation, 0 for one run), and a subset with
  no case is left out; `cases[case_id]` is `{"kind", "correctness", "groundedness",
  "full_coverage"}`.
- `render_series_markdown(summary) -> str`: the lines `- mode: <mode>`, `- n_runs: <n>` and
  `- git sha: <sha>`, the name, and one table row `| <subset> | ...` per subset.

`hrbot.eval.report.series_dir(provider: str, name: str) -> Path`: `eval/reports/series/<name>` for
azure, `eval/reports/<provider>/series/<name>` for any other provider.

CLI: `hrbot eval --mode M --set F --runs N --series NAME [--limit L] [--fresh] [--out DIR]`
- the series folder is `series_dir(provider, NAME)`, or `DIR/NAME` with `--out`; it gets
  `run-01.json`, `run-01.md`, ..., `series.json`, `series.md` and nothing else (no `latest-*`);
- a wrong use of the options exits non-zero, names the option on stderr and writes nothing;
- an existing run file that matches is kept; one that does not makes the command exit 1, with the
  file name and the field on stderr, and nothing is written;
- `--fresh` (stub only) first removes the run and summary files of the series;
- the commit of a run and of the series identity is `hrbot.eval.runner.git_sha()`, looked up on
  the `runner` module when called.
"""

import ast
import copy
import importlib
import json
import math
import os
import sys
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from hrbot.cli import main
from hrbot.eval.metrics import CaseResult
from hrbot.eval.report import build_report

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
SUMMARY_KEYS = {*IDENTITY_FIELDS, "name", "n_runs", "runs", "case_ids", "subsets", "cases"}
METRICS = {
    "retrieval_hit_rate",
    "groundedness",
    "correctness",
    "p95_latency_ms",
    "full_source_coverage",
}
STATS = {"mean", "min", "max", "stdev"}
SHA = "a" * 40
OTHER_SHA = "b" * 40


def series_module() -> Any:
    """Imported inside the tests, so this file collects before the module exists."""
    return importlib.import_module("hrbot.eval.series")


# --- A. the summary -------------------------------------------------------------------------


def run_report(
    number: int,
    *,
    c: tuple[float, float] = (1.0, 0.0),
    g: tuple[float, float] = (1.0, 0.5),
    ms: tuple[int, int] = (100, 50),
    hit: bool = True,
) -> dict[str, Any]:
    """A run report of two cases: EC-001 (`single`, covered) and HC-001 (`chained`, not)."""
    results = [
        CaseResult(
            id="EC-001",
            hops=1,
            split="test",
            kind="single",
            full_coverage=True,
            retrieval_hit=hit,
            groundedness=g[0],
            correctness=c[0],
            latency_ms=ms[0],
        ),
        CaseResult(
            id="HC-001",
            hops=2,
            split="test",
            kind="chained",
            full_coverage=False,
            retrieval_hit=True,
            groundedness=g[1],
            correctness=c[1],
            latency_ms=ms[1],
        ),
    ]
    return build_report(
        run_id=f"2026-12-23T10-0{number}-00Z-rag",
        mode="rag",
        git_sha=SHA,
        models={"chat": "chat-1", "embed": "embed-1", "judge": "chat-1"},
        prompt_versions={"answer": "v1", "judge": "v1", "planner": None},
        provider="stub",
        corpus_hash="f" * 64,
        eval_set="v2",
        temperature=0.0,
        results=results,
        eval_set_sha256="e" * 64,
    )


def three_runs() -> list[tuple[str, dict[str, Any]]]:
    return [
        ("run-01.json", run_report(1, c=(1.0, 0.0), g=(1.0, 0.5), ms=(100, 50))),
        ("run-02.json", run_report(2, c=(0.5, 0.5), g=(1.0, 0.5), ms=(300, 50))),
        ("run-03.json", run_report(3, c=(0.75, 1.0), g=(0.25, 0.5), ms=(200, 50), hit=False)),
    ]


def stats(mean: float, low: float, high: float, stdev: float) -> Any:
    return pytest.approx({"mean": mean, "min": low, "max": high, "stdev": stdev})


def test_series_module_imports_the_standard_library_only() -> None:
    tree = ast.parse(Path(series_module().__file__).read_text("utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "a relative import is an hrbot import"
            imported.add(str(node.module))
    outside = {name for name in imported if name.split(".")[0] not in sys.stdlib_module_names}
    assert outside == set()


def test_identity_fields() -> None:
    assert series_module().IDENTITY_FIELDS == IDENTITY_FIELDS


def test_summary_has_exactly_the_listed_keys_and_nothing_else_of_the_runs() -> None:
    """NFR-004: no endpoint, tenant or subscription value can reach a committed summary."""
    runs = three_runs()
    for _, report in runs:
        report["azure_openai_endpoint"] = "https://leak.example.invalid"
        report["tenant_id"] = "leak-tenant"
        report["subscription_id"] = "leak-subscription"
        report["cases"][0]["endpoint"] = "leak-case"
    summary = series_module().summarize_series("name-1", runs)
    assert set(summary) == SUMMARY_KEYS
    assert all(set(run) == {"file", "run_id"} for run in summary["runs"])
    for metrics in summary["subsets"].values():
        assert set(metrics) == METRICS
        assert all(set(values) == STATS for values in metrics.values())
    for entry in summary["cases"].values():
        assert set(entry) == {"kind", "correctness", "groundedness", "full_coverage"}
    assert "leak" not in json.dumps(summary)


def test_summary_copies_the_identity_and_lists_the_runs_and_cases() -> None:
    runs = three_runs()
    summary = series_module().summarize_series("name-1", runs)
    first = runs[0][1]
    assert {key: summary[key] for key in IDENTITY_FIELDS} == {
        key: first[key] for key in IDENTITY_FIELDS
    }
    assert summary["name"] == "name-1"
    assert summary["n_runs"] == 3
    assert summary["runs"] == [{"file": file, "run_id": report["run_id"]} for file, report in runs]
    assert summary["case_ids"] == ["EC-001", "HC-001"]


def test_summary_statistics_per_subset_and_metric() -> None:
    subsets = series_module().summarize_series("s", three_runs())["subsets"]
    assert set(subsets) == {"all", "single", "chained", "headline"}
    every = subsets["all"]
    assert every["correctness"] == stats(0.625, 0.5, 0.875, math.sqrt(0.046875))
    assert every["p95_latency_ms"] == stats(200, 100, 300, 100)
    assert every["full_source_coverage"] == stats(0.5, 0.5, 0.5, 0.0)
    single = subsets["single"]
    assert single["correctness"] == stats(0.75, 0.5, 1.0, 0.25)
    assert single["groundedness"] == stats(0.75, 0.25, 1.0, math.sqrt(0.1875))
    assert single["retrieval_hit_rate"] == stats(2 / 3, 0.0, 1.0, math.sqrt(1 / 3))
    chained = subsets["chained"]
    assert chained["correctness"] == stats(0.5, 0.0, 1.0, 0.5)
    assert chained["groundedness"] == stats(0.5, 0.5, 0.5, 0.0)
    assert chained["full_source_coverage"] == stats(0.0, 0.0, 0.0, 0.0)
    assert subsets["headline"] == chained


def test_summary_of_one_run_has_standard_deviation_zero() -> None:
    summary = series_module().summarize_series("s", three_runs()[:1])
    assert summary["n_runs"] == 1
    for metrics in summary["subsets"].values():
        for values in metrics.values():
            assert values["stdev"] == 0
            assert values["mean"] == values["min"] == values["max"]


def test_summary_per_case_means() -> None:
    cases = series_module().summarize_series("s", three_runs())["cases"]
    assert list(cases) == ["EC-001", "HC-001"]
    assert cases["EC-001"] == {
        "kind": "single",
        "correctness": pytest.approx(0.75),
        "groundedness": pytest.approx(0.75),
        "full_coverage": True,
    }
    assert cases["HC-001"] == {
        "kind": "chained",
        "correctness": pytest.approx(0.5),
        "groundedness": pytest.approx(0.5),
        "full_coverage": False,
    }


def test_a_subset_without_a_case_is_left_out() -> None:
    runs = three_runs()
    assert runs[0][1]["metrics"]["multi"] == {}  # reported by a run, with no case
    assert "multi" not in series_module().summarize_series("s", runs)["subsets"]


def test_a_metric_the_runs_do_not_have_is_left_out() -> None:
    report = run_report(1)
    for metrics in report["metrics"].values():
        metrics.pop("full_source_coverage", None)
    subsets = series_module().summarize_series("s", [("run-01.json", report)])["subsets"]
    assert set(subsets["all"]) == METRICS - {"full_source_coverage"}


OTHER_VALUE: dict[str, Any] = {
    "mode": "agentic",
    "provider": "azure",
    "models": {"chat": "chat-2", "embed": "embed-1", "judge": "chat-1"},
    "prompt_versions": {"answer": "v1", "judge": "v1", "planner": "v2"},
    "corpus_hash": "0" * 64,
    "eval_set": "v1",
    "eval_set_sha256": "0" * 64,
    "git_sha": OTHER_SHA,
    "params": {"temperature": "default"},
}


@pytest.mark.parametrize("field", IDENTITY_FIELDS)
def test_runs_that_differ_in_an_identity_field_are_refused(field: str) -> None:
    series = series_module()
    runs = three_runs()
    runs[2][1][field] = copy.deepcopy(OTHER_VALUE[field])
    with pytest.raises(series.SeriesError, match=rf"\b{field}\b"):
        series.summarize_series("s", runs)


@pytest.mark.parametrize("change", ["renamed", "dropped", "added"])
def test_runs_that_differ_in_their_case_ids_are_refused(change: str) -> None:
    series = series_module()
    runs = three_runs()
    cases = runs[1][1]["cases"]
    if change == "renamed":
        cases[1]["id"] = "HC-002"
    elif change == "dropped":
        del cases[1]
    else:
        cases.append(cases[1] | {"id": "HC-002"})
    with pytest.raises(series.SeriesError, match=r"\bcase_ids\b"):
        series.summarize_series("s", runs)


def test_a_series_without_a_run_is_refused() -> None:
    series = series_module()
    with pytest.raises(series.SeriesError):
        series.summarize_series("s", [])


def test_markdown_has_the_header_and_one_row_per_subset() -> None:
    series = series_module()
    summary = series.summarize_series("name-1", three_runs())
    lines = series.render_series_markdown(summary).splitlines()
    assert any("name-1" in line for line in lines)
    for line in ("- mode: rag", "- n_runs: 3", f"- git sha: {SHA}"):
        assert line in lines
    for name in summary["subsets"]:
        assert sum(line.startswith(f"| {name} |") for line in lines) == 1, name
    assert not any(line.startswith("| multi |") for line in lines)


@pytest.mark.parametrize(
    ("provider", "expected"),
    [("azure", "eval/reports/series/abc"), ("stub", "eval/reports/stub/series/abc")],
)
def test_series_dir_by_provider(provider: str, expected: str) -> None:
    from hrbot.eval import report

    assert report.series_dir(provider, "abc") == Path(expected)


# --- B. the series run through the CLI -------------------------------------------------------


def eval_line(case_id: str, question: str, source: str) -> str:
    return json.dumps(
        {
            "id": case_id,
            "question": question,
            "expected_answer": "answer",
            "expected_sources": [source],
            "hops": 1,
            "split": "test",
        }
    )


@pytest.fixture
def eval_set(tmp_path: Path) -> Path:
    lines = [
        eval_line("EC-001", "How many weeks of parental leave do I get?", "leave/parental.md"),
        eval_line("EC-002", "How many days of parental leave can I take?", "leave/parental.md"),
        eval_line("EC-003", "Who approves parental leave?", "leave/parental.md"),
    ]
    path = tmp_path / "v2.jsonl"
    path.write_text("\n".join(lines) + "\n", "utf-8")
    return path


@pytest.fixture
def work(tmp_path: Path, corpus_index: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An empty working directory with the stub provider, so default paths stay out of the repo."""
    from hrbot.eval import runner

    directory = tmp_path / "work"
    directory.mkdir()
    monkeypatch.chdir(directory)
    monkeypatch.setenv("PROVIDER", "stub")
    monkeypatch.setenv("INDEX_PATH", str(corpus_index))
    monkeypatch.setattr(runner, "git_sha", lambda: SHA)
    return directory


def commit(monkeypatch: pytest.MonkeyPatch, sha: str) -> None:
    from hrbot.eval import runner

    monkeypatch.setattr(runner, "git_sha", lambda: sha)


def exit_code(argv: list[str]) -> int:
    try:
        return main(argv)
    except SystemExit as stop:
        return int(stop.code or 0)


def series_argv(eval_set: Path, runs: int, *extra: str, name: str = "abc") -> list[str]:
    base = ["eval", "--mode", "rag", "--set", str(eval_set)]
    return [*base, "--runs", str(runs), "--series", name, *extra]


def folder(work: Path, name: str = "abc") -> Path:
    return work / "eval" / "reports" / "stub" / "series" / name


def expected_files(runs: int) -> set[str]:
    names = {f"run-{n:02d}.{ext}" for n in range(1, runs + 1) for ext in ("json", "md")}
    return names | {"series.json", "series.md"}


def files_under(directory: Path) -> set[Path]:
    return {p.relative_to(directory) for p in directory.rglob("*") if p.is_file()}


def snapshot(directory: Path) -> dict[str, tuple[bytes, int]]:
    """Name to (bytes, mtime), after setting an old mtime, so any rewrite shows."""
    state = {}
    for path in sorted(directory.iterdir()):
        os.utime(path, ns=(1_000_000_000, 1_000_000_000))
        state[path.name] = (path.read_bytes(), path.stat().st_mtime_ns)
    return state


def current(directory: Path) -> dict[str, tuple[bytes, int]]:
    return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in sorted(directory.iterdir())}


def load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text("utf-8"))


def test_series_run_writes_the_runs_and_the_summary_and_no_latest(
    work: Path, eval_set: Path
) -> None:
    assert exit_code(series_argv(eval_set, 3)) == 0
    out = folder(work)
    # G-02: the series folder is all there is, so no `latest-rag.*` anywhere.
    assert files_under(work) == {out.relative_to(work) / name for name in expected_files(3)}
    summary = load(out / "series.json")
    assert set(summary) == SUMMARY_KEYS
    assert (summary["name"], summary["n_runs"], summary["mode"]) == ("abc", 3, "rag")
    assert summary["provider"] == "stub"
    assert summary["git_sha"] == SHA
    assert summary["eval_set_sha256"] == sha256(eval_set.read_bytes()).hexdigest()
    assert summary["case_ids"] == ["EC-001", "EC-002", "EC-003"]
    reports = [load(out / f"run-{n:02d}.json") for n in (1, 2, 3)]
    assert summary["runs"] == [
        {"file": f"run-{n:02d}.json", "run_id": report["run_id"]}
        for n, report in enumerate(reports, start=1)
    ]
    assert [c["id"] for c in reports[0]["cases"]] == summary["case_ids"]
    assert reports[0]["run_id"] in (out / "run-01.md").read_text("utf-8")
    series = series_module()
    assert summary == series.summarize_series(
        "abc", [(f"run-{n:02d}.json", report) for n, report in enumerate(reports, start=1)]
    )
    assert (out / "series.md").read_text("utf-8") == series.render_series_markdown(summary)


def test_series_run_honours_limit(work: Path, eval_set: Path) -> None:
    assert exit_code(series_argv(eval_set, 2, "--limit", "2")) == 0
    summary = load(folder(work) / "series.json")
    assert summary["n_runs"] == 2
    assert summary["case_ids"] == ["EC-001", "EC-002"]


def test_series_run_with_out_writes_below_that_directory(
    work: Path, eval_set: Path, tmp_path: Path
) -> None:
    out = tmp_path / "out"
    assert exit_code(series_argv(eval_set, 1, "--out", str(out))) == 0
    assert files_under(out) == {Path("abc") / name for name in expected_files(1)}
    assert files_under(work) == set()


@pytest.mark.parametrize(
    ("options", "named"),
    [
        (["--runs", "2"], "--series"),
        (["--series", "abc"], "--runs"),
        (["--runs", "0", "--series", "abc"], "--runs"),
        (["--runs", "2", "--series", "a b"], "--series"),
        (["--runs", "2", "--series", "a_b"], "--series"),
        (["--runs", "2", "--series", "a.b"], "--series"),
        (["--runs", "2", "--series", "a/b"], "--series"),
        (["--runs", "2", "--series", ".."], "--series"),
        (["--runs", "2", "--series", ""], "--series"),
        (["--runs", "2", "--series", "abc\n"], "--series"),
    ],
)
def test_a_wrong_use_of_the_series_options_writes_nothing(
    work: Path,
    eval_set: Path,
    capsys: pytest.CaptureFixture[str],
    options: list[str],
    named: str,
) -> None:
    assert exit_code(["eval", "--mode", "rag", "--set", str(eval_set), *options]) != 0
    error = capsys.readouterr().err
    assert "unrecognized arguments" not in error
    assert named in error
    assert list(work.rglob("*")) == []


def test_resume_keeps_a_matching_run_and_adds_the_missing_one(work: Path, eval_set: Path) -> None:
    assert exit_code(series_argv(eval_set, 1)) == 0
    out = folder(work)
    before = snapshot(out)
    assert exit_code(series_argv(eval_set, 2)) == 0
    after = current(out)
    assert set(after) == expected_files(2)
    for name in ("run-01.json", "run-01.md"):
        assert after[name] == before[name]
    summary = load(out / "series.json")
    assert summary["n_runs"] == 2
    assert [r["file"] for r in summary["runs"]] == ["run-01.json", "run-02.json"]


@pytest.mark.parametrize("field", ["git_sha", "eval_set_sha256", "case_ids"])
def test_resume_refuses_a_run_that_does_not_match(
    work: Path,
    eval_set: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    field: str,
) -> None:
    extra: list[str] = []
    if field == "git_sha":
        commit(monkeypatch, OTHER_SHA)  # a run of another commit
    assert exit_code(series_argv(eval_set, 1)) == 0
    if field == "git_sha":
        commit(monkeypatch, SHA)
    elif field == "eval_set_sha256":
        eval_set.write_bytes(eval_set.read_bytes() + b"\n")  # same cases and label, new bytes
    else:
        extra = ["--limit", "2"]
    out = folder(work)
    before = snapshot(out)
    capsys.readouterr()
    assert exit_code(series_argv(eval_set, 2, *extra)) == 1
    error = capsys.readouterr().err
    assert "run-01.json" in error
    assert field in error
    assert current(out) == before


def test_fresh_replaces_a_stale_stub_series(
    work: Path, eval_set: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """G-01: stub series of an earlier commit are replaced, not an error for ever."""
    commit(monkeypatch, OTHER_SHA)
    assert exit_code(series_argv(eval_set, 3)) == 0
    out = folder(work)
    (out / "notes.txt").write_text("not a file of the series", "utf-8")
    commit(monkeypatch, SHA)
    assert exit_code(series_argv(eval_set, 2, "--fresh")) == 0
    assert {p.name for p in out.iterdir()} == expected_files(2) | {"notes.txt"}
    assert [load(out / f"run-{n:02d}.json")["git_sha"] for n in (1, 2)] == [SHA, SHA]
    summary = load(out / "series.json")
    assert (summary["n_runs"], summary["git_sha"]) == (2, SHA)


def test_fresh_without_an_earlier_series_just_runs(work: Path, eval_set: Path) -> None:
    assert exit_code(series_argv(eval_set, 1, "--fresh")) == 0
    assert {p.name for p in folder(work).iterdir()} == expected_files(1)


def test_fresh_is_refused_for_azure_before_anything_happens(
    work: Path,
    eval_set: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from hrbot import cli, providers
    from hrbot.eval import runner

    calls: list[object] = []

    def no_provider(settings: object) -> None:
        calls.append(settings)
        raise AssertionError("the refusal must come before any provider call")

    for module in (providers, runner, cli):
        monkeypatch.setattr(module, "get_provider", no_provider, raising=False)
    monkeypatch.setenv("PROVIDER", "azure")
    monkeypatch.delenv("AZURE_OPENAI_ENDPOINT", raising=False)
    out = work / "eval" / "reports" / "series" / "abc"
    out.mkdir(parents=True)
    for name in expected_files(1):
        (out / name).write_text("committed Azure result\n", "utf-8")
    before = snapshot(out)
    assert exit_code(series_argv(eval_set, 2, "--fresh")) != 0
    error = capsys.readouterr().err
    assert "unrecognized arguments" not in error
    assert "--fresh" in error
    assert calls == []
    assert current(out) == before
    assert files_under(work) == {out.relative_to(work) / name for name in expected_files(1)}

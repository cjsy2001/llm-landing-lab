"""Run an eval set through the RAG pipeline in process and score each answer (plan.md § Evaluation).

No HTTP: the runner wires the settings, the store and the provider like `hrbot.api.app` does and
calls the guarded pipeline (`hrbot.rag.pipeline.run`) directly, so an eval question meets the same
guardrails as an API request and a refusal shows in the report. `latency_ms` is the time from the
question to the final answer, judge call excluded. `TEMPERATURE` (`Settings.chat_temperature`)
goes to both the answer call and the judge call.

`run_coverage` measures only `full_coverage`: one embedding per case, no chat or judge call.
`run_series` runs the same eval several times into one folder and continues an unfinished series.
"""

import json
import shutil
import subprocess
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hrbot.agent import loop as agent_loop
from hrbot.agent.loop import AgentResult
from hrbot.agent.planner import PLANNER_PROMPT_VERSION
from hrbot.api.principal import Principal
from hrbot.config import Settings
from hrbot.eval.judge import JUDGE_PROMPT_VERSION, JudgeParseError, score_answer
from hrbot.eval.metrics import (
    HEADLINE_KINDS,
    KINDS,
    CaseResult,
    full_coverage,
    kind_from_hops,
    retrieval_hit,
)
from hrbot.eval.report import (
    SERIES_FILE,
    build_report,
    make_run_id,
    run_stem,
    write_run,
    write_series,
)
from hrbot.eval.series import SeriesError, check_run, summarize_series
from hrbot.index.store import SearchHit, SqliteVectorStore, VectorStore
from hrbot.providers import get_provider
from hrbot.providers.base import EmbeddingProvider
from hrbot.providers.errors import GuardrailRefusal
from hrbot.rag import pipeline
from hrbot.rag.answer import PROMPT_VERSION
from hrbot.rag.retrieve import retrieve

MODES = ("rag", "agentic")
SUBSETS = (*KINDS, "headline")  # the values of `--subset`
SPLITS = ("test", "dev")


class EvalError(RuntimeError):
    """The run cannot produce an honest report: bad input, a missing mode or a failed judge."""


@dataclass(frozen=True)
class EvalCase:
    """One line of an eval set (data-model.md § EvalCase)."""

    id: str
    question: str
    expected_answer: str
    expected_sources: tuple[str, ...]
    hops: int
    split: str
    kind: str = ""  # one of `KINDS`; left empty, it follows from `hops`

    def __post_init__(self) -> None:
        if not self.kind:
            object.__setattr__(self, "kind", kind_from_hops(self.hops))


@dataclass(frozen=True)
class Asked:
    """What the pipeline returned for one question.

    A guardrail refusal fills `refused` and `refusal_code`; the fixed "I don't know" answer is
    not a refusal. `hits` are the passages the model was given (after the passage guardrail).
    """

    hits: Sequence[SearchHit]
    text: str
    refused: bool = False
    refusal_code: str | None = None


def _text(row: dict[str, Any], key: str, where: str) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise EvalError(f"{where}: {key!r} must be a non-empty string")
    return value


def parse_case(line: str, where: str) -> EvalCase:
    """Read and validate one JSON line of an eval set."""
    try:
        row = json.loads(line)
    except ValueError as error:
        raise EvalError(f"{where}: not valid JSON: {error}") from error
    if not isinstance(row, dict):
        raise EvalError(f"{where}: not a JSON object")
    sources = row.get("expected_sources")
    if (
        not isinstance(sources, list)
        or not sources
        or not all(isinstance(s, str) and s for s in sources)
    ):
        raise EvalError(f"{where}: 'expected_sources' must be a non-empty list of strings")
    hops = row.get("hops")
    if isinstance(hops, bool) or not isinstance(hops, int) or hops < 1:
        raise EvalError(f"{where}: 'hops' must be an integer of at least 1")
    split = row.get("split")
    if split not in SPLITS:
        raise EvalError(f"{where}: 'split' must be one of {', '.join(SPLITS)}")
    kind = row.get("kind", kind_from_hops(hops))
    if not isinstance(kind, str) or kind not in KINDS:
        raise EvalError(f"{where}: 'kind' must be one of {', '.join(KINDS)}")
    return EvalCase(
        id=_text(row, "id", where),
        question=_text(row, "question", where),
        expected_answer=_text(row, "expected_answer", where),
        expected_sources=tuple(sources),
        hops=hops,
        split=split,
        kind=kind,
    )


def load_cases(path: Path) -> list[EvalCase]:
    """All cases of an eval set, in file order; blank lines are skipped."""
    try:
        text = path.read_text("utf-8")
    except OSError as error:
        raise EvalError(f"cannot read the eval set {path}: {error}") from error
    cases = [
        parse_case(line, f"{path}:{number}")
        for number, line in enumerate(text.splitlines(), start=1)
        if line.strip()
    ]
    ids = [c.id for c in cases]
    if len(set(ids)) != len(ids):
        raise EvalError(f"{path}: case ids are not unique")
    return cases


def select_cases(
    cases: Sequence[EvalCase], *, subset: str | None = None, limit: int | None = None
) -> list[EvalCase]:
    """The `test` cases to run, in file order.

    `dev` cases are never run (they only tune thresholds). `subset` filters by kind (`headline`
    is `chained` and `wide`), and `limit` then keeps the first N of what is left, so `--limit 10`
    always means 10 scored cases.
    """
    chosen = [c for c in cases if c.split == "test"]
    if subset is not None:
        kinds = HEADLINE_KINDS if subset == "headline" else (subset,)
        chosen = [c for c in chosen if c.kind in kinds]
    if limit is not None:
        chosen = chosen[:limit]
    return chosen


def git_sha() -> str:
    """`git rev-parse HEAD`, or "unknown" when git or the repository is not there."""
    git = shutil.which("git")
    if git is None:
        return "unknown"
    try:
        done = subprocess.run(  # noqa: S603 - the resolved git binary and fixed arguments
            [git, "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    sha = done.stdout.strip()
    return sha if done.returncode == 0 and sha else "unknown"


def _provider_with_index(settings: Settings) -> pipeline.Provider:
    """The provider of a run; the index it searches must exist."""
    provider = get_provider(settings)  # a ProviderError surfaces to the caller
    if not settings.index_path.is_file():
        raise EvalError(
            f"no index at {settings.index_path}; "
            "run `make ingest` (or `hrbot ingest data/corpus`) first"
        )
    return provider


def _open_index(settings: Settings, provider: pipeline.Provider) -> SqliteVectorStore:
    return SqliteVectorStore(
        settings.index_path,
        provider_id=provider.provider_id,
        model_id=provider.embedding_model,
        dimension=provider.dimension,
        read_only=True,
    )


def measure_coverage(
    case: EvalCase, *, store: VectorStore, provider: EmbeddingProvider, settings: Settings
) -> bool | None:
    """Whether one retrieval of the question itself returns every expected source.

    None when the question could not be embedded, so nothing was measured.
    """
    try:
        hits = retrieve(
            case.question,
            store=store,
            provider=provider,
            threshold=settings.relevance_threshold,
        )
    except GuardrailRefusal:
        return None
    return full_coverage(case.expected_sources, hits)


def run_coverage(
    cases: Sequence[EvalCase],
    *,
    settings: Settings,
    on_case: Callable[[EvalCase, bool | None], None] | None = None,
) -> list[tuple[EvalCase, bool | None]]:
    """`measure_coverage` of every case: no chat call, no judge call, no report."""
    if not cases:
        raise EvalError("no cases to run")
    provider = _provider_with_index(settings)
    results: list[tuple[EvalCase, bool | None]] = []
    with _open_index(settings, provider) as store:
        for case in cases:
            covered = measure_coverage(case, store=store, provider=provider, settings=settings)
            results.append((case, covered))
            if on_case is not None:
                on_case(case, covered)
    return results


@dataclass(frozen=True)
class SubsetCoverage:
    """Full-source coverage of one subset. `share` is None when a case was not measured."""

    subset: str
    cases: int
    covered: int
    share: float | None


def coverage_by_subset(results: Sequence[tuple[EvalCase, bool | None]]) -> list[SubsetCoverage]:
    """`all`, then each subset of `SUBSETS`, leaving out the ones without a case."""
    summary = []
    for name in ("all", *SUBSETS):
        kinds = KINDS if name == "all" else HEADLINE_KINDS if name == "headline" else (name,)
        values = [covered for case, covered in results if case.kind in kinds]
        if not values:
            continue
        covered_count = sum(value is True for value in values)
        share = None if None in values else covered_count / len(values)
        summary.append(SubsetCoverage(name, len(values), covered_count, share))
    return summary


def run_eval(
    cases: Sequence[EvalCase],
    *,
    mode: str,
    settings: Settings,
    eval_set: str,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    on_case: Callable[[int, int, CaseResult], None] | None = None,
    eval_set_sha256: str | None = None,
) -> dict[str, Any]:
    """Run `cases` and return the report. Raises `EvalError` (a failed judge names the case)."""
    if mode not in MODES:
        raise EvalError(f"--mode must be one of {', '.join(MODES)}")
    if not cases:
        raise EvalError("no cases to run")
    provider = _provider_with_index(settings)
    temperature = settings.chat_temperature
    principal = Principal(settings.demo_principal_id)
    results: list[CaseResult] = []
    with _open_index(settings, provider) as store:
        corpus_hash = store.corpus_hash()
        gate = pipeline.make_gate(store, settings)
        for number, case in enumerate(cases, start=1):
            started = time.perf_counter()
            result: pipeline.PipelineResult | AgentResult
            if mode == "agentic":
                # The eval has one caller, the demo principal, so a balance question is
                # answered for `DEMO_EMPLOYEE_ID`.
                result = agent_loop.run(
                    case.question,
                    store=store,
                    provider=provider,
                    settings=settings,
                    gate=gate,
                    principal=principal,
                )
            else:
                result = pipeline.run(
                    case.question, store=store, provider=provider, settings=settings, gate=gate
                )
            latency_ms = max(0, int((time.perf_counter() - started) * 1000))
            # Coverage describes the question, not the mode (research.md R-02): one retrieval of
            # the question itself, after the timed part and with no chat call.
            covered = measure_coverage(case, store=store, provider=provider, settings=settings)
            asked = Asked(
                hits=result.hits,
                text=result.text,
                refused=result.refused,
                refusal_code=result.refusal_code,
            )
            try:
                scores = score_answer(
                    provider,
                    question=case.question,
                    answer=asked.text,
                    expected_answer=case.expected_answer,
                    passages=[hit.text for hit in asked.hits],
                    temperature=temperature,
                )
            except JudgeParseError as error:
                raise EvalError(f"the judge failed on case {case.id}: {error}") from error
            scored = CaseResult(
                id=case.id,
                hops=case.hops,
                split=case.split,
                retrieval_hit=retrieval_hit(case.expected_sources, asked.hits),
                groundedness=scores.groundedness,
                correctness=scores.correctness,
                latency_ms=latency_ms,
                refused=asked.refused,
                refusal_code=asked.refusal_code,
                kind=case.kind,
                full_coverage=covered,
            )
            results.append(scored)
            if on_case is not None:
                on_case(number, len(cases), scored)
    return _report(
        provider,
        settings=settings,
        run_id=make_run_id(mode, now()),
        mode=mode,
        corpus_hash=corpus_hash,
        eval_set=eval_set,
        eval_set_sha256=eval_set_sha256,
        results=results,
    )


def _report(
    provider: pipeline.Provider,
    *,
    settings: Settings,
    run_id: str,
    mode: str,
    corpus_hash: str,
    eval_set: str,
    eval_set_sha256: str | None,
    results: Sequence[CaseResult],
) -> dict[str, Any]:
    """The report of a run of this commit with this provider and these settings."""
    return build_report(
        run_id=run_id,
        mode=mode,
        git_sha=git_sha(),
        models={
            "chat": provider.chat_model,
            "embed": provider.embedding_model,
            "judge": provider.chat_model,
        },
        # The planner belongs to the agent loop; a rag run has none, so none is claimed.
        prompt_versions={
            "answer": PROMPT_VERSION,
            "judge": JUDGE_PROMPT_VERSION,
            "planner": PLANNER_PROMPT_VERSION if mode == "agentic" else None,
        },
        provider=provider.provider_id,
        corpus_hash=corpus_hash,
        eval_set=eval_set,
        temperature=settings.temperature_label,
        results=results,
        eval_set_sha256=eval_set_sha256,
    )


def _series_files(out_dir: Path) -> list[tuple[Path, int | None, str]]:
    """(path, run number or None for the summary, extension) of the files the series owns."""
    if not out_dir.is_dir():
        return []
    found = []
    for path in out_dir.iterdir():
        match = SERIES_FILE.fullmatch(path.name)
        if match:
            number = match["number"]
            found.append((path, None if number is None else int(number), match["ext"]))
    return found


def _load_run(path: Path) -> dict[str, Any]:
    try:
        report = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError) as error:
        raise SeriesError(f"{path.name}: cannot read the run report: {error}") from error
    if not isinstance(report, dict):
        raise SeriesError(f"{path.name}: not a run report")
    return report


def run_series(
    cases: Sequence[EvalCase],
    *,
    name: str,
    runs: int,
    out_dir: Path,
    mode: str,
    settings: Settings,
    eval_set: str,
    eval_set_sha256: str,
    fresh: bool = False,
    on_case: Callable[[int, int, CaseResult], None] | None = None,
    on_run: Callable[[int, Path, bool], None] | None = None,
) -> dict[str, Any]:
    """Bring the series in `out_dir` up to `runs` runs and return its summary.

    A run file of the same identity and cases is kept, so an interrupted series continues where
    it stopped. One that differs raises `SeriesError` before anything is written. The summary
    covers every run file of the folder and is rewritten after each run. `fresh` first removes
    the files of the series; it is refused for azure, whose series are committed results.
    `on_run` gets the run number, its JSON file and whether it was kept.
    """
    if fresh and settings.provider == "azure":
        raise EvalError(
            "--fresh is refused for the azure provider: an Azure series is never overwritten"
        )
    if not cases:
        raise EvalError("no cases to run")
    provider = _provider_with_index(settings)
    with _open_index(settings, provider) as store:
        expected = _report(
            provider,
            settings=settings,
            run_id="",
            mode=mode,
            corpus_hash=store.corpus_hash(),
            eval_set=eval_set,
            eval_set_sha256=eval_set_sha256,
            results=[],
        )
    case_ids = [case.id for case in cases]
    if fresh:
        for path, _, _ in _series_files(out_dir):
            path.unlink()
    done: dict[int, tuple[str, dict[str, Any]]] = {}
    for path, number, extension in _series_files(out_dir):
        if number is None or extension != "json":
            continue
        report = _load_run(path)
        check_run(path.name, report, expected, case_ids)
        done[number] = (path.name, report)

    def save_summary() -> dict[str, Any]:
        summary = summarize_series(name, [done[number] for number in sorted(done)])
        write_series(summary, out_dir)
        return summary

    for number in range(1, runs + 1):
        kept = number in done
        if kept:
            path = out_dir / f"{run_stem(number)}.json"
        else:
            report = run_eval(
                cases,
                mode=mode,
                settings=settings,
                eval_set=eval_set,
                eval_set_sha256=eval_set_sha256,
                on_case=on_case,
            )
            # A commit made while the series runs must not end up in it.
            check_run(f"{run_stem(number)}.json", report, expected, case_ids)
            path = write_run(report, out_dir, number)
            done[number] = (path.name, report)
            save_summary()
        if on_run is not None:
            on_run(number, path, kept)
    return save_summary()

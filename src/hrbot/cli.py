"""The `hrbot` command: `hrbot ingest`, `hrbot eval` and `hrbot domain-check`."""

import argparse
import hashlib
import re
import sqlite3
import sys
from collections.abc import Sequence
from pathlib import Path

from hrbot import __version__
from hrbot.config import Settings
from hrbot.eval.domain import load_domain_cases, run_domain_check, write_domain_report
from hrbot.eval.metrics import CaseResult
from hrbot.eval.report import default_out_dir, series_dir, write_report
from hrbot.eval.runner import (
    MODES,
    SUBSETS,
    EvalCase,
    EvalError,
    coverage_by_subset,
    load_cases,
    run_coverage,
    run_eval,
    run_series,
    select_cases,
)
from hrbot.eval.series import SeriesError
from hrbot.index.store import ProviderMismatchError, SqliteVectorStore
from hrbot.ingest.pipeline import ingest
from hrbot.providers import ProviderError, get_provider

DEFAULT_CORPUS = Path("data/corpus")
DEFAULT_EVAL_SET = Path("eval/sets/v1.jsonl")
DEFAULT_DOMAIN_SET = Path("eval/sets/domain-v1.jsonl")


def _positive_int(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return value


def _series_name(text: str) -> str:
    """A series name is a folder name, so nothing that could leave the series directory."""
    if not re.fullmatch(r"[A-Za-z0-9-]+", text):
        raise argparse.ArgumentTypeError("must be letters, digits and hyphens only")
    return text


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line and return the exit code."""
    parser = argparse.ArgumentParser(prog="hrbot", description="HR assistant")
    parser.add_argument("--version", action="version", version=f"hrbot {__version__}")
    commands = parser.add_subparsers(dest="command")
    ingest_parser = commands.add_parser(
        "ingest", help="build or update the index from a corpus directory"
    )
    ingest_parser.add_argument(
        "corpus",
        nargs="?",
        type=Path,
        default=DEFAULT_CORPUS,
        help=f"corpus root (default: {DEFAULT_CORPUS}); directories below it that start "
        "with '_' are skipped",
    )
    ingest_parser.add_argument(
        "--index",
        type=Path,
        default=None,
        help="index file (default: INDEX_PATH, which is data/index/hr-<provider>.sqlite)",
    )
    eval_parser = commands.add_parser(
        "eval", help="run an eval set through the pipeline and write a scored report"
    )
    eval_parser.add_argument("--mode", choices=MODES, required=True, help="pipeline to evaluate")
    eval_parser.add_argument(
        "--set", dest="eval_set", type=Path, default=DEFAULT_EVAL_SET, help="eval set (JSON lines)"
    )
    eval_parser.add_argument(
        "--subset",
        choices=SUBSETS,
        default=None,
        help="only the cases of one kind; headline is chained and wide",
    )
    eval_parser.add_argument(
        "--limit",
        type=_positive_int,
        default=None,
        help="run only the first N test cases (after --subset)",
    )
    eval_parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="report directory (default: eval/reports for azure, eval/reports/stub for the stub)",
    )
    eval_parser.add_argument(
        "--coverage-only",
        action="store_true",
        help="only measure full-source coverage: no chat or judge call and no report "
        "(--mode and --out have no effect)",
    )
    eval_parser.add_argument(
        "--runs",
        type=_positive_int,
        default=None,
        help="run the eval N times as a series (needs --series); runs that exist are kept",
    )
    eval_parser.add_argument(
        "--series",
        type=_series_name,
        default=None,
        help="series name (letters, digits, hyphens): the folder series/NAME below the report "
        "directory, or NAME below --out",
    )
    eval_parser.add_argument(
        "--fresh",
        action="store_true",
        help="remove the files of the series first and run all N again (refused for azure)",
    )
    domain_parser = commands.add_parser(
        "domain-check",
        help="run the test half of the domain set through the pipeline and write the report",
    )
    domain_parser.add_argument(
        "--set",
        dest="domain_set",
        type=Path,
        default=DEFAULT_DOMAIN_SET,
        help="domain set (JSON lines)",
    )
    domain_parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="report directory (default: eval/reports for azure, eval/reports/stub for the stub)",
    )
    args = parser.parse_args(argv)
    if args.command == "ingest":
        return _ingest(args.corpus, args.index)
    if args.command == "eval":
        if (args.runs is None) != (args.series is None):
            eval_parser.error("--runs N and --series NAME go together")
        if args.fresh and args.runs is None:
            eval_parser.error("--fresh needs --runs and --series")
        if args.coverage_only and args.runs is not None:
            eval_parser.error("--coverage-only cannot be used with --runs")
        if args.coverage_only:
            return _coverage(args.eval_set, args.subset, args.limit)
        if args.runs is not None:
            return _series(
                args.mode,
                args.eval_set,
                args.subset,
                args.limit,
                args.out,
                name=args.series,
                runs=args.runs,
                fresh=args.fresh,
            )
        return _eval(args.mode, args.eval_set, args.subset, args.limit, args.out)
    if args.command == "domain-check":
        return _domain_check(args.domain_set, args.out)
    parser.print_help()
    return 0


def _ingest(corpus: Path, index: Path | None) -> int:
    settings = Settings()  # read now, not cached: the environment decides the provider and index
    path = index if index is not None else settings.index_path
    try:
        provider = get_provider(settings)
        with SqliteVectorStore(
            path,
            provider_id=provider.provider_id,
            model_id=provider.embedding_model,
            dimension=provider.dimension,
        ) as store:
            result = ingest(corpus, store, provider)
    except (FileNotFoundError, ProviderError, ProviderMismatchError) as error:
        print(f"ingest: {error}", file=sys.stderr)
        return 1
    print(
        f"ingest: documents={result.documents} added={result.added} "
        f"unchanged={result.unchanged} removed={result.removed} index={path}"
    )
    return 0


def _print_scored(number: int, total: int, result: CaseResult) -> None:
    print(
        f"eval: {number}/{total} {result.id} hit={str(result.retrieval_hit).lower()} "
        f"correctness={result.correctness:.2f} latency_ms={result.latency_ms}"
    )


def _eval(
    mode: str, eval_set: Path, subset: str | None, limit: int | None, out: Path | None
) -> int:
    settings = Settings()  # read now, not cached: the environment decides the provider and index
    try:
        cases = select_cases(load_cases(eval_set), subset=subset, limit=limit)
        eval_set_sha256 = hashlib.sha256(eval_set.read_bytes()).hexdigest()
        report = run_eval(
            cases,
            mode=mode,
            settings=settings,
            eval_set=eval_set.stem,
            eval_set_sha256=eval_set_sha256,
            on_case=_print_scored,
        )
        path = write_report(report, out if out is not None else default_out_dir(settings.provider))
    except (EvalError, ProviderError, ProviderMismatchError, sqlite3.Error, OSError) as error:
        print(f"eval: {error}", file=sys.stderr)
        return 1
    overall = report["metrics"]["all"]
    print(
        f"eval: mode={mode} cases={report['counts']['all']} "
        f"retrieval_hit_rate={overall['retrieval_hit_rate']:.4f} "
        f"groundedness={overall['groundedness']:.4f} correctness={overall['correctness']:.4f} "
        f"p95_latency_ms={overall['p95_latency_ms']} report={path}"
    )
    return 0


def _series(
    mode: str,
    eval_set: Path,
    subset: str | None,
    limit: int | None,
    out: Path | None,
    *,
    name: str,
    runs: int,
    fresh: bool,
) -> int:
    settings = Settings()  # read now, not cached: the environment decides the provider and index
    out_dir = out / name if out is not None else series_dir(settings.provider, name)

    def print_run(number: int, path: Path, kept: bool) -> None:
        print(f"eval: run {number}/{runs} {'kept' if kept else 'wrote'} {path}")

    try:
        cases = select_cases(load_cases(eval_set), subset=subset, limit=limit)
        summary = run_series(
            cases,
            name=name,
            runs=runs,
            out_dir=out_dir,
            mode=mode,
            settings=settings,
            eval_set=eval_set.stem,
            eval_set_sha256=hashlib.sha256(eval_set.read_bytes()).hexdigest(),
            fresh=fresh,
            on_case=_print_scored,
            on_run=print_run,
        )
    except (
        EvalError,
        SeriesError,
        ProviderError,
        ProviderMismatchError,
        sqlite3.Error,
        OSError,
    ) as error:
        print(f"eval: {error}", file=sys.stderr)
        return 1
    correctness = summary["subsets"]["all"]["correctness"]
    print(
        f"eval: series={name} mode={mode} n_runs={summary['n_runs']} "
        f"cases={len(summary['case_ids'])} correctness_mean={correctness['mean']:.4f} "
        f"correctness_stdev={correctness['stdev']:.4f} summary={out_dir / 'series.json'}"
    )
    return 0


def _coverage(eval_set: Path, subset: str | None, limit: int | None) -> int:
    settings = Settings()  # read now, not cached: the environment decides the provider and index

    def print_case(case: EvalCase, covered: bool | None) -> None:
        value = "null" if covered is None else str(covered).lower()
        print(f"coverage: {case.id} {case.kind} {value}")

    try:
        cases = select_cases(load_cases(eval_set), subset=subset, limit=limit)
        results = run_coverage(cases, settings=settings, on_case=print_case)
    except (EvalError, ProviderError, ProviderMismatchError, sqlite3.Error, OSError) as error:
        print(f"eval: {error}", file=sys.stderr)
        return 1
    for row in coverage_by_subset(results):
        share = "n/a" if row.share is None else f"{row.share:.4f}"
        print(
            f"coverage: subset={row.subset} cases={row.cases} covered={row.covered} "
            f"full_source_coverage={share}"
        )
    return 0


def _domain_set_version(path: Path) -> str:
    """`domain-v1.jsonl` is set `v1`; any other file name is its own version."""
    return path.stem.removeprefix("domain-")


def _domain_check(domain_set: Path, out: Path | None) -> int:
    settings = Settings()  # read now, not cached: the environment decides the provider and index
    try:
        report = run_domain_check(
            load_domain_cases(domain_set),
            settings=settings,
            domain_set=_domain_set_version(domain_set),
        )
        path = write_domain_report(
            report, out if out is not None else default_out_dir(settings.provider)
        )
    except (EvalError, ProviderError, ProviderMismatchError, sqlite3.Error, OSError) as error:
        print(f"domain-check: {error}", file=sys.stderr)
        return 1
    for case in report["cases"]:
        print(
            f"domain-check: {case['id']} {case['label']} keyword={str(case['keyword']).lower()} "
            f"similarity={case['similarity']:.3f} outcome={case['outcome']}"
        )
    thresholds = report["thresholds"]
    for label in ("on_topic", "off_topic"):
        tally = report[label]
        print(
            f"domain-check: {label} refused={tally['refused']} idk={tally['idk']} "
            f"answered={tally['answered']}"
        )
    print(
        f"domain-check: domain_threshold={thresholds['domain']} "
        f"relevance_threshold={thresholds['relevance']} report={path}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

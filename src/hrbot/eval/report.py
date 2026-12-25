"""The eval report (data-model.md § EvalReport): JSON, a Markdown view and `latest-<mode>`.

The files of a series (spec 002) are written here too; a series writes no `latest-<mode>`.
"""

import json
import re
import shutil
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hrbot.eval.metrics import SUBSETS, CaseResult, summarize
from hrbot.eval.series import render_series_markdown

# The files a series owns in its folder: `run_stem(n)` and `series`, each as JSON and Markdown.
SERIES_FILE = re.compile(r"(?:run-(?P<number>\d{2}|[1-9]\d{2,})|series)\.(?P<ext>json|md)")


def make_run_id(mode: str, now: datetime) -> str:
    """`2026-11-20T10-00-00Z-rag`: the UTC time, then the mode."""
    return f"{now.astimezone(UTC):%Y-%m-%dT%H-%M-%SZ}-{mode}"


def build_report(
    *,
    run_id: str,
    mode: str,
    git_sha: str,
    models: Mapping[str, str],
    prompt_versions: Mapping[str, str | None],
    provider: str,
    corpus_hash: str,
    eval_set: str,
    temperature: float | str,
    results: Sequence[CaseResult],
    eval_set_sha256: str | None = None,
) -> dict[str, Any]:
    """The report as a JSON-serialisable dict. `cases` lists the `test` cases, in input order."""
    summary = summarize(results)
    return {
        "run_id": run_id,
        "mode": mode,
        "git_sha": git_sha,
        "models": dict(models),
        "prompt_versions": dict(prompt_versions),
        "provider": provider,
        "corpus_hash": corpus_hash,
        "eval_set": eval_set,
        "eval_set_sha256": eval_set_sha256,
        "params": {"temperature": temperature},
        "counts": summary.counts,
        "metrics": summary.metrics,
        "cases": [
            {
                "id": r.id,
                "kind": r.case_kind,
                "full_coverage": r.full_coverage,
                "retrieval_hit": r.retrieval_hit,
                "groundedness": r.groundedness,
                "correctness": r.correctness,
                "latency_ms": r.latency_ms,
                "refused": r.refused,
                "refusal_code": r.refusal_code,
            }
            for r in results
            if r.split != "dev"
        ],
    }


def default_out_dir(provider: str) -> Path:
    """Azure runs go to `eval/reports`, which holds the committed numbers; others to a subfolder."""
    return Path("eval/reports") if provider == "azure" else Path("eval/reports") / provider


def series_dir(provider: str, name: str) -> Path:
    """The folder of one series, below the report directory of the provider."""
    return default_out_dir(provider) / "series" / name


def run_stem(number: int) -> str:
    """`run-01` for the first run of a series."""
    return f"run-{number:02d}"


def _fmt(value: Any) -> str:
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


def render_markdown(report: Mapping[str, Any]) -> str:
    """A readable view of the report: header, one metrics row per subset, one line per case."""
    params = report["params"]
    lines = [
        f"# Eval run {report['run_id']}",
        "",
        f"- mode: {report['mode']}",
        f"- provider: {report['provider']}",
        f"- eval set: {report['eval_set']}",
        f"- git sha: {report['git_sha']}",
        f"- corpus hash: {report['corpus_hash']}",
        f"- temperature: {params['temperature']}",
        "- models: " + ", ".join(f"{k}={v}" for k, v in report["models"].items()),
        "- prompt versions: " + ", ".join(f"{k}={v}" for k, v in report["prompt_versions"].items()),
        "- latency_ms is measured in process, from the question to the final answer",
        "",
        "| subset | cases | retrieval hit rate | groundedness | correctness | p95 latency ms |",
        "|---|---|---|---|---|---|",
    ]
    for name in SUBSETS:
        if name not in report["counts"]:  # a subset without cases that is not always reported
            continue
        row = report["metrics"].get(name) or {}
        cells = [
            _fmt(row[key]) if key in row else "-"
            for key in ("retrieval_hit_rate", "groundedness", "correctness", "p95_latency_ms")
        ]
        lines.append(f"| {name} | {report['counts'][name]} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "| case | retrieval hit | groundedness | correctness | latency ms | refused |",
        "|---|---|---|---|---|---|",
    ]
    for case in report["cases"]:
        refused = case["refusal_code"] if case["refused"] else "no"
        lines.append(
            f"| {case['id']} | {_fmt(case['retrieval_hit'])} | {_fmt(case['groundedness'])} "
            f"| {_fmt(case['correctness'])} | {_fmt(case['latency_ms'])} | {refused} |"
        )
    return "\n".join(lines) + "\n"


def _write_pair(out_dir: Path, stem: str, data: Mapping[str, Any], markdown: str) -> Path:
    """Write `<stem>.md` and then `<stem>.json` into `out_dir` and return the JSON path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{stem}.md").write_text(markdown, encoding="utf-8")
    json_path = out_dir / f"{stem}.json"
    json_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return json_path


def write_report(report: dict[str, Any], out_dir: Path) -> Path:
    """Write `<run_id>.json` and `.md` into `out_dir` and copy both to `latest-<mode>`.

    Returns the path of `<run_id>.json`.
    """
    mode = str(report["mode"])
    json_path = _write_pair(out_dir, str(report["run_id"]), report, render_markdown(report))
    shutil.copyfile(json_path, out_dir / f"latest-{mode}.json")
    shutil.copyfile(json_path.with_suffix(".md"), out_dir / f"latest-{mode}.md")
    return json_path


def write_run(report: Mapping[str, Any], out_dir: Path, number: int) -> Path:
    """Write run `number` of a series into its folder and return the JSON path."""
    return _write_pair(out_dir, run_stem(number), report, render_markdown(report))


def write_series(summary: Mapping[str, Any], out_dir: Path) -> Path:
    """Write `series.json` and `series.md` into the series folder and return the JSON path."""
    return _write_pair(out_dir, "series", summary, render_series_markdown(summary))

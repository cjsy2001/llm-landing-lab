"""The eval report (data-model.md § EvalReport): JSON, a Markdown view and `latest-<mode>`."""

import json
import shutil
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hrbot.eval.metrics import SUBSETS, CaseResult, summarize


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


def write_report(report: dict[str, Any], out_dir: Path) -> Path:
    """Write `<run_id>.json` and `.md` into `out_dir` and copy both to `latest-<mode>`.

    Returns the path of `<run_id>.json`.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    run_id = str(report["run_id"])
    mode = str(report["mode"])
    json_path = out_dir / f"{run_id}.json"
    md_path = out_dir / f"{run_id}.md"
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")
    shutil.copyfile(json_path, out_dir / f"latest-{mode}.json")
    shutil.copyfile(md_path, out_dir / f"latest-{mode}.md")
    return json_path

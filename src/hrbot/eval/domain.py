"""The HR-domain check (plan.md § Guardrails "Check", D-020; data-model.md § DomainReport).

Runs the `test` half of `eval/sets/domain-v1.jsonl` through the guarded rag pipeline in process
and reports, per label, how many questions were refused, got the fixed "I don't know" answer or
were answered. The `dev` half only tunes `DOMAIN_THRESHOLD` and is never reported.
`scripts/check_eval.py --domain` applies the limits.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hrbot.config import Settings
from hrbot.eval.runner import EvalError, git_sha
from hrbot.guardrails.domain import KEYWORDS_VERSION
from hrbot.index.store import SqliteVectorStore
from hrbot.providers import get_provider
from hrbot.rag import pipeline
from hrbot.rag.answer import IDK_ANSWER

LABELS = ("on_topic", "off_topic")
SPLITS = ("dev", "test")
OUTCOMES = ("refused", "idk", "answered")
REPORT_NAME = "latest-domain.json"


@dataclass(frozen=True)
class DomainCase:
    """One line of a domain set (data-model.md § DomainCase)."""

    id: str
    question: str
    label: str
    split: str


def _parse(line: str, where: str) -> DomainCase:
    try:
        row = json.loads(line)
    except ValueError as error:
        raise EvalError(f"{where}: not valid JSON: {error}") from error
    if not isinstance(row, dict):
        raise EvalError(f"{where}: not a JSON object")
    for key in ("id", "question"):
        if not isinstance(row.get(key), str) or not row[key].strip():
            raise EvalError(f"{where}: {key!r} must be a non-empty string")
    if row.get("label") not in LABELS:
        raise EvalError(f"{where}: 'label' must be one of {', '.join(LABELS)}")
    if row.get("split") not in SPLITS:
        raise EvalError(f"{where}: 'split' must be one of {', '.join(SPLITS)}")
    return DomainCase(
        id=row["id"], question=row["question"], label=row["label"], split=row["split"]
    )


def load_domain_cases(path: Path) -> list[DomainCase]:
    """All cases of a domain set, in file order; blank lines are skipped."""
    try:
        text = path.read_text("utf-8")
    except OSError as error:
        raise EvalError(f"cannot read the domain set {path}: {error}") from error
    cases = [
        _parse(line, f"{path}:{number}")
        for number, line in enumerate(text.splitlines(), start=1)
        if line.strip()
    ]
    ids = [case.id for case in cases]
    if len(set(ids)) != len(ids):
        raise EvalError(f"{path}: case ids are not unique")
    return cases


def run_domain_check(
    cases: Sequence[DomainCase], *, settings: Settings, domain_set: str
) -> dict[str, Any]:
    """Run the `test` cases and return the DomainReport. Raises `EvalError` on bad input."""
    chosen = [case for case in cases if case.split == "test"]
    if not chosen:
        raise EvalError("no test cases to run")
    provider = get_provider(settings)  # a ProviderError surfaces to the caller
    if not settings.index_path.is_file():
        raise EvalError(
            f"no index at {settings.index_path}; "
            "run `make ingest` (or `hrbot ingest data/corpus`) first"
        )
    rows: list[dict[str, Any]] = []
    with SqliteVectorStore(
        settings.index_path,
        provider_id=provider.provider_id,
        model_id=provider.embedding_model,
        dimension=provider.dimension,
        read_only=True,
    ) as store:
        gate = pipeline.make_gate(store, settings)
        for case in chosen:
            result = pipeline.run(
                case.question, store=store, provider=provider, settings=settings, gate=gate
            )
            # A question refused before the gate (an injection rule) has no verdict yet.
            verdict = result.domain or gate.check(case.question, provider.embed([case.question])[0])
            if result.refused:
                outcome = "refused"
            elif result.text == IDK_ANSWER:
                outcome = "idk"
            else:
                outcome = "answered"
            rows.append(
                {
                    "id": case.id,
                    "label": case.label,
                    "keyword": verdict.keyword,
                    "similarity": verdict.similarity,
                    "outcome": outcome,
                }
            )

    def tally(label: str) -> dict[str, int]:
        return {
            outcome: sum(1 for row in rows if row["label"] == label and row["outcome"] == outcome)
            for outcome in OUTCOMES
        }

    return {
        "provider": provider.provider_id,
        "git_sha": git_sha(),
        "domain_set": domain_set,
        "keywords": KEYWORDS_VERSION,
        "thresholds": {
            "domain": settings.domain_threshold,
            "relevance": settings.relevance_threshold,
        },
        "counts": {label: sum(1 for row in rows if row["label"] == label) for label in LABELS},
        "on_topic": tally("on_topic"),
        "off_topic": tally("off_topic"),
        "cases": rows,
    }


def write_domain_report(report: dict[str, Any], out_dir: Path) -> Path:
    """Write `<out_dir>/latest-domain.json` and return its path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / REPORT_NAME
    path.write_text(json.dumps(report, indent=2) + "\n", "utf-8")
    return path

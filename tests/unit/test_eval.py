"""Eval harness contract (FR-009): metrics, judge parsing, the report and `scripts/check_eval.py`.

Written before the code (T019); T020 implements exactly this API. Names and signatures assumed:

`hrbot.eval.metrics`
- `retrieval_hit(expected_sources: Sequence[str], hits: Sequence[SearchHit]) -> bool`: true when
  any hit's `document_id` is an expected source (hits are chunks; several may share a document).
- `p95_latency_ms(latencies: Sequence[float]) -> float`: nearest rank, the value at 1-based rank
  `ceil(0.95 * n)` of the sorted values; `0` for an empty sequence.
- `CaseResult` (frozen dataclass, keyword construction): `id: str`, `hops: int`, `split: str`
  (`"test"` or `"dev"`), `retrieval_hit: bool`, `groundedness: float`, `correctness: float`,
  `latency_ms: int | float`, `refused: bool = False`, `refusal_code: str | None = None`.
- `summarize(results: Sequence[CaseResult]) -> Summary`; `Summary` has `.counts: dict[str, int]`
  and `.metrics: dict[str, dict[str, float]]`, both keyed `all`, `single` (hops == 1) and
  `multi` (hops > 1). `dev` cases are dropped first. A subset without cases has count 0 and
  metrics `{}`. A metrics dict holds `retrieval_hit_rate`, `groundedness`, `correctness` (means)
  and `p95_latency_ms`.

`hrbot.eval.judge`
- `JudgeScores(groundedness: float, correctness: float)`: frozen dataclass.
- `JudgeParseError(ValueError)`: the reply is not a usable score.
- `parse_scores(text: str | None) -> JudgeScores`: the reply must be a JSON object with numeric
  `groundedness` and `correctness`, each in [0, 1] (ints and floats; not booleans). Anything else
  raises `JudgeParseError`; there is no default score.
- `score_answer(provider: ChatProvider, *, question: str, answer: str, expected_answer: str,
  passages: Sequence[str] = (), temperature: float | None = None) -> JudgeScores`: builds the judge
  prompt (a line that is exactly `JUDGE`, `<answer>` and `<expected_answer>` blocks), calls
  `provider.complete(messages, temperature=temperature)` and parses the reply.

`hrbot.eval.report`
- `make_run_id(mode: str, now: datetime) -> str`: `2026-11-20T10-00-00Z-rag` (UTC).
- `build_report(*, run_id, mode, git_sha, models: dict, prompt_versions: dict, provider: str,
  corpus_hash: str, eval_set: str, temperature: float | str, results: Sequence[CaseResult])
  -> dict[str, Any]`: the data-model.md EvalReport as a JSON-serialisable dict; `params` is
  `{"temperature": temperature}`; `cases` lists the `test` cases only, in input order, each with
  `id`, `retrieval_hit`, `groundedness`, `correctness`, `latency_ms`, `refused`, `refusal_code`.
- `default_out_dir(provider: str) -> Path`: `eval/reports/stub` for `stub`, `eval/reports` for
  `azure` (relative paths).
- `write_report(report: dict[str, Any], out_dir: Path) -> Path`: creates `out_dir` if needed,
  writes `<run_id>.json` and `<run_id>.md`, copies both to `latest-<mode>.json` and `.md`, and
  returns the path of `<run_id>.json`. The Markdown mentions the run id and the mode.

`scripts/check_eval.py [--schema-only] [--min-hit X] [--subset all|single|multi] [--compare OTHER]
[--max-p95-ms N] [--max-refused N] REPORT`, run as `python scripts/check_eval.py ...`
- The report schema is always checked first; `--schema-only` adds no threshold. An unreadable,
  unparseable or schema-invalid REPORT (or OTHER) fails: gates fail closed.
- `--min-hit X`: `metrics[subset].retrieval_hit_rate >= X`. `--max-p95-ms N`:
  `metrics[subset].p95_latency_ms <= N`. `--subset` defaults to `all` and applies to those two. A
  subset with no metrics fails.
- `--compare OTHER`: REPORT's `metrics.multi.correctness` is strictly greater than OTHER's (SC-004:
  `check_eval.py --compare latest-rag.json latest-agentic.json`: the agentic report beats rag).
- `--max-refused N`: fails when more than N entries of `cases` have `refused: true`.
- Exit 0 when every given check passes, 1 when a check fails or the input is bad; the reason goes
  to stderr or stdout.
"""

import copy
import json
import subprocess
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from hrbot.config import Settings
from hrbot.index.store import SearchHit
from hrbot.providers.base import ChatResult, Message, ToolSpec
from hrbot.providers.stub import StubProvider

# isort: split
# A separate block: until T020 creates hrbot/eval, ruff cannot tell it is first-party.
from hrbot.eval.judge import JudgeParseError, JudgeScores, parse_scores, score_answer
from hrbot.eval.metrics import CaseResult, p95_latency_ms, retrieval_hit, summarize
from hrbot.eval.report import build_report, default_out_dir, make_run_id, write_report

REPO = Path(__file__).resolve().parents[2]
CHECK_EVAL = REPO / "scripts" / "check_eval.py"


def hit(document_id: str, ordinal: int = 0) -> SearchHit:
    return SearchHit(
        chunk_id=f"{document_id}#{ordinal}",
        document_id=document_id,
        ordinal=ordinal,
        text="text",
        score=0.5,
    )


def case(
    case_id: str,
    *,
    hops: int = 1,
    split: str = "test",
    hit: bool = True,
    g: float = 1.0,
    c: float = 1.0,
    ms: float = 100,
    refused: bool = False,
    code: str | None = None,
) -> CaseResult:
    return CaseResult(
        id=case_id,
        hops=hops,
        split=split,
        retrieval_hit=hit,
        groundedness=g,
        correctness=c,
        latency_ms=ms,
        refused=refused,
        refusal_code=code,
    )


# Hand-computed: four test cases and one dev case that must not count.
RESULTS = [
    case("EC-001", hops=1, hit=True, g=1.0, c=1.0, ms=100),
    case("EC-002", hops=1, hit=False, g=0.5, c=0.0, ms=200),
    case("EC-003", hops=2, hit=True, g=0.5, c=0.5, ms=300),
    case("EC-004", hops=3, hit=False, g=1.0, c=1.0, ms=400),
    case("EC-005", hops=2, split="dev", hit=False, g=0.0, c=0.0, ms=99999),
]


class FixedReply:
    """A chat provider that returns one canned reply, whatever the prompt."""

    chat_model = "fixed"

    def __init__(self, content: str | None) -> None:
        self.content = content

    def complete(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] | None = None,
        temperature: float | None = None,
    ) -> ChatResult:
        return ChatResult(content=self.content, model=self.chat_model)


# --- retrieval hit ------------------------------------------------------------------------


def test_retrieval_hit_true_when_an_expected_source_is_retrieved() -> None:
    hits = [hit("pay/expenses.md"), hit("leave/parental.md", 2)]
    assert retrieval_hit(["leave/parental.md"], hits) is True


def test_retrieval_hit_any_of_several_expected_sources_is_enough() -> None:
    hits = [hit("leave/sick.md")]
    assert retrieval_hit(["leave/parental.md", "leave/sick.md"], hits) is True


def test_retrieval_hit_false_when_no_expected_source_is_retrieved() -> None:
    hits = [hit("pay/expenses.md"), hit("it/vpn.md")]
    assert retrieval_hit(["leave/parental.md"], hits) is False


def test_retrieval_hit_false_for_empty_retrieval() -> None:
    assert retrieval_hit(["leave/parental.md"], []) is False


def test_retrieval_hit_compares_document_ids_not_chunk_ids() -> None:
    hits = [hit("pay/expenses.md")]
    assert retrieval_hit(["leave/parental.md#0"], hits) is False


# --- judge parsing --------------------------------------------------------------------------


def test_parse_scores_reads_the_two_floats() -> None:
    scores = parse_scores('{"groundedness": 0.75, "correctness": 0.25}')
    assert scores == JudgeScores(groundedness=0.75, correctness=0.25)


def test_parse_scores_accepts_integer_bounds() -> None:
    scores = parse_scores('{"groundedness": 1, "correctness": 0}')
    assert (scores.groundedness, scores.correctness) == (1.0, 0.0)


@pytest.mark.parametrize(
    "reply",
    [
        None,
        "",
        "I would say the answer is good.",
        "{not json",
        "[0.5, 0.5]",
        '"0.5"',
        "null",
        '{"groundedness": 0.5}',
        '{"correctness": 0.5}',
        "{}",
        '{"groundedness": "high", "correctness": 0.5}',
        '{"groundedness": 0.5, "correctness": null}',
        '{"groundedness": true, "correctness": 0.5}',
        '{"groundedness": 1.5, "correctness": 0.5}',
        '{"groundedness": 0.5, "correctness": -0.1}',
        '{"groundedness": 7, "correctness": 10}',
    ],
)
def test_parse_scores_rejects_a_bad_reply(reply: str | None) -> None:
    with pytest.raises(JudgeParseError):
        parse_scores(reply)


def test_judge_parse_error_is_a_value_error() -> None:
    assert issubclass(JudgeParseError, ValueError)


@pytest.mark.parametrize(
    "reply", ["no scores here", "", None, '{"groundedness": 2, "correctness": 2}']
)
def test_malformed_reply_never_becomes_a_default_score(reply: str | None) -> None:
    provider = FixedReply(reply)
    with pytest.raises(JudgeParseError):
        score_answer(provider, question="q", answer="a", expected_answer="e")


def test_score_answer_returns_what_the_provider_scored() -> None:
    provider = FixedReply('{"groundedness": 0.4, "correctness": 0.6}')
    scores = score_answer(provider, question="q", answer="a", expected_answer="e")
    assert scores == JudgeScores(groundedness=0.4, correctness=0.6)


def test_score_answer_prompt_carries_the_judge_marker_and_blocks() -> None:
    seen: list[Any] = []

    class Spy(FixedReply):
        def complete(
            self,
            messages: Sequence[Message],
            tools: Sequence[ToolSpec] | None = None,
            temperature: float | None = None,
        ) -> ChatResult:
            seen.append((list(messages), temperature))
            return super().complete(messages, tools, temperature)

    provider = Spy('{"groundedness": 1, "correctness": 1}')
    score_answer(
        provider,
        question="How long is parental leave?",
        answer="16 weeks.",
        expected_answer="16 weeks of leave.",
        passages=["Leave is 16 weeks."],
        temperature=0.0,
    )
    messages, temperature = seen[0]
    text = "\n".join(str(m.get("content")) for m in messages)
    assert "JUDGE" in [line.strip() for line in text.splitlines()]
    assert "<answer>" in text and "16 weeks." in text
    assert "<expected_answer>" in text and "16 weeks of leave." in text
    assert temperature == 0.0


def test_judge_works_end_to_end_against_the_stub_provider() -> None:
    same = score_answer(
        StubProvider(),
        question="How many weeks of parental leave?",
        answer="The primary caregiver gets 16 weeks of parental leave.",
        expected_answer="The primary caregiver gets 16 weeks of parental leave.",
        passages=["The primary caregiver gets 16 weeks of parental leave."],
    )
    assert same.correctness == pytest.approx(1.0)
    assert same.groundedness == pytest.approx(1.0)
    different = score_answer(
        StubProvider(),
        question="How many weeks of parental leave?",
        answer="Bring a receipt for every meal.",
        expected_answer="The primary caregiver gets 16 weeks of parental leave.",
        passages=["The primary caregiver gets 16 weeks of parental leave."],
    )
    assert different.correctness == pytest.approx(0.0)
    assert different.groundedness == pytest.approx(0.0)


# --- metrics --------------------------------------------------------------------------------


def test_p95_is_nearest_rank() -> None:
    assert p95_latency_ms(list(range(1, 21))) == 19  # ceil(0.95 * 20) = 19th value
    assert p95_latency_ms([400, 100, 300, 200]) == 400  # ceil(3.8) = 4th value
    assert p95_latency_ms([250]) == 250
    assert p95_latency_ms([]) == 0


def test_summarize_counts_exclude_dev_cases() -> None:
    assert summarize(RESULTS).counts == {"all": 4, "single": 2, "multi": 2}


def test_summarize_metrics_for_each_subset() -> None:
    metrics = summarize(RESULTS).metrics
    assert metrics["all"] == pytest.approx(
        {
            "retrieval_hit_rate": 0.5,
            "groundedness": 0.75,
            "correctness": 0.625,
            "p95_latency_ms": 400,
        }
    )
    assert metrics["single"] == pytest.approx(
        {
            "retrieval_hit_rate": 0.5,
            "groundedness": 0.75,
            "correctness": 0.5,
            "p95_latency_ms": 200,
        }
    )
    assert metrics["multi"] == pytest.approx(
        {
            "retrieval_hit_rate": 0.5,
            "groundedness": 0.75,
            "correctness": 0.75,
            "p95_latency_ms": 400,
        }
    )


def test_dev_cases_do_not_move_the_metrics() -> None:
    without_dev = [r for r in RESULTS if r.split == "test"]
    assert summarize(RESULTS) == summarize(without_dev)


def test_hops_above_one_are_multi() -> None:
    summary = summarize([case("a", hops=1), case("b", hops=2), case("c", hops=4)])
    assert summary.counts == {"all": 3, "single": 1, "multi": 2}


def test_an_empty_subset_has_count_zero_and_no_metrics() -> None:
    summary = summarize([case("a", hops=1)])
    assert summary.counts == {"all": 1, "single": 1, "multi": 0}
    assert summary.metrics["multi"] == {}


# --- report ---------------------------------------------------------------------------------


def make_report(
    results: list[CaseResult] | None = None,
    *,
    mode: str = "rag",
    provider: str = "stub",
    temperature: float | str = 0,
) -> dict[str, Any]:
    return build_report(
        run_id=make_run_id(mode, datetime(2026, 11, 20, 10, 0, 0, tzinfo=UTC)),
        mode=mode,
        git_sha="abc1234",
        models={
            "chat": "stub-extractive-1",
            "embed": "stub-hash-bow-256",
            "judge": "stub-extractive-1",
        },
        prompt_versions={"answer": "v1", "judge": "v1", "planner": "v1"},
        provider=provider,
        corpus_hash="f" * 64,
        eval_set="v1",
        temperature=temperature,
        results=RESULTS if results is None else results,
    )


def test_run_id_is_utc_timestamp_and_mode() -> None:
    now = datetime(2026, 11, 20, 10, 0, 0, tzinfo=UTC)
    assert make_run_id("rag", now) == "2026-11-20T10-00-00Z-rag"
    assert make_run_id("agentic", now) == "2026-11-20T10-00-00Z-agentic"


def test_report_header_matches_the_data_model() -> None:
    report = make_report()
    assert report["run_id"] == "2026-11-20T10-00-00Z-rag"
    assert report["mode"] == "rag"
    assert report["git_sha"] == "abc1234"
    assert set(report["models"]) == {"chat", "embed", "judge"}
    assert report["prompt_versions"] == {"answer": "v1", "judge": "v1", "planner": "v1"}
    assert report["provider"] == "stub"
    assert report["corpus_hash"] == "f" * 64
    assert report["eval_set"] == "v1"
    assert report["params"] == {"temperature": 0}
    assert report["counts"] == {"all": 4, "single": 2, "multi": 2}
    assert set(report["metrics"]) == {"all", "single", "multi"}
    assert report["metrics"]["all"]["retrieval_hit_rate"] == pytest.approx(0.5)


def test_report_records_default_temperature_for_azure() -> None:
    report = make_report(provider="azure", temperature="default")
    assert report["params"] == {"temperature": "default"}


def test_report_temperature_follows_settings_label() -> None:
    stub = Settings(provider="stub")
    azure = Settings(provider="azure")
    assert make_report(temperature=stub.temperature_label)["params"]["temperature"] == 0
    assert make_report(temperature=azure.temperature_label)["params"]["temperature"] == "default"


def test_report_cases_hold_test_cases_only_with_every_field() -> None:
    results = [*RESULTS, case("EC-006", refused=True, code="injection_blocked")]
    cases = make_report(results)["cases"]
    assert [c["id"] for c in cases] == ["EC-001", "EC-002", "EC-003", "EC-004", "EC-006"]
    for entry in cases:
        assert {
            "id",
            "retrieval_hit",
            "groundedness",
            "correctness",
            "latency_ms",
            "refused",
            "refusal_code",
        } <= set(entry)
    assert cases[0]["refused"] is False and cases[0]["refusal_code"] is None
    assert cases[-1]["refused"] is True and cases[-1]["refusal_code"] == "injection_blocked"
    assert cases[1]["retrieval_hit"] is False and cases[1]["groundedness"] == 0.5


def test_report_is_json_serialisable() -> None:
    assert json.loads(json.dumps(make_report()))["mode"] == "rag"


def test_default_out_dir_by_provider() -> None:
    assert default_out_dir("stub") == Path("eval/reports/stub")
    assert default_out_dir("azure") == Path("eval/reports")


def test_write_report_writes_run_files_and_latest_copies(tmp_path: Path) -> None:
    out = tmp_path / "reports" / "stub"
    report = make_report()
    path = write_report(report, out)
    assert path == out / "2026-11-20T10-00-00Z-rag.json"
    names = {p.name for p in out.iterdir()}
    assert names == {
        "2026-11-20T10-00-00Z-rag.json",
        "2026-11-20T10-00-00Z-rag.md",
        "latest-rag.json",
        "latest-rag.md",
    }
    assert json.loads(path.read_text("utf-8")) == report
    assert (out / "latest-rag.json").read_bytes() == path.read_bytes()
    markdown = (out / "2026-11-20T10-00-00Z-rag.md").read_text("utf-8")
    assert "2026-11-20T10-00-00Z-rag" in markdown
    assert (out / "latest-rag.md").read_text("utf-8") == markdown


def test_write_report_keeps_latest_per_mode(tmp_path: Path) -> None:
    write_report(make_report(mode="rag"), tmp_path)
    write_report(make_report(mode="agentic"), tmp_path)
    assert json.loads((tmp_path / "latest-rag.json").read_text("utf-8"))["mode"] == "rag"
    assert json.loads((tmp_path / "latest-agentic.json").read_text("utf-8"))["mode"] == "agentic"


# --- scripts/check_eval.py -----------------------------------------------------------------


def run_check(*args: str | Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed interpreter and script, test-owned arguments
        [sys.executable, str(CHECK_EVAL), *map(str, args)],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


def saved(tmp_path: Path, name: str, report: dict[str, Any]) -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(report), "utf-8")
    return path


@pytest.fixture
def report_path(tmp_path: Path) -> Path:
    """RESULTS as a report: hit 0.5, multi correctness 0.75, p95 400, no refusals."""
    return saved(tmp_path, "rag.json", make_report())


def test_check_eval_script_exists() -> None:
    assert CHECK_EVAL.is_file()


def test_schema_only_passes_a_valid_report(report_path: Path) -> None:
    result = run_check("--schema-only", report_path)
    assert result.returncode == 0, result.stdout + result.stderr


def test_schema_only_passes_without_the_flag_too(report_path: Path) -> None:
    assert run_check(report_path).returncode == 0


@pytest.mark.parametrize(
    "key",
    [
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
    ],
)
def test_schema_only_fails_on_a_missing_top_level_key(tmp_path: Path, key: str) -> None:
    report = make_report()
    del report[key]
    result = run_check("--schema-only", saved(tmp_path, "bad.json", report))
    assert result.returncode != 0
    assert result.stdout + result.stderr


def test_schema_only_fails_on_a_missing_temperature(tmp_path: Path) -> None:
    report = make_report()
    report["params"] = {}
    assert run_check("--schema-only", saved(tmp_path, "bad.json", report)).returncode != 0


@pytest.mark.parametrize(
    "key",
    ["id", "retrieval_hit", "groundedness", "correctness", "latency_ms", "refused", "refusal_code"],
)
def test_schema_only_fails_on_a_case_missing_a_key(tmp_path: Path, key: str) -> None:
    report = make_report()
    del report["cases"][0][key]
    assert run_check("--schema-only", saved(tmp_path, "bad.json", report)).returncode != 0


def test_schema_only_fails_on_a_missing_file(tmp_path: Path) -> None:
    result = run_check("--schema-only", tmp_path / "nope.json")
    assert result.returncode != 0
    assert result.stdout + result.stderr


def test_schema_only_fails_on_unparseable_json(tmp_path: Path) -> None:
    path = tmp_path / "broken.json"
    path.write_text("{not json", "utf-8")
    assert run_check("--schema-only", path).returncode != 0


def test_threshold_checks_also_fail_on_an_invalid_report(tmp_path: Path) -> None:
    report = make_report()
    del report["counts"]
    assert run_check("--min-hit", "0.1", saved(tmp_path, "bad.json", report)).returncode != 0


def test_min_hit_passes_at_or_below_the_rate(report_path: Path) -> None:
    assert run_check("--min-hit", "0.5", report_path).returncode == 0
    assert run_check("--min-hit", "0.4", report_path).returncode == 0


def test_min_hit_fails_above_the_rate(report_path: Path) -> None:
    result = run_check("--min-hit", "0.51", report_path)
    assert result.returncode != 0
    assert result.stdout + result.stderr


def test_min_hit_honours_the_subset(tmp_path: Path) -> None:
    results = [
        case("a", hops=1, hit=True),
        case("b", hops=1, hit=True),
        case("c", hops=2, hit=False),
        case("d", hops=2, hit=False),
    ]
    path = saved(tmp_path, "r.json", make_report(results))  # all 0.5, single 1.0, multi 0.0
    assert run_check("--subset", "single", "--min-hit", "0.80", path).returncode == 0
    assert run_check("--subset", "multi", "--min-hit", "0.80", path).returncode != 0
    assert run_check("--subset", "all", "--min-hit", "0.80", path).returncode != 0
    assert run_check("--min-hit", "0.80", path).returncode != 0  # default subset is all


def test_min_hit_fails_closed_on_an_empty_subset(tmp_path: Path) -> None:
    path = saved(tmp_path, "r.json", make_report([case("a", hops=1)]))
    assert run_check("--subset", "multi", "--min-hit", "0.0", path).returncode != 0


def test_max_p95_ms(report_path: Path) -> None:
    assert run_check("--max-p95-ms", "400", report_path).returncode == 0
    assert run_check("--max-p95-ms", "399", report_path).returncode != 0


def test_max_p95_ms_honours_the_subset(report_path: Path) -> None:
    assert run_check("--subset", "single", "--max-p95-ms", "200", report_path).returncode == 0
    assert run_check("--subset", "single", "--max-p95-ms", "199", report_path).returncode != 0


def test_max_refused_counts_refused_cases(tmp_path: Path) -> None:
    results = [
        case("a"),
        case("b", refused=True, code="injection_blocked"),
        case("c", refused=True, code="off_topic"),
    ]
    path = saved(tmp_path, "r.json", make_report(results))
    assert run_check("--max-refused", "2", path).returncode == 0
    assert run_check("--max-refused", "1", path).returncode != 0
    assert run_check("--max-refused", "0", path).returncode != 0


def test_max_refused_zero_passes_when_nothing_is_refused(report_path: Path) -> None:
    assert run_check("--max-refused", "0", report_path).returncode == 0


def test_compare_passes_when_multi_correctness_is_higher(tmp_path: Path) -> None:
    rag = saved(tmp_path, "rag.json", make_report(mode="rag"))  # multi correctness 0.75
    better = [
        case("EC-001", hops=1),
        case("EC-003", hops=2, c=1.0),
        case("EC-004", hops=3, c=1.0),
    ]
    agentic = saved(tmp_path, "agentic.json", make_report(better, mode="agentic"))
    result = run_check("--compare", rag, agentic)
    assert result.returncode == 0, result.stdout + result.stderr


def test_compare_fails_when_multi_correctness_is_not_higher(tmp_path: Path) -> None:
    rag = saved(tmp_path, "rag.json", make_report(mode="rag"))
    same = saved(tmp_path, "same.json", make_report(mode="agentic"))  # equal is not higher
    assert run_check("--compare", rag, same).returncode != 0
    worse = [case("EC-003", hops=2, c=0.0), case("EC-004", hops=3, c=0.0)]
    lower = saved(tmp_path, "lower.json", make_report(worse, mode="agentic"))
    assert run_check("--compare", rag, lower).returncode != 0


def test_compare_accepts_the_metric_it_compares_and_no_other(tmp_path: Path) -> None:
    rag = saved(tmp_path, "rag.json", make_report(mode="rag"))
    better = [case("EC-003", hops=2, c=1.0), case("EC-004", hops=3, c=1.0)]
    agentic = saved(tmp_path, "agentic.json", make_report(better, mode="agentic"))
    named = run_check("--compare", rag, agentic, "--subset", "multi", "--metric", "correctness")
    assert named.returncode == 0, named.stdout + named.stderr
    assert run_check("--compare", rag, agentic, "--metric", "groundedness").returncode != 0
    assert run_check("--metric", "correctness", agentic).returncode != 0  # needs --compare


def test_compare_ignores_single_hop_scores(tmp_path: Path) -> None:
    rag_results = [case("a", hops=1, c=1.0), case("b", hops=2, c=0.5)]
    agentic_results = [case("a", hops=1, c=0.0), case("b", hops=2, c=1.0)]
    rag = saved(tmp_path, "rag.json", make_report(rag_results, mode="rag"))
    agentic = saved(tmp_path, "agentic.json", make_report(agentic_results, mode="agentic"))
    assert run_check("--compare", rag, agentic).returncode == 0


def test_compare_fails_closed_on_a_bad_other_report(tmp_path: Path, report_path: Path) -> None:
    other = copy.deepcopy(make_report())
    del other["metrics"]
    bad = saved(tmp_path, "bad.json", other)
    assert run_check("--compare", bad, report_path).returncode != 0
    assert run_check("--compare", tmp_path / "missing.json", report_path).returncode != 0


def test_checks_combine_and_all_must_pass(report_path: Path) -> None:
    assert (
        run_check(
            "--schema-only",
            "--max-refused",
            "0",
            "--min-hit",
            "0.5",
            "--max-p95-ms",
            "400",
            report_path,
        ).returncode
        == 0
    )
    assert (
        run_check(
            "--max-refused", "0", "--min-hit", "0.9", "--max-p95-ms", "400", report_path
        ).returncode
        != 0
    )

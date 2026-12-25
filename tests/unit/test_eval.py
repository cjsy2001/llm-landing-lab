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
from hrbot.providers.errors import GuardrailRefusal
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


# --- spec 002: case kinds, hard subsets, full-source coverage (plan.md § Subsets and kinds) ---
#
# Names assumed on top of the API above (T003 implements them):
#
# - `runner.EvalCase.kind: str`, from the line's `kind` key, else `single` (hops 1) or `multi`.
# - `metrics.full_coverage(expected_sources, hits) -> bool`.
# - `CaseResult.kind: str | None = None` (None: derived from `hops`) and
#   `CaseResult.full_coverage: bool | None = None` (None: not measured).
# - `summarize`: `all`, `single` and `multi` are always there; `chained`, `wide`, `personal` and
#   `headline` only when they have a case. A subset's metrics hold `full_source_coverage` only
#   when its cases have a `full_coverage` value. So a v1-shaped input gives the v1 output.
# - `build_report(..., eval_set_sha256: str | None = None)`; case entries gain `kind` and
#   `full_coverage`.
# - `check_eval.py --max-full-coverage X`, on the subset of `--subset`.

NEW_SUBSETS = ("chained", "wide", "personal", "headline")


def eval_line(case_id: str, *, hops: int = 1, split: str = "test", **extra: Any) -> str:
    sources = [f"doc/{n}.md" for n in range(hops)]
    row = {
        "id": case_id,
        "question": f"question {case_id}?",
        "expected_answer": "answer",
        "expected_sources": sources,
        "hops": hops,
        "split": split,
    }
    return json.dumps(row | extra)


def kind_set(tmp_path: Path) -> Path:
    """One case of each kind, a `personal` case with one hop, and two cases without `kind`."""
    lines = [
        eval_line("EC-001"),
        eval_line("EC-002", hops=2),
        eval_line("HC-001", hops=2, kind="chained"),
        eval_line("HC-002", hops=3, kind="wide"),
        eval_line("HC-003", hops=1, kind="personal"),
        eval_line("HC-004", hops=2, kind="personal"),
        eval_line("HC-005", hops=2, kind="multi"),
        eval_line("HC-006", kind="single"),
        eval_line("HC-007", hops=2, kind="chained", split="dev"),
    ]
    path = tmp_path / "v2.jsonl"
    path.write_text("\n".join(lines) + "\n", "utf-8")
    return path


def test_case_kind_is_read_from_the_line_or_derived_from_hops(tmp_path: Path) -> None:
    from hrbot.eval.runner import load_cases

    kinds = {c.id: c.kind for c in load_cases(kind_set(tmp_path))}
    assert kinds == {
        "EC-001": "single",
        "EC-002": "multi",
        "HC-001": "chained",
        "HC-002": "wide",
        "HC-003": "personal",
        "HC-004": "personal",
        "HC-005": "multi",
        "HC-006": "single",
        "HC-007": "chained",
    }


@pytest.mark.parametrize("kind", ["bogus", "headline", "all", "", 3])
def test_an_unknown_case_kind_is_an_error(kind: object) -> None:
    from hrbot.eval.runner import EvalError, parse_case

    with pytest.raises(EvalError, match="kind"):
        parse_case(eval_line("HC-001", kind=kind), "set:1")


@pytest.mark.parametrize(
    ("subset", "ids"),
    [
        ("single", ["EC-001", "HC-006"]),
        ("multi", ["EC-002", "HC-005"]),
        ("chained", ["HC-001"]),
        ("wide", ["HC-002"]),
        ("personal", ["HC-003", "HC-004"]),
        ("headline", ["HC-001", "HC-002"]),
    ],
)
def test_select_cases_filters_by_kind(tmp_path: Path, subset: str, ids: list[str]) -> None:
    from hrbot.eval.runner import SUBSETS, load_cases, select_cases

    assert subset in SUBSETS  # the `--subset` choices of the CLI
    chosen = select_cases(load_cases(kind_set(tmp_path)), subset=subset)
    assert [c.id for c in chosen] == ids


def test_full_coverage_needs_every_expected_source() -> None:
    from hrbot.eval.metrics import full_coverage

    hits = [hit("leave/parental.md"), hit("leave/parental.md", 1), hit("leave/sick.md")]
    assert full_coverage(["leave/parental.md", "leave/sick.md"], hits) is True
    assert full_coverage(["leave/parental.md"], hits) is True
    assert full_coverage(["leave/parental.md", "pay/expenses.md"], hits) is False
    assert full_coverage(["pay/expenses.md"], hits) is False
    assert full_coverage(["pay/expenses.md"], []) is False


def kind_results() -> list[CaseResult]:
    """One scored case per kind (two `personal`, one with one hop) and a `dev` case."""

    def scored(
        case_id: str, kind: str, hops: int, covered: bool, c: float, split: str = "test"
    ) -> CaseResult:
        return CaseResult(
            id=case_id,
            hops=hops,
            split=split,
            kind=kind,
            full_coverage=covered,
            retrieval_hit=True,
            groundedness=1.0,
            correctness=c,
            latency_ms=100,
        )

    return [
        scored("EC-001", "single", 1, True, 1.0),
        scored("EC-002", "multi", 2, True, 1.0),
        scored("HC-001", "chained", 2, False, 0.5),
        scored("HC-002", "chained", 2, True, 1.0),
        scored("HC-003", "wide", 3, False, 0.0),
        scored("HC-004", "personal", 1, True, 0.0),
        scored("HC-005", "personal", 2, False, 0.0),
        scored("HC-006", "chained", 2, False, 0.0, split="dev"),
    ]


def test_summarize_counts_each_kind_and_headline() -> None:
    summary = summarize(kind_results())
    assert summary.counts == {
        "all": 7,
        "single": 1,  # not the `personal` case with one hop
        "multi": 1,  # kind `multi` only, not every case with hops above 1
        "chained": 2,
        "wide": 1,
        "personal": 2,
        "headline": 3,  # chained and wide, never personal
    }
    assert set(summary.metrics) == set(summary.counts)


def test_summarize_metrics_of_the_new_subsets() -> None:
    metrics = summarize(kind_results()).metrics
    coverage = {name: row["full_source_coverage"] for name, row in metrics.items()}
    assert coverage == pytest.approx(
        {
            "all": 4 / 7,
            "single": 1.0,
            "multi": 1.0,
            "chained": 0.5,
            "wide": 0.0,
            "personal": 0.5,
            "headline": 1 / 3,
        }
    )
    assert metrics["headline"]["correctness"] == pytest.approx(0.5)
    assert metrics["personal"]["correctness"] == pytest.approx(0.0)
    assert metrics["single"]["correctness"] == pytest.approx(1.0)


def test_report_carries_kind_coverage_and_the_new_subsets(tmp_path: Path) -> None:
    report = make_report(kind_results())
    cases = {c["id"]: c for c in report["cases"]}
    assert (cases["HC-001"]["kind"], cases["HC-001"]["full_coverage"]) == ("chained", False)
    assert (cases["HC-004"]["kind"], cases["HC-004"]["full_coverage"]) == ("personal", True)
    assert report["counts"]["headline"] == 3
    assert report["metrics"]["chained"]["full_source_coverage"] == pytest.approx(0.5)
    write_report(report, tmp_path)
    markdown = (tmp_path / "latest-rag.md").read_text("utf-8")
    for name in NEW_SUBSETS:
        assert f"| {name} |" in markdown


def test_report_derives_the_kind_of_a_result_without_one() -> None:
    cases = make_report()["cases"]
    assert [c["kind"] for c in cases] == ["single", "single", "multi", "multi"]


@pytest.mark.parametrize("mode", ["rag", "agentic"])
def test_run_eval_measures_full_coverage_of_the_first_retrieval(
    corpus_index: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    """What the mode passed to the model must not change `full_coverage` (research.md R-02)."""
    from dataclasses import replace

    from hrbot.eval import runner

    # Whatever the mode returns, it ends up with one passage from a document that does not exist.
    module = runner.agent_loop if mode == "agentic" else runner.pipeline
    real_run = module.run

    def run_with_other_passages(*args: Any, **kwargs: Any) -> Any:
        return replace(real_run(*args, **kwargs), hits=[hit("only/later.md")])

    monkeypatch.setattr(module, "run", run_with_other_passages)
    question = "How many weeks of parental leave do I get?"
    sources = {
        "HC-901": ["leave/parental.md"],
        "HC-902": ["leave/parental.md", "only/later.md"],
    }
    cases = [
        runner.parse_case(
            eval_line(case_id, kind="chained", question=question, expected_sources=expected),
            "set",
        )
        for case_id, expected in sources.items()
    ]
    settings = Settings(provider="stub", index_path=corpus_index)
    report = runner.run_eval(cases, mode=mode, settings=settings, eval_set="adhoc")
    by_id = {c["id"]: c for c in report["cases"]}
    assert by_id["HC-901"]["kind"] == "chained"
    assert by_id["HC-901"]["full_coverage"] is True
    assert by_id["HC-902"]["full_coverage"] is False
    assert by_id["HC-902"]["retrieval_hit"] is True  # still scored on the mode's passages
    assert report["metrics"]["chained"]["full_source_coverage"] == pytest.approx(0.5)


def test_eval_command_records_the_sha256_of_the_eval_set(
    corpus_index: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from hashlib import sha256

    from hrbot.cli import main

    monkeypatch.setenv("PROVIDER", "stub")
    monkeypatch.setenv("INDEX_PATH", str(corpus_index))
    eval_set = tmp_path / "v2.jsonl"
    line = eval_line(
        "HC-001",
        kind="chained",
        question="How many weeks of parental leave do I get?",
        expected_sources=["leave/parental.md"],
    )
    eval_set.write_bytes(line.encode("utf-8") + b"\r\n\n")  # the bytes, not the parsed lines
    out = tmp_path / "out"
    argv = ["eval", "--mode", "rag", "--set", str(eval_set), "--subset", "headline"]
    assert main([*argv, "--out", str(out)]) == 0
    report = json.loads((out / "latest-rag.json").read_text("utf-8"))
    assert report["eval_set_sha256"] == sha256(eval_set.read_bytes()).hexdigest()


def test_check_eval_still_reads_a_v1_report_and_fails_closed_on_its_coverage() -> None:
    v1 = REPO / "eval" / "reports" / "latest-rag.json"
    schema = run_check("--schema-only", v1)
    assert schema.returncode == 0, schema.stdout + schema.stderr
    # no `full_source_coverage` in the report, and no such subset
    assert run_check("--max-full-coverage", "1.0", v1).returncode == 1
    assert run_check("--subset", "chained", "--max-full-coverage", "1.0", v1).returncode == 1


def test_check_eval_passes_a_report_with_the_new_keys(tmp_path: Path) -> None:
    report = make_report(kind_results()) | {"eval_set_sha256": "a" * 64}
    result = run_check("--schema-only", saved(tmp_path, "v2.json", report))
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("subset", "limit", "code"),
    [
        ("chained", "0.50", 0),  # equal to the limit passes
        ("chained", "0.60", 0),
        ("chained", "0.49", 1),
        ("wide", "0.0", 0),
        ("headline", "0.34", 0),
        ("headline", "0.33", 1),
        ("personal", "0.50", 0),
        ("all", "0.50", 1),
    ],
)
def test_max_full_coverage(tmp_path: Path, subset: str, limit: str, code: int) -> None:
    path = saved(tmp_path, "r.json", make_report(kind_results()))
    result = run_check("--subset", subset, "--max-full-coverage", limit, path)
    assert result.returncode == code, result.stdout + result.stderr


def test_max_full_coverage_fails_closed_without_the_subset_or_the_metric(tmp_path: Path) -> None:
    report = make_report(kind_results())
    path = saved(tmp_path, "r.json", report)
    assert run_check("--subset", "wide", "--max-full-coverage", "1.0", path).returncode == 0

    without_subset = copy.deepcopy(report)
    del without_subset["counts"]["wide"], without_subset["metrics"]["wide"]
    path = saved(tmp_path, "no-subset.json", without_subset)
    assert run_check("--subset", "wide", "--max-full-coverage", "1.0", path).returncode == 1

    without_metric = copy.deepcopy(report)
    del without_metric["metrics"]["wide"]["full_source_coverage"]
    path = saved(tmp_path, "no-metric.json", without_metric)
    assert run_check("--subset", "wide", "--max-full-coverage", "1.0", path).returncode == 1


# --- spec 002: `eval --coverage-only` (research.md R-02, R-03) ------------------------------
#
# Names assumed: `runner.measure_coverage(case, *, store, provider, settings) -> bool | None`, the
# one coverage retrieval of both `run_eval` and `runner.run_coverage`.

COVERED_QUESTION = "How many weeks of parental leave do I get?"
REFUSED_QUESTION = "A question the content filter refuses to embed"


def coverage_set(tmp_path: Path) -> Path:
    """Mixed kinds: a covered case has one real source, an uncovered one also a missing source."""
    covered = ["leave/parental.md"]
    uncovered = ["leave/parental.md", "only/later.md"]
    rows: list[tuple[str, str, list[str]]] = [
        ("EC-001", "single", covered),
        ("EC-002", "multi", covered),
        ("EC-003", "multi", uncovered),
        ("HC-001", "chained", uncovered),
        ("HC-002", "wide", covered),
    ]
    lines = [
        eval_line(case_id, kind=kind, question=COVERED_QUESTION, expected_sources=sources)
        for case_id, kind, sources in rows
    ]
    lines.append(eval_line("HC-009", kind="personal", split="dev", question=COVERED_QUESTION))
    path = tmp_path / "coverage.jsonl"
    path.write_text("\n".join(lines) + "\n", "utf-8")
    return path


@pytest.fixture
def coverage_env(corpus_index: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The stub index, an empty working directory, and every chat or judge call made to fail."""
    from hrbot.eval import runner

    def forbidden(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("a coverage-only run made a chat or judge call")

    monkeypatch.setattr(StubProvider, "complete", forbidden)
    monkeypatch.setattr(runner.pipeline, "run", forbidden)
    monkeypatch.setattr(runner.agent_loop, "run", forbidden)
    monkeypatch.setattr(runner, "score_answer", forbidden)
    monkeypatch.setenv("PROVIDER", "stub")
    monkeypatch.setenv("INDEX_PATH", str(corpus_index))
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)  # the default report directory is relative
    return work


def run_coverage_cli(eval_set: Path, *extra: str) -> int:
    from hrbot.cli import main

    return main(["eval", "--coverage-only", "--mode", "rag", "--set", str(eval_set), *extra])


def test_coverage_only_prints_each_case_and_each_subset(
    coverage_env: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_coverage_cli(coverage_set(tmp_path)) == 0
    assert capsys.readouterr().out.splitlines() == [
        "coverage: EC-001 single true",
        "coverage: EC-002 multi true",
        "coverage: EC-003 multi false",
        "coverage: HC-001 chained false",
        "coverage: HC-002 wide true",
        "coverage: subset=all cases=5 covered=3 full_source_coverage=0.6000",
        "coverage: subset=single cases=1 covered=1 full_source_coverage=1.0000",
        "coverage: subset=multi cases=2 covered=1 full_source_coverage=0.5000",
        "coverage: subset=chained cases=1 covered=0 full_source_coverage=0.0000",
        "coverage: subset=wide cases=1 covered=1 full_source_coverage=1.0000",
        "coverage: subset=headline cases=2 covered=1 full_source_coverage=0.5000",
    ]
    assert list(coverage_env.iterdir()) == []  # no report, no eval/reports


def test_coverage_only_writes_no_file_into_a_given_report_directory(
    coverage_env: Path, tmp_path: Path
) -> None:
    out = tmp_path / "out"
    assert run_coverage_cli(coverage_set(tmp_path), "--out", str(out)) == 0
    assert not out.exists()


def test_coverage_only_honours_subset_and_limit(
    coverage_env: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    eval_set = coverage_set(tmp_path)
    assert run_coverage_cli(eval_set, "--subset", "multi", "--limit", "1") == 0
    assert capsys.readouterr().out.splitlines() == [
        "coverage: EC-002 multi true",
        "coverage: subset=all cases=1 covered=1 full_source_coverage=1.0000",
        "coverage: subset=multi cases=1 covered=1 full_source_coverage=1.0000",
    ]


def test_coverage_only_reports_a_refused_embedding_as_unmeasured(
    coverage_env: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    real_embed = StubProvider.embed

    def embed(self: StubProvider, texts: Sequence[str]) -> Any:
        if REFUSED_QUESTION in texts:
            raise GuardrailRefusal("content_filtered")
        return real_embed(self, texts)

    monkeypatch.setattr(StubProvider, "embed", embed)
    eval_set = coverage_set(tmp_path)
    refused = eval_line("HC-003", kind="chained", question=REFUSED_QUESTION)
    eval_set.write_text(eval_set.read_text("utf-8") + refused + "\n", "utf-8")
    assert run_coverage_cli(eval_set, "--subset", "headline") == 0
    assert capsys.readouterr().out.splitlines() == [
        "coverage: HC-001 chained false",
        "coverage: HC-002 wide true",
        "coverage: HC-003 chained null",
        "coverage: subset=all cases=3 covered=1 full_source_coverage=n/a",
        "coverage: subset=chained cases=2 covered=0 full_source_coverage=n/a",
        "coverage: subset=wide cases=1 covered=1 full_source_coverage=1.0000",
        "coverage: subset=headline cases=3 covered=1 full_source_coverage=n/a",
    ]


@pytest.mark.parametrize("content", [None, "{not json\n", ""])
def test_coverage_only_exits_1_on_an_unusable_set(
    coverage_env: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    content: str | None,
) -> None:
    path = tmp_path / "bad.jsonl"
    if content is not None:
        path.write_text(content, "utf-8")
    assert run_coverage_cli(path) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("eval: ")
    assert captured.out == ""


def test_run_eval_and_coverage_only_share_the_coverage_retrieval(
    corpus_index: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from hrbot.eval import runner

    seen: list[str] = []

    def measure(case: Any, **kwargs: Any) -> bool:
        seen.append(case.id)
        return False

    monkeypatch.setattr(runner, "measure_coverage", measure)
    cases = [runner.parse_case(eval_line("HC-001", question=COVERED_QUESTION), "set")]
    settings = Settings(provider="stub", index_path=corpus_index)
    report = runner.run_eval(cases, mode="rag", settings=settings, eval_set="adhoc")
    assert report["cases"][0]["full_coverage"] is False
    assert runner.run_coverage(cases, settings=settings) == [(cases[0], False)]
    assert seen == ["HC-001", "HC-001"]

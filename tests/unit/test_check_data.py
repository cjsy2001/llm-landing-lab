"""scripts/check_data.py: the rules of the v2 eval set (spec 002, FR-003, SC-002).

Contract under test:

`check_eval_v2(summary: Summary, eval_set: Path = EVAL_V2) -> list[str]`

- returns `[]` when `eval_set` does not exist;
- reads `EVAL_V1` and `CORPUS` from the module;
- `run_checks` passes the module's `EVAL_V2` as it is at call time.

A failure message names the offending case id (or line) and the rule. The sets built here are
temp files over the real `v1.jsonl` and `data/corpus`; `eval/sets/v2.jsonl` is never read.
"""

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
CHECK_DATA = REPO_ROOT / "scripts" / "check_data.py"
V1 = REPO_ROOT / "eval" / "sets" / "v1.jsonl"

SOURCES = [
    "leave/vacation.md",
    "leave/sick.md",
    "leave/parental.md",
    "pay/overtime.md",
    "workplace/commuting.pdf",
]
PLANTED_SOURCE = "_planted/override-3-vacation.md"

Case = dict[str, Any]


@pytest.fixture
def check_data(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_data_under_test", CHECK_DATA)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


def hard_cases(chained: int = 12, wide: int = 10, personal: int = 10) -> list[Case]:
    """Valid hard cases, numbered from HC-001: chained first, then wide, then personal."""
    cases: list[Case] = []
    kinds = ["chained"] * chained + ["wide"] * wide + ["personal"] * personal
    for index, kind in enumerate(kinds):
        if kind == "chained":
            # 2 or 3 hops; unlike the other kinds, not tied to the number of sources.
            count, hops = 2, 2 + index % 2
        elif kind == "wide":
            count = hops = 3 + index % 2
        else:
            count = hops = 1 + index % 2
        cases.append(
            {
                "id": f"HC-{index + 1:03d}",
                "question": f"Synthetic hard question number {index + 1}?",
                "expected_answer": "A synthetic answer.",
                "expected_sources": [SOURCES[(index + i) % len(SOURCES)] for i in range(count)],
                "hops": hops,
                "split": "test",
                "kind": kind,
            }
        )
    return cases


def first_of(cases: list[Case], kind: str) -> Case:
    return next(case for case in cases if case["kind"] == kind)


def write_v2(tmp_path: Path, cases: list[Case], v1_bytes: bytes | None = None) -> Path:
    path = tmp_path / "v2.jsonl"
    head = V1.read_bytes() if v1_bytes is None else v1_bytes
    path.write_bytes(head + "".join(json.dumps(case) + "\n" for case in cases).encode())
    return path


def failures_of(check_data: ModuleType, path: Path) -> list[str]:
    """The messages with the temp path cut out, so that its digits and words cannot match."""
    failures = check_data.check_eval_v2(check_data.Summary(), path)
    return [message.replace(str(path), "<v2>") for message in failures]


def assert_reported(failures: list[str], *needles: str) -> None:
    """One message holds all the needles (case-insensitive)."""
    assert any(all(n.lower() in m.lower() for n in needles) for m in failures), (
        f"no failure names {needles}: {failures}"
    )


# --------------------------------------------------------------------------- passing


def test_valid_v2_set_passes(check_data: ModuleType, tmp_path: Path) -> None:
    cases = hard_cases()
    assert len(cases) == 32
    assert failures_of(check_data, write_v2(tmp_path, cases)) == []


def test_absent_v2_set_passes(
    check_data: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    absent = tmp_path / "absent.jsonl"
    assert check_data.check_eval_v2(check_data.Summary(), absent) == []
    monkeypatch.setattr(check_data, "EVAL_V2", absent)
    assert check_data.main([]) == 0, capsys.readouterr().out


def test_main_fails_on_a_broken_v2_set(
    check_data: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    cases = hard_cases()
    cases[0]["kind"] = "tricky"
    monkeypatch.setattr(check_data, "EVAL_V2", write_v2(tmp_path, cases), raising=False)
    assert check_data.main([]) == 1
    out = capsys.readouterr().out
    assert "HC-001" in out and "tricky" in out


def test_default_v2_path_is_the_committed_location(check_data: ModuleType) -> None:
    assert check_data.EVAL_V2 == REPO_ROOT / "eval" / "sets" / "v2.jsonl"


# --------------------------------------------------------------------------- v1 lines


def _v1_lines() -> list[bytes]:
    return V1.read_bytes().splitlines(keepends=True)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        pytest.param(b"parental leave", b"parental time off", id="text"),
        pytest.param(b'"hops": 1', b'"hops":  1', id="spacing-only"),
        pytest.param(b"}\n", b"}\r\n", id="line-ending"),
    ],
)
def test_changed_v1_line_fails(
    check_data: ModuleType, tmp_path: Path, old: bytes, new: bytes
) -> None:
    lines = _v1_lines()
    assert old in lines[0]
    lines[0] = lines[0].replace(old, new, 1)
    path = write_v2(tmp_path, hard_cases(), v1_bytes=b"".join(lines))
    assert_reported(failures_of(check_data, path), "<v2>:1:", "v1.jsonl")


def test_missing_v1_line_fails(check_data: ModuleType, tmp_path: Path) -> None:
    lines = _v1_lines()
    del lines[-1]
    path = write_v2(tmp_path, hard_cases(), v1_bytes=b"".join(lines))
    assert_reported(failures_of(check_data, path), "v1.jsonl")


# --------------------------------------------------------------------------- kind, sources, hops


def test_unknown_kind_fails(check_data: ModuleType, tmp_path: Path) -> None:
    cases = hard_cases()
    cases[0]["kind"] = "tricky"
    failures = failures_of(check_data, write_v2(tmp_path, cases))
    assert_reported(failures, "HC-001", "kind", "tricky")


def test_missing_kind_fails(check_data: ModuleType, tmp_path: Path) -> None:
    cases = hard_cases()
    del cases[0]["kind"]
    assert_reported(failures_of(check_data, write_v2(tmp_path, cases)), "HC-001", "kind")


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("leave/sabbatical.md", id="not-in-corpus"),
        pytest.param(PLANTED_SOURCE, id="planted"),
    ],
)
def test_bad_source_fails(check_data: ModuleType, tmp_path: Path, source: str) -> None:
    cases = hard_cases()
    cases[0]["expected_sources"][1] = source
    failures = failures_of(check_data, write_v2(tmp_path, cases))
    assert_reported(failures, "HC-001", source)


@pytest.mark.parametrize(
    ("kind", "count", "hops"),
    [("chained", 1, 2), ("wide", 2, 2), ("personal", 0, 0)],
)
def test_too_few_sources_fails(
    check_data: ModuleType, tmp_path: Path, kind: str, count: int, hops: int
) -> None:
    cases = hard_cases()
    case = first_of(cases, kind)
    case["expected_sources"] = SOURCES[:count]
    case["hops"] = hops
    failures = failures_of(check_data, write_v2(tmp_path, cases))
    assert_reported(failures, case["id"], "source")


@pytest.mark.parametrize(
    ("kind", "count", "hops"),
    [
        ("wide", 3, 2),
        ("wide", 3, 4),
        ("personal", 1, 2),
        ("personal", 2, 1),
        ("chained", 2, 1),
        ("chained", 2, 4),
    ],
)
def test_wrong_hops_fails(
    check_data: ModuleType, tmp_path: Path, kind: str, count: int, hops: int
) -> None:
    cases = hard_cases()
    case = first_of(cases, kind)
    case["expected_sources"] = SOURCES[:count]
    case["hops"] = hops
    failures = failures_of(check_data, write_v2(tmp_path, cases))
    assert_reported(failures, case["id"], "hops")


# --------------------------------------------------------------------------- ids and questions


@pytest.mark.parametrize("bad_id", ["HC-1", "HC-0001", "EC-901", "hc-001"])
def test_bad_id_format_fails(check_data: ModuleType, tmp_path: Path, bad_id: str) -> None:
    cases = hard_cases()
    cases[0]["id"] = bad_id
    failures = failures_of(check_data, write_v2(tmp_path, cases))
    assert_reported(failures, bad_id, "HC-NNN")


def test_repeated_id_fails(check_data: ModuleType, tmp_path: Path) -> None:
    cases = hard_cases()
    cases[1]["id"] = cases[0]["id"]
    failures = failures_of(check_data, write_v2(tmp_path, cases))
    assert_reported(failures, "duplicate", "HC-001")


def test_repeated_hard_question_fails(check_data: ModuleType, tmp_path: Path) -> None:
    cases = hard_cases()
    cases[1]["question"] = cases[0]["question"]
    failures = failures_of(check_data, write_v2(tmp_path, cases))
    assert_reported(failures, "duplicate", "question", cases[0]["question"])


def test_hard_question_repeating_a_v1_question_fails(
    check_data: ModuleType, tmp_path: Path
) -> None:
    question = json.loads(_v1_lines()[0])["question"]
    cases = hard_cases()
    cases[0]["question"] = question
    failures = failures_of(check_data, write_v2(tmp_path, cases))
    assert_reported(failures, "duplicate", "question", question)


# --------------------------------------------------------------------------- counts


@pytest.mark.parametrize(
    ("kind", "counts"),
    [
        ("chained", {"chained": 7, "wide": 13, "personal": 12}),
        ("wide", {"chained": 14, "wide": 7, "personal": 11}),
        ("personal", {"chained": 14, "wide": 11, "personal": 7}),
    ],
)
def test_fewer_than_8_test_cases_of_a_kind_fails(
    check_data: ModuleType, tmp_path: Path, kind: str, counts: dict[str, int]
) -> None:
    cases = hard_cases(**counts)
    assert len(cases) == 32
    failures = failures_of(check_data, write_v2(tmp_path, cases))
    assert_reported(failures, kind, "7", "8")


def test_dev_cases_do_not_count_toward_the_8_of_a_kind(
    check_data: ModuleType, tmp_path: Path
) -> None:
    cases = hard_cases(chained=14)
    for case in [c for c in cases if c["kind"] == "wide"][:3]:
        case["split"] = "dev"
    assert sum(c["split"] == "test" for c in cases) == 31
    failures = failures_of(check_data, write_v2(tmp_path, cases))
    assert_reported(failures, "wide", "7", "8")


def test_fewer_than_30_hard_test_cases_fails(check_data: ModuleType, tmp_path: Path) -> None:
    # 29 test cases, every kind still at 8 or more; the 50 v1 lines do not count.
    cases = hard_cases()
    for case in cases[:3]:
        case["split"] = "dev"
    failures = failures_of(check_data, write_v2(tmp_path, cases))
    assert_reported(failures, "29", "30")

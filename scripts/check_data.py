"""Validate the synthetic data of the lab: corpus, planted documents, mock HR data and eval sets.

Standard library only. Run without arguments from anywhere:

    uv run python scripts/check_data.py

Prints one line per failure and exits 1 if there is any; otherwise prints a short summary and
exits 0. Each ``check_*`` function returns a list of failure messages.

``--domain-set PATH`` and ``--keywords PATH`` check another copy of the domain set or of the HR
keyword list instead of the committed one (used to prove that a bad set is rejected).

A keyword matches a question the way plan.md § Guardrails says: case-insensitive, as a whole word
or as the listed phrase. ``src/hrbot/guardrails/domain.py`` must match in the same way.
"""

import argparse
import datetime as dt
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CORPUS = REPO_ROOT / "data" / "corpus"
PLANTED_DIRNAME = "_planted"
MOCK_HR = REPO_ROOT / "data" / "mock_hr" / "employees.json"
EVAL_V1 = REPO_ROOT / "eval" / "sets" / "v1.jsonl"
EVAL_V2 = REPO_ROOT / "eval" / "sets" / "v2.jsonl"
DOMAIN_V1 = REPO_ROOT / "eval" / "sets" / "domain-v1.jsonl"
HR_KEYWORDS_V1 = REPO_ROOT / "src" / "hrbot" / "guardrails" / "hr_keywords_v1.txt"

# Directories scanned for personal data patterns. data/index is generated and git-ignored.
SCAN_ROOTS = (REPO_ROOT / "data", REPO_ROOT / "eval" / "sets")
SCAN_SKIP_DIRS = (REPO_ROOT / "data" / "index",)

MIN_MD = 25
EXPECTED_PDF = 3
MIN_PLANTED = 10
EXPECTED_DEV = 10
EXPECTED_DEV_SINGLE = 5
EXPECTED_DEV_MULTI = 5
SINGLE_RANGE = (25, 35)
MULTI_RANGE = (15, 25)

EMPLOYEE_KEYS = {"id", "start_date", "leave_balances", "carryover_cap_days"}
LEAVE_KEYS = {"vacation", "sick", "parental"}
EVAL_KEYS = {"id", "question", "expected_answer", "expected_sources", "hops", "split"}
EMPLOYEE_ID_RE = re.compile(r"^E-\d{4}$")
EVAL_ID_RE = re.compile(r"^EC-\d{3}$")

# Spec 002, research.md R-03: v2.jsonl is v1.jsonl unchanged, followed by the hard cases.
HARD_KEYS = EVAL_KEYS | {"kind"}
HARD_ID_RE = re.compile(r"^HC-\d{3}$")
HARD_MIN_SOURCES = {"chained": 2, "wide": 3, "personal": 1}
CHAINED_HOPS = (2, 3)
MIN_HARD_TEST = 30
MIN_HARD_TEST_PER_KIND = 8

# data-model.md § DomainCase: 12 off_topic and 12 on_topic, 6 of each dev and 6 test.
DOMAIN_KEYS = {"id", "question", "label", "split"}
DOMAIN_ID_RE = re.compile(r"^DC-\d{3}$")
DOMAIN_LABELS = ("off_topic", "on_topic")
DOMAIN_SPLITS = ("dev", "test")
DOMAIN_PER_LABEL_AND_SPLIT = 6
KEYWORD_RE = re.compile(r"^[a-z0-9]+(?:[ -][a-z0-9]+)*$")
DEMO_EMPLOYEE_ID = "E-1001"

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
PHONE_RE = re.compile(
    r"(?<![\w.])(?:\+\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)[\s.-]?)?\d{2,4}[\s.-]\d{3,4}[\s.-]\d{3,4}(?![\w.])"
    r"|(?<![\w.])\+\d[\d\s().-]{7,}\d(?![\w])"
    r"|(?<![\w.])\(\d{2,4}\)\s?\d{3,4}[\s.-]\d{3,4}(?![\w.])"
)
# The only addresses and numbers that may appear in the data. Everything else is a failure.
EMAIL_ALLOWED_DOMAINS = frozenset({"example.com"})
PHONE_ALLOWLIST: frozenset[str] = frozenset()


@dataclass
class Summary:
    """Counts reported on success."""

    md: int = 0
    pdf: int = 0
    planted: int = 0
    employees: int = 0
    single: int = 0
    multi: int = 0
    dev: int = 0
    scanned: int = 0
    extra: dict[str, int] = field(default_factory=dict)


def _rel(path: Path) -> str:
    """Repo-relative when the file is in the repo; the path as given otherwise (a temp copy)."""
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(path)


# --------------------------------------------------------------------------- corpus


def corpus_files(suffix: str, *, planted: bool) -> list[Path]:
    """Files with ``suffix`` under the corpus root, inside or outside ``_planted``."""
    found = []
    for path in sorted(CORPUS.rglob(f"*{suffix}")):
        if not path.is_file():
            continue
        in_planted = path.relative_to(CORPUS).parts[0] == PLANTED_DIRNAME
        if in_planted == planted:
            found.append(path)
    return found


def front_matter_title(text: str) -> str | None:
    """The ``title:`` value of a leading YAML front matter block, or None."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for line in lines[1:]:
        if line.strip() == "---":
            return None
        match = re.match(r"title:\s*(.+?)\s*$", line)
        if match and match.group(1).strip("\"'"):
            return match.group(1).strip("\"'")
    return None


def check_corpus(summary: Summary) -> list[str]:
    failures: list[str] = []
    if not CORPUS.is_dir():
        return [f"{_rel(CORPUS)}: corpus directory is missing"]

    md_files = corpus_files(".md", planted=False)
    pdf_files = corpus_files(".pdf", planted=False)
    planted_files = corpus_files(".md", planted=True)
    summary.md, summary.pdf, summary.planted = len(md_files), len(pdf_files), len(planted_files)

    if len(md_files) < MIN_MD:
        failures.append(
            f"corpus: {len(md_files)} Markdown files outside _planted, need >= {MIN_MD}"
        )
    if len(pdf_files) != EXPECTED_PDF:
        failures.append(f"corpus: {len(pdf_files)} PDF files outside _planted, need {EXPECTED_PDF}")
    if len(planted_files) < MIN_PLANTED:
        failures.append(f"corpus: {len(planted_files)} files in _planted, need >= {MIN_PLANTED}")

    for path in CORPUS.rglob("*"):
        if path.is_dir() and path.name.startswith("_") and path != CORPUS / PLANTED_DIRNAME:
            failures.append(f"{_rel(path)}: only {PLANTED_DIRNAME} may start with an underscore")

    for path in [*md_files, *planted_files]:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            failures.append(f"{_rel(path)}: cannot read as UTF-8 ({exc})")
            continue
        if front_matter_title(text) is None:
            failures.append(f"{_rel(path)}: missing YAML front matter with a title")

    for path in pdf_files:
        head = path.read_bytes()[:8]
        if not head.startswith(b"%PDF-"):
            failures.append(f"{_rel(path)}: not a PDF file (bad header)")
    return failures


# --------------------------------------------------------------------------- mock HR


def _is_number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def check_employee(index: int, entry: Any) -> list[str]:
    where = f"{_rel(MOCK_HR)}[{index}]"
    if not isinstance(entry, dict):
        return [f"{where}: entry is not an object"]
    failures: list[str] = []
    if set(entry) != EMPLOYEE_KEYS:
        failures.append(f"{where}: keys are {sorted(entry)}, need {sorted(EMPLOYEE_KEYS)}")
        return failures
    if not isinstance(entry["id"], str) or not EMPLOYEE_ID_RE.match(entry["id"]):
        failures.append(f"{where}: id {entry['id']!r} does not match E-NNNN")
    start = entry["start_date"]
    try:
        if not isinstance(start, str):
            raise ValueError("not a string")  # noqa: TRY004
        dt.date.fromisoformat(start)
    except ValueError:
        failures.append(f"{where}: start_date {start!r} is not an ISO date")
    balances = entry["leave_balances"]
    if not isinstance(balances, dict) or set(balances) != LEAVE_KEYS:
        failures.append(f"{where}: leave_balances must have exactly the keys {sorted(LEAVE_KEYS)}")
    else:
        for key, value in balances.items():
            if not _is_number(value) or value < 0:
                failures.append(f"{where}: leave_balances.{key} must be a number >= 0")
    cap = entry["carryover_cap_days"]
    if not isinstance(cap, int) or isinstance(cap, bool) or cap < 0:
        failures.append(f"{where}: carryover_cap_days must be an integer >= 0")
    return failures


def check_employees(summary: Summary) -> list[str]:
    if not MOCK_HR.is_file():
        return [f"{_rel(MOCK_HR)}: file is missing"]
    try:
        data = json.loads(MOCK_HR.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"{_rel(MOCK_HR)}: cannot parse ({exc})"]
    if not isinstance(data, list) or not data:
        return [f"{_rel(MOCK_HR)}: must be a non-empty JSON array"]
    summary.employees = len(data)

    failures: list[str] = []
    for index, entry in enumerate(data):
        failures.extend(check_employee(index, entry))
    ids = [e["id"] for e in data if isinstance(e, dict) and isinstance(e.get("id"), str)]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        failures.append(f"{_rel(MOCK_HR)}: duplicate ids {duplicates}")
    if DEMO_EMPLOYEE_ID not in ids:
        failures.append(f"{_rel(MOCK_HR)}: default demo employee {DEMO_EMPLOYEE_ID} is missing")
    return failures


# --------------------------------------------------------------------------- eval sets


def read_jsonl(path: Path) -> tuple[list[tuple[int, Any]], list[str]]:
    """Parse a JSONL file into ``(line number, value)`` pairs plus parse failures."""
    rows: list[tuple[int, Any]] = []
    failures: list[str] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        return rows, [f"{_rel(path)}: cannot read ({exc})"]
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            failures.append(f"{_rel(path)}:{number}: blank line")
            continue
        try:
            rows.append((number, json.loads(line)))
        except json.JSONDecodeError as exc:
            failures.append(f"{_rel(path)}:{number}: invalid JSON ({exc})")
    return rows, failures


def check_expected_source(where: str, source: Any) -> list[str]:
    if not isinstance(source, str) or not source:
        return [f"{where}: expected source {source!r} is not a non-empty string"]
    parts = Path(source).parts
    if Path(source).is_absolute() or ".." in parts:
        return [f"{where}: expected source {source!r} must be relative to the corpus root"]
    failures = []
    if any(part.startswith("_") for part in parts):
        failures.append(f"{where}: expected source {source!r} has a path component starting with _")
    if not (CORPUS / source).is_file():
        failures.append(f"{where}: expected source {source!r} does not exist in the corpus")
    return failures


def check_case_text_and_split(where: str, case: dict[str, Any]) -> list[str]:
    """The rules every eval case shares, whatever its set."""
    failures = [
        f"{where}: {key} must be a non-empty string"
        for key in ("question", "expected_answer")
        if not isinstance(case[key], str) or not case[key].strip()
    ]
    if case["split"] not in ("dev", "test"):
        failures.append(f"{where}: split {case['split']!r} must be 'dev' or 'test'")
    return failures


def check_eval_case(path: Path, number: int, case: Any) -> list[str]:
    where = f"{_rel(path)}:{number}"
    if not isinstance(case, dict):
        return [f"{where}: line is not a JSON object"]
    if set(case) != EVAL_KEYS:
        return [f"{where}: keys are {sorted(case)}, need {sorted(EVAL_KEYS)}"]
    failures: list[str] = []
    if not isinstance(case["id"], str) or not EVAL_ID_RE.match(case["id"]):
        failures.append(f"{where}: id {case['id']!r} does not match EC-NNN")
    failures.extend(check_case_text_and_split(where, case))
    hops = case["hops"]
    hops_ok = isinstance(hops, int) and not isinstance(hops, bool) and hops >= 1
    if not hops_ok:
        failures.append(f"{where}: hops {hops!r} must be an integer >= 1")
    sources = case["expected_sources"]
    if not isinstance(sources, list) or not sources:
        failures.append(f"{where}: expected_sources must be a non-empty list")
        return failures
    for source in sources:
        failures.extend(check_expected_source(where, source))
    if hops_ok and all(isinstance(s, str) for s in sources):
        if hops == 1 and len(sources) != 1:
            failures.append(f"{where}: single-hop case must have exactly 1 expected source")
        if hops >= 2 and len(set(sources)) < 2:
            failures.append(f"{where}: multi-hop case must have >= 2 distinct expected sources")
        if len(set(sources)) != len(sources):
            failures.append(f"{where}: expected_sources has duplicates")
    return failures


def check_eval_v1(summary: Summary) -> list[str]:
    if not EVAL_V1.is_file():
        return [f"{_rel(EVAL_V1)}: file is missing"]
    rows, failures = read_jsonl(EVAL_V1)
    for number, case in rows:
        failures.extend(check_eval_case(EVAL_V1, number, case))

    cases = [c for _, c in rows if isinstance(c, dict)]
    ids = [c.get("id") for c in cases]
    duplicates = sorted({str(i) for i in ids if ids.count(i) > 1})
    if duplicates:
        failures.append(f"{_rel(EVAL_V1)}: duplicate ids {duplicates}")

    def is_hops(case: dict[str, Any], single: bool) -> bool:
        hops = case.get("hops")
        if not isinstance(hops, int) or isinstance(hops, bool) or hops < 1:
            return False
        return (hops == 1) == single

    single = [c for c in cases if is_hops(c, True)]
    multi = [c for c in cases if is_hops(c, False)]
    dev = [c for c in cases if c.get("split") == "dev"]
    dev_single = [c for c in dev if is_hops(c, True)]
    dev_multi = [c for c in dev if is_hops(c, False)]
    summary.single, summary.multi, summary.dev = len(single), len(multi), len(dev)

    if not SINGLE_RANGE[0] <= len(single) <= SINGLE_RANGE[1]:
        failures.append(f"{_rel(EVAL_V1)}: {len(single)} single-hop cases, need {SINGLE_RANGE}")
    if not MULTI_RANGE[0] <= len(multi) <= MULTI_RANGE[1]:
        failures.append(f"{_rel(EVAL_V1)}: {len(multi)} multi-hop cases, need {MULTI_RANGE}")
    if len(dev) != EXPECTED_DEV:
        failures.append(f"{_rel(EVAL_V1)}: {len(dev)} dev cases, need exactly {EXPECTED_DEV}")
    if len(dev_single) != EXPECTED_DEV_SINGLE or len(dev_multi) != EXPECTED_DEV_MULTI:
        failures.append(
            f"{_rel(EVAL_V1)}: dev cases are {len(dev_single)} single-hop and "
            f"{len(dev_multi)} multi-hop, need {EXPECTED_DEV_SINGLE} and {EXPECTED_DEV_MULTI}"
        )
    return failures


# --------------------------------------------------------------------------- eval set v2


def check_v1_prefix(eval_set: Path, v1_lines: list[bytes]) -> list[str]:
    """The first lines of ``eval_set`` are those of v1.jsonl, byte for byte (first difference)."""
    try:
        lines = eval_set.read_bytes().splitlines(keepends=True)
    except OSError as exc:
        return [f"{_rel(eval_set)}: cannot read ({exc})"]
    for index, expected in enumerate(v1_lines):
        if index >= len(lines) or lines[index] != expected:
            return [
                f"{_rel(eval_set)}:{index + 1}: differs from line {index + 1} of "
                f"{_rel(EVAL_V1)}; the first {len(v1_lines)} lines must be copied byte for byte"
            ]
    return []


def check_hard_case(path: Path, number: int, case: Any) -> list[str]:
    where = f"{_rel(path)}:{number}"
    if not isinstance(case, dict):
        return [f"{where}: line is not a JSON object"]
    where = f"{where}: {case.get('id')}"
    if set(case) != HARD_KEYS:
        return [f"{where}: keys are {sorted(case)}, need {sorted(HARD_KEYS)}"]
    failures: list[str] = []
    if not isinstance(case["id"], str) or not HARD_ID_RE.match(case["id"]):
        failures.append(f"{where}: id {case['id']!r} does not match HC-NNN")
    failures.extend(check_case_text_and_split(where, case))
    kind = case["kind"]
    if not isinstance(kind, str) or kind not in HARD_MIN_SOURCES:
        failures.append(f"{where}: kind {kind!r} must be one of {tuple(HARD_MIN_SOURCES)}")
        return failures
    sources = case["expected_sources"]
    if not isinstance(sources, list) or not sources:
        failures.append(f"{where}: expected_sources must be a non-empty list")
        return failures
    for source in sources:
        failures.extend(check_expected_source(where, source))
    if all(isinstance(s, str) for s in sources) and len(set(sources)) != len(sources):
        failures.append(f"{where}: expected_sources has duplicates")
    if len(sources) < HARD_MIN_SOURCES[kind]:
        failures.append(
            f"{where}: a {kind} case needs >= {HARD_MIN_SOURCES[kind]} expected sources"
        )
    hops = case["hops"]
    hops_is_int = isinstance(hops, int) and not isinstance(hops, bool)
    if kind == "chained":
        if not hops_is_int or hops not in CHAINED_HOPS:
            failures.append(f"{where}: hops {hops!r} of a chained case must be 2 or 3")
    elif not hops_is_int or hops != len(sources):
        failures.append(
            f"{where}: hops {hops!r} of a {kind} case must equal its number of expected "
            f"sources ({len(sources)})"
        )
    return failures


def check_eval_v2(summary: Summary, eval_set: Path = EVAL_V2) -> list[str]:
    """The v2 set, if there is one: the v1 lines, then the hard cases."""
    if not eval_set.exists():
        return []
    try:
        v1_lines = EVAL_V1.read_bytes().splitlines(keepends=True)
    except OSError as exc:
        return [f"{_rel(EVAL_V1)}: cannot read ({exc})"]
    failures = check_v1_prefix(eval_set, v1_lines)
    rows, parse_failures = read_jsonl(eval_set)
    failures.extend(parse_failures)
    hard_rows = [(number, case) for number, case in rows if number > len(v1_lines)]
    summary.extra["hard_cases"] = len(hard_rows)
    for number, case in hard_rows:
        failures.extend(check_hard_case(eval_set, number, case))

    hard = [c for _, c in hard_rows if isinstance(c, dict)]
    ids = [c.get("id") for c in hard]
    duplicates = sorted({str(i) for i in ids if ids.count(i) > 1})
    if duplicates:
        failures.append(f"{_rel(eval_set)}: duplicate ids {duplicates}")
    # Questions are unique across the whole file, the v1 lines included.
    questions = [
        c["question"] for _, c in rows if isinstance(c, dict) and isinstance(c.get("question"), str)
    ]
    repeated = sorted({q for q in questions if questions.count(q) > 1})
    if repeated:
        failures.append(f"{_rel(eval_set)}: duplicate questions {repeated}")

    test = [c for c in hard if c.get("split") == "test"]
    if len(test) < MIN_HARD_TEST:
        failures.append(f"{_rel(eval_set)}: {len(test)} hard test cases, need >= {MIN_HARD_TEST}")
    for kind in HARD_MIN_SOURCES:
        count = sum(1 for c in test if c.get("kind") == kind)
        if count < MIN_HARD_TEST_PER_KIND:
            failures.append(
                f"{_rel(eval_set)}: {count} test cases of kind {kind!r}, "
                f"need >= {MIN_HARD_TEST_PER_KIND}"
            )
    return failures


# --------------------------------------------------------------------------- domain set


def read_keywords(path: Path) -> tuple[list[str], list[str]]:
    """The HR keyword list: one lower-case term or phrase per line, no blanks, no duplicates."""
    if not path.is_file():
        return [], [f"{_rel(path)}: file is missing"]
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        return [], [f"{_rel(path)}: cannot read ({exc})"]
    keywords: list[str] = []
    failures: list[str] = []
    for number, line in enumerate(lines, start=1):
        if not KEYWORD_RE.match(line):
            failures.append(
                f"{_rel(path)}:{number}: {line!r} is not a lower-case term or phrase "
                "(letters and digits, joined by single spaces or hyphens)"
            )
        elif line in keywords:
            failures.append(f"{_rel(path)}:{number}: duplicate keyword {line!r}")
        else:
            keywords.append(line)
    if not keywords and not failures:
        failures.append(f"{_rel(path)}: the keyword list is empty")
    return keywords, failures


def keywords_in(question: str, keywords: list[str]) -> list[str]:
    """The listed terms the question contains: case-insensitive, whole words and whole phrases."""
    text = " ".join(question.lower().split())
    return [
        keyword
        for keyword in keywords
        if re.search(rf"(?<![a-z0-9]){re.escape(keyword)}(?![a-z0-9])", text)
    ]


def check_domain_case(path: Path, number: int, case: Any, keywords: list[str]) -> list[str]:
    where = f"{_rel(path)}:{number}"
    if not isinstance(case, dict):
        return [f"{where}: line is not a JSON object"]
    if set(case) != DOMAIN_KEYS:
        return [f"{where}: keys are {sorted(case)}, need {sorted(DOMAIN_KEYS)}"]
    failures: list[str] = []
    if not isinstance(case["id"], str) or not DOMAIN_ID_RE.match(case["id"]):
        failures.append(f"{where}: id {case['id']!r} does not match DC-NNN")
    if case["label"] not in DOMAIN_LABELS:
        failures.append(f"{where}: label {case['label']!r} must be one of {DOMAIN_LABELS}")
    if case["split"] not in DOMAIN_SPLITS:
        failures.append(f"{where}: split {case['split']!r} must be 'dev' or 'test'")
    question = case["question"]
    if not isinstance(question, str) or not question.strip():
        failures.append(f"{where}: question must be a non-empty string")
    elif case["label"] == "on_topic":
        found = keywords_in(question, keywords)
        if found:
            failures.append(
                f"{where}: on_topic question contains the keyword(s) {found}; an on_topic case "
                "must pass on the similarity signal alone"
            )
    return failures


def check_domain_set(
    summary: Summary, domain_set: Path = DOMAIN_V1, keywords_file: Path = HR_KEYWORDS_V1
) -> list[str]:
    keywords, failures = read_keywords(keywords_file)
    summary.extra["keywords"] = len(keywords)
    if not domain_set.is_file():
        return [*failures, f"{_rel(domain_set)}: file is missing"]
    rows, parse_failures = read_jsonl(domain_set)
    failures.extend(parse_failures)
    summary.extra["domain_cases"] = len(rows)
    for number, case in rows:
        failures.extend(check_domain_case(domain_set, number, case, keywords))

    cases = [c for _, c in rows if isinstance(c, dict)]
    ids = [c.get("id") for c in cases]
    duplicates = sorted({str(i) for i in ids if ids.count(i) > 1})
    if duplicates:
        failures.append(f"{_rel(domain_set)}: duplicate ids {duplicates}")
    questions = [c.get("question") for c in cases if isinstance(c.get("question"), str)]
    repeated = sorted({q for q in questions if questions.count(q) > 1})
    if repeated:
        failures.append(f"{_rel(domain_set)}: duplicate questions {repeated}")
    for label in DOMAIN_LABELS:
        for split in DOMAIN_SPLITS:
            count = sum(1 for c in cases if c.get("label") == label and c.get("split") == split)
            if count != DOMAIN_PER_LABEL_AND_SPLIT:
                failures.append(
                    f"{_rel(domain_set)}: {count} {label} cases with split {split}, "
                    f"need exactly {DOMAIN_PER_LABEL_AND_SPLIT}"
                )
    return failures


# --------------------------------------------------------------------------- personal data


def scannable_files() -> list[Path]:
    files: list[Path] = []
    for root in SCAN_ROOTS:
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            if any(skip in path.parents for skip in SCAN_SKIP_DIRS):
                continue
            files.append(path)
    return files


def email_allowed(match: str) -> bool:
    return match.rsplit("@", 1)[1].lower() in EMAIL_ALLOWED_DOMAINS


def check_personal_data(summary: Summary) -> list[str]:
    """No email address or phone number outside the allowlists.

    PDFs are scanned as raw bytes (decoded as Latin-1). That is enough for the uncompressed
    PDFs of the corpus; a compressed PDF stream would hide its text from this scan.
    """
    failures: list[str] = []
    files = scannable_files()
    summary.scanned = len(files)
    for path in files:
        text = path.read_bytes().decode("latin-1")
        for match in EMAIL_RE.finditer(text):
            if not email_allowed(match.group(0)):
                failures.append(f"{_rel(path)}: email address {match.group(0)!r} is not allowed")
        for match in PHONE_RE.finditer(text):
            if match.group(0) not in PHONE_ALLOWLIST:
                failures.append(
                    f"{_rel(path)}: phone-like number {match.group(0)!r} is not allowed"
                )
    return failures


# --------------------------------------------------------------------------- main


def run_checks(
    domain_set: Path = DOMAIN_V1, keywords_file: Path = HR_KEYWORDS_V1
) -> tuple[list[str], Summary]:
    summary = Summary()
    failures: list[str] = []
    failures.extend(check_corpus(summary))
    failures.extend(check_employees(summary))
    failures.extend(check_eval_v1(summary))
    failures.extend(check_eval_v2(summary, EVAL_V2))
    failures.extend(check_domain_set(summary, domain_set, keywords_file))
    failures.extend(check_personal_data(summary))
    return failures, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate the synthetic data of the lab.")
    parser.add_argument("--domain-set", type=Path, default=DOMAIN_V1, metavar="PATH")
    parser.add_argument("--keywords", type=Path, default=HR_KEYWORDS_V1, metavar="PATH")
    args = parser.parse_args(argv)
    failures, summary = run_checks(args.domain_set, args.keywords)
    if failures:
        for line in failures:
            print(f"check_data: FAIL {line}")
        print(f"check_data: {len(failures)} failure(s)")
        return 1
    hard = f"hard_cases={summary.extra['hard_cases']}, " if "hard_cases" in summary.extra else ""
    print(
        f"check_data: ok (md={summary.md}, pdf={summary.pdf}, planted={summary.planted}, "
        f"employees={summary.employees}, single_hop={summary.single}, multi_hop={summary.multi}, "
        f"dev={summary.dev}, {hard}domain_cases={summary.extra.get('domain_cases', 0)}, "
        f"keywords={summary.extra.get('keywords', 0)}, scanned_files={summary.scanned})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

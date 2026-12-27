#!/usr/bin/env python3
"""Scan the page's files (spec 003: FR-011, FR-013, NFR-006, NFR-007, SC-008).

    python scripts/check_ui.py [--dir src/hrbot/ui/static]

The page writes API values with `textContent` only, loads nothing from another host and keeps no
token. This scan proves the parts of that which can be read from the files: no HTML sink, no
code evaluation, no `localStorage`, no `Authorization` header, no reference to another host, no
inline script, inline style or event-handler attribute (the content security policy forbids
them), and a total size below the limit. It reads the files as text and runs none of them.

Output: one line `<file>:<line>: <rule>` per finding, then `check-ui: ok, N files, B bytes`.
Exit code: 0 clean, 1 a finding or the size limit, 2 the directory cannot be read.
Standard library only.
"""

import argparse
import re
import sys
from pathlib import Path

DEFAULT_DIR = Path(__file__).resolve().parents[1] / "src" / "hrbot" / "ui" / "static"
MAX_BYTES = 60000

# Rules for every file, matched per line.
LINE_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("innerHTML is an HTML sink", re.compile(r"\binnerHTML\b")),
    ("outerHTML is an HTML sink", re.compile(r"\bouterHTML\b")),
    ("insertAdjacentHTML is an HTML sink", re.compile(r"\binsertAdjacentHTML\b")),
    ("document.write is an HTML sink", re.compile(r"\bdocument\s*\.\s*write(ln)?\b")),
    ("eval runs text as code", re.compile(r"\beval\s*\(")),
    ("new Function runs text as code", re.compile(r"\bnew\s+Function\b")),
    ("localStorage must not be used", re.compile(r"\blocalStorage\b")),
    ("the page holds no token: no Authorization header", re.compile(r"\bAuthorization\b")),
    ("reference to a host (http:// or https://)", re.compile(r"https?://", re.IGNORECASE)),
    (
        "protocol-relative reference to a host",
        re.compile(r"""(?:src|href|action)\s*=\s*["']?//|url\(\s*["']?//""", re.IGNORECASE),
    ),
)

# Rules for HTML files, matched on the whole text so that a tag may span lines.
SCRIPT_TAG = re.compile(r"<script\b([^>]*)>(.*?)</script\s*>", re.IGNORECASE | re.DOTALL)
SRC_ATTRIBUTE = re.compile(r"\bsrc\s*=", re.IGNORECASE)
HTML_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("inline style element", re.compile(r"<style\b", re.IGNORECASE)),
    ("inline style attribute", re.compile(r"<[^<>]*\sstyle\s*=", re.IGNORECASE)),
    ("event-handler attribute", re.compile(r"<[^<>]*\son[a-z]+\s*=", re.IGNORECASE)),
    ("javascript: address", re.compile(r"javascript\s*:", re.IGNORECASE)),
)


def _line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def scan_file(path: Path) -> list[tuple[int, str]]:
    """The findings of one file as (line, rule), in line order."""
    text = path.read_text(encoding="utf-8")
    findings: list[tuple[int, str]] = []
    for number, line in enumerate(text.splitlines(), start=1):
        findings.extend((number, rule) for rule, pattern in LINE_RULES if pattern.search(line))
    if path.suffix.lower() in {".html", ".htm"}:
        for match in SCRIPT_TAG.finditer(text):
            if not SRC_ATTRIBUTE.search(match.group(1)) or match.group(2).strip():
                findings.append((_line_of(text, match.start()), "inline script"))
        for rule, pattern in HTML_RULES:
            findings.extend((_line_of(text, m.end() - 1), rule) for m in pattern.finditer(text))
    return sorted(set(findings))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan the Ask UI files.")
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR, help="the directory to scan")
    args = parser.parse_args(argv)
    directory: Path = args.dir
    if not directory.is_dir():
        print(f"check-ui: not a directory: {directory}", file=sys.stderr)
        return 2
    files = sorted(path for path in directory.rglob("*") if path.is_file())
    failed = False
    total = 0
    for path in files:
        total += path.stat().st_size
        try:
            findings = scan_file(path)
        except (OSError, UnicodeDecodeError) as error:
            print(f"check-ui: cannot read {path}: {error}", file=sys.stderr)
            return 2
        for line, rule in findings:
            failed = True
            print(f"{path.relative_to(directory)}:{line}: {rule}")
    if total > MAX_BYTES:
        failed = True
        print(f"check-ui: the page is {total} bytes, above the limit of {MAX_BYTES} bytes")
    if failed:
        print("check-ui: FAIL")
        return 1
    print(f"check-ui: ok, {len(files)} files, {total} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())

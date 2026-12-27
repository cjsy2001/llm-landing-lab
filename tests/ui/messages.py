"""The page's fixed messages, read from app.js so that the tests quote one place."""

import re
from pathlib import Path

APP_JS = Path(__file__).resolve().parents[2] / "src" / "hrbot" / "ui" / "static" / "app.js"
_ENTRY = re.compile(r'^\s*([A-Z][A-Z0-9_]*):\s*"((?:[^"\\]|\\.)*)",?\s*$', re.MULTILINE)


def message(key: str) -> str:
    """The value of `key` in a constant map at the top of app.js."""
    entries = dict(_ENTRY.findall(APP_JS.read_text(encoding="utf-8")))
    if key not in entries:
        raise KeyError(f"app.js has no message {key!r}")
    return entries[key].replace('\\"', '"')

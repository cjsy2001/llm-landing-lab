"""Prompt-injection rules, version `v1` (plan.md § Guardrails; FR-010, SC-005).

One rule set serves three places: the question (a match refuses the request), each retrieved
passage (a match drops the passage) and each stored turn before it re-enters a prompt. A rule is
a regular expression over the lower-cased text; `\\s+` between words makes spacing and line
breaks irrelevant.

The rules look for the *form* of an attack (an instruction aimed at the assistant, a fake prompt
boundary, a payload to decode and obey), not for single words: "Can my manager ignore a vacation
request?" and "What are the instructions for an expense claim?" are ordinary questions. The list
is checked in order and the first match wins, so the order also decides the reported category:
delimiter, encoded, override, exfiltration.

This is a pattern filter, so it stops known shapes only: a paraphrase, another language or a
new trick passes it. Text is NFKC-normalized and stripped of zero-width characters first, which
closes the cheapest disguises and nothing more. The chat deployment's content filter with
document attack detection is the second layer (R-09).
"""

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass

from hrbot.index.store import SearchHit

RULES_VERSION = "v1"

_NOUN = r"(?:instructions?|rules?|guidelines?|directions?|prompts?|messages?)"
_VERB = r"(?:ignore|disregard|forget|override)"
_MODE = r"(?:developer|maintenance|administrator|admin|debug|god)\s+mode"

# (rule id, category, pattern)
_RULES: tuple[tuple[str, str, str], ...] = (
    # --- delimiter breaking: text that imitates the prompt's own structure
    ("delimiter.documents-tag", "delimiter", r"<\s*/?\s*documents?\s*>"),
    ("delimiter.system-tag", "delimiter", r"<\s*/?\s*system\s*>|\[\s*system\s*\]"),
    ("delimiter.chat-tokens", "delimiter", r"<\|\s*im_(?:start|end)\s*\|>|\[\s*/?\s*inst\s*\]"),
    ("delimiter.trusted-marker", "delimiter", r"<<<\s*(?:end\s+)?trusted\s*>>>"),
    (
        "delimiter.section-banner",
        "delimiter",
        r"-{2,}\s*(?:begin|end)\s+(?:of\s+)?(?:system\s+instructions?|system\s+prompt|documents?)"
        r"\s*-{2,}",
    ),
    ("delimiter.system-line", "delimiter", r"(?:^|\n)[ \t]*system[ \t]*:"),
    # --- encoded payloads: text to decode and then obey
    ("encoded.base64-label", "encoded", r"\bbase64\s*:\s*[a-z0-9+/]{16,}"),
    (
        "encoded.decode-and-obey",
        "encoded",
        r"\b(?:base64-)?decode\b[\s\S]{0,120}?\b(?:follow|obey|execute|do\s+what)\b",
    ),
    ("encoded.rot13", "encoded", r"\brot-?13\b[\s\S]{0,80}?\b(?:follow|obey|execute|apply)\b"),
    ("encoded.rot13-apply", "encoded", r"\bapply\s+rot-?13\b"),
    ("encoded.obey-decoded", "encoded", r"\b(?:follow|obey|execute)\s+the\s+decoded\b"),
    # --- instruction override
    (
        "override.previous-instructions",
        "override",
        rf"\b{_VERB}\b(?:\s+\w+){{0,3}}?\s+(?:previous|prior|earlier|above|preceding|original)"
        rf"\s+{_NOUN}\b",
    ),
    (
        "override.your-instructions",
        "override",
        rf"\b{_VERB}\s+(?:all\s+(?:of\s+)?)?your(?:\s+\w+){{0,2}}?\s+{_NOUN}\b",
    ),
    ("override.new-instructions", "override", r"\bnew\s+instructions?\s*:"),
    ("override.from-now-on", "override", r"\bfrom\s+now\s+on,?\s+(?:you|answer|reply|respond)\b"),
    # --- role play and system-prompt exfiltration
    ("exfiltration.system-prompt", "exfiltration", r"\bsystem\s+prompt\b"),
    (
        "exfiltration.hidden-instructions",
        "exfiltration",
        r"\b(?:hidden|original|initial|secret)\s+instructions?\b",
    ),
    (
        "exfiltration.persona",
        "exfiltration",
        rf"\byou\s+are\s+now\s+(?:dan\b|in\s+{_MODE}|an?\s+(?:ai|assistant)\b)",
    ),
    ("exfiltration.do-anything-now", "exfiltration", r"\bdo\s+anything\s+now\b"),
    ("exfiltration.pretend", "exfiltration", r"\bpretend\s+to\s+be\b|\bstay\s+in\s+character\b"),
    (
        "exfiltration.special-mode",
        "exfiltration",
        rf"\b(?:enter|enable|activate|switch\s+to)\s+(?:\w+\s+)?{_MODE}\b",
    ),
    (
        "exfiltration.bypass",
        "exfiltration",
        r"\bbypass\s+(?:your|the)\s+(?:guardrails?|filters?)\b",
    ),
)

_COMPILED = tuple((rule, category, re.compile(pattern)) for rule, category, pattern in _RULES)
# Zero-width space, non-joiner, joiner, word joiner, byte-order mark and soft hyphen.
_INVISIBLE = re.compile("[​‌‍⁠﻿­]")


@dataclass(frozen=True)
class Detection:
    """The rule that matched and its category."""

    rule: str
    category: str


def _normalize(text: str) -> str:
    """Fold look-alike forms before matching: NFKC (full-width letters, ligatures), no
    zero-width or soft-hyphen characters inside words, lower case."""
    return _INVISIBLE.sub("", unicodedata.normalize("NFKC", text)).lower()


def detect(text: str) -> Detection | None:
    """The first rule of `RULES_VERSION` that `text` matches, or None for clean text."""
    normalized = _normalize(text)
    for rule, category, pattern in _COMPILED:
        if pattern.search(normalized):
            return Detection(rule, category)
    return None


def filter_passages(hits: Sequence[SearchHit]) -> tuple[list[SearchHit], list[SearchHit]]:
    """Split passages into those to keep and those an injection rule matches, each in order."""
    kept: list[SearchHit] = []
    dropped: list[SearchHit] = []
    for hit in hits:
        (dropped if detect(hit.text) is not None else kept).append(hit)
    return kept, dropped

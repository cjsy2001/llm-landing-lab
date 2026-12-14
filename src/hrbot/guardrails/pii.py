"""PII redaction for everything that is logged, traced or kept in memory (plan.md § Guardrails).

Four patterns, each replaced by a fixed placeholder: email addresses, card-like numbers,
national-ID-like numbers and phone numbers. They are patterns, not validators: a number that
merely looks like a card number is redacted too, and a personal detail written in words is not
found. Dates, times, amounts and hexadecimal ids are left alone (digits that touch a letter, or
that do not have the grouping of a card, an ID or a phone number, do not match).
"""

import re

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
# 13 to 19 digits in groups of four (the last group 1 to 7), or the 4-6-5 grouping.
_CARD = re.compile(
    r"(?<![\w-])(?:\d{4}[ -]?\d{4}[ -]?\d{4}[ -]?\d{1,7}|\d{4}[ -]?\d{6}[ -]?\d{5})(?![\w-])"
)
_NATIONAL_ID = re.compile(r"(?<![\w-])\d{3}-\d{2}-\d{4}(?![\w-])")
_PHONE = re.compile(
    r"(?<![\w.+-])(?:\+\d{1,3}[ .-]?)?(?:\(\d{2,4}\)[ .-]?|\d{2,4}[ .-])"
    r"\d{3,4}[ .-]\d{3,4}(?![\w-])"
)

# Order matters: a card or an ID must not be read as a phone number first.
_PATTERNS = (
    (_EMAIL, "[EMAIL]"),
    (_CARD, "[CARD]"),
    (_NATIONAL_ID, "[ID]"),
    (_PHONE, "[PHONE]"),
)


def redact(text: str) -> str:
    """`text` with email addresses, card-like, ID-like and phone numbers replaced."""
    for pattern, placeholder in _PATTERNS:
        text = pattern.sub(placeholder, text)
    return text

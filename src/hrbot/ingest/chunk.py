"""Heading-aware chunking (plan.md § Ingest).

A document is cut at its Markdown headings. A section longer than `MAX_CHARS` is cut again into
pieces of at most `MAX_CHARS` characters, each starting with the last `OVERLAP` characters of
the piece before it. Sections do not overlap each other.
"""

import re

from hrbot.index.store import ChunkRecord, chunk_id

MAX_CHARS = 3200  # about 800 tokens at 4 characters per token
OVERLAP = 100

_HEADING = re.compile(r"^#{1,6}[ \t]+\S")
_FENCE = re.compile(r"^\s*(```|~~~)")


def chunk_text(text: str, max_chars: int = MAX_CHARS, overlap: int = OVERLAP) -> list[str]:
    """The chunks of `text`, in document order. Blank text has none."""
    if max_chars <= 0 or not 0 <= overlap < max_chars:
        raise ValueError(
            f"overlap must be at least 0 and below max_chars (got max_chars={max_chars}, "
            f"overlap={overlap})"
        )
    chunks: list[str] = []
    for section in _sections(text):
        chunks.extend(_split(section, max_chars, overlap))
    return chunks


def chunk_document(
    document_id: str, text: str, max_chars: int = MAX_CHARS, overlap: int = OVERLAP
) -> list[ChunkRecord]:
    """The chunks of a document as records, keyed by `chunk_id(document_id, ordinal, text)`."""
    return [
        ChunkRecord(
            id=chunk_id(document_id, ordinal, piece),
            document_id=document_id,
            ordinal=ordinal,
            text=piece,
        )
        for ordinal, piece in enumerate(chunk_text(text, max_chars, overlap))
    ]


def _sections(text: str) -> list[str]:
    """`text` cut in front of each heading, stripped; blank sections are dropped.

    A heading with nothing under it (a document title followed by a sub-heading) stays with the
    section below it, so no chunk is a bare title. A `#` line inside a code fence is not a heading.
    """
    sections: list[str] = []
    current: list[str] = []
    has_body = False
    in_fence = False
    for line in text.splitlines():
        if _FENCE.match(line):
            in_fence = not in_fence
        is_heading = not in_fence and _HEADING.match(line) is not None
        if is_heading and has_body:
            sections.append("\n".join(current))
            current, has_body = [], False
        current.append(line)
        if not is_heading and line.strip():
            has_body = True
    sections.append("\n".join(current))
    return [section for section in (s.strip() for s in sections) if section]


def _split(section: str, max_chars: int, overlap: int) -> list[str]:
    """`section` as pieces of at most `max_chars`, each repeating the previous `overlap` characters.

    A piece ends in front of the last gap between words that fits; text with no such gap is cut
    at the limit.
    """
    pieces: list[str] = []
    start = 0
    while len(section) - start > max_chars:
        cut = start + max_chars
        # Lowest end that still moves the next piece forward by at least one character.
        for index in range(cut, start + overlap, -1):
            if section[index].isspace() and not section[index - 1].isspace():
                cut = index
                break
        pieces.append(section[start:cut])
        start = cut - overlap
    pieces.append(section[start:])
    return pieces

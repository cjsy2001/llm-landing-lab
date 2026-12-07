"""Read a corpus file: Markdown with an optional front-matter title, or PDF text (pypdf)."""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pypdf import PdfReader

from hrbot.index.store import DocumentRecord

DocumentType = Literal["md", "pdf"]

SUFFIXES: dict[str, DocumentType] = {".md": "md", ".pdf": "pdf"}

_FRONT_MATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)
_TITLE = re.compile(r"^title:[ \t]*(.+?)[ \t]*$", re.MULTILINE)
_H1 = re.compile(r"^#[ \t]+(.+?)[ \t]*$", re.MULTILINE)


@dataclass(frozen=True)
class ParsedDocument:
    """A corpus file: its index record and the text to chunk."""

    record: DocumentRecord
    text: str


def parse_document(path: Path, root: Path) -> ParsedDocument:
    """Parse `path`, a file below `root`. The document id is its POSIX path relative to `root`."""
    kind = SUFFIXES.get(path.suffix.lower())
    if kind is None:
        raise ValueError(f"{path} is neither Markdown nor PDF")
    data = path.read_bytes()
    title, text = _markdown(data) if kind == "md" else _pdf(path)
    record = DocumentRecord(
        id=path.relative_to(root).as_posix(),
        source_path=path.as_posix(),
        content_hash=hashlib.sha256(data).hexdigest(),
        title=title or path.stem,
        type=kind,
    )
    return ParsedDocument(record=record, text=text)


def _markdown(data: bytes) -> tuple[str, str]:
    """(title, body). The title is the front matter's `title:`, else the first `# ` heading.

    The front matter is not part of the body, so it is never indexed.
    """
    text = data.decode("utf-8-sig")
    title = ""
    front = _FRONT_MATTER.match(text)
    if front:
        found = _TITLE.search(front.group(1))
        if found:
            title = found.group(1).strip("\"'")
        text = text[front.end() :]
    if not title:
        heading = _H1.search(text)
        title = heading.group(1) if heading else ""
    return title, text


def _pdf(path: Path) -> tuple[str, str]:
    """(title, text). The title is the PDF's metadata title, else the first line of its text."""
    reader = PdfReader(path)
    pages = [page.extract_text().strip() for page in reader.pages]
    text = "\n\n".join(page for page in pages if page)
    metadata = reader.metadata  # None when the file has no document information
    title = (metadata.title or "").strip() if metadata else ""
    if not title:
        title = next((line.strip() for line in text.splitlines() if line.strip()), "")
    return title, text

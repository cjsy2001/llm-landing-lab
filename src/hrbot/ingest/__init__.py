"""Corpus ingest: parse, chunk, embed and upsert into the index (FR-001, FR-002)."""

from hrbot.ingest.chunk import MAX_CHARS, OVERLAP, chunk_document, chunk_text
from hrbot.ingest.parse import ParsedDocument, parse_document
from hrbot.ingest.pipeline import IngestResult, corpus_files, ingest

__all__ = [
    "MAX_CHARS",
    "OVERLAP",
    "IngestResult",
    "ParsedDocument",
    "chunk_document",
    "chunk_text",
    "corpus_files",
    "ingest",
    "parse_document",
]

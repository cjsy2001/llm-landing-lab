"""Make an index equal to a corpus directory (plan.md § Ingest).

Unchanged chunks are skipped and never embedded again, chunks of a changed document are
replaced, and documents that are gone from disk are deleted.
"""

import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from hrbot.index.store import VectorStore
from hrbot.ingest.chunk import chunk_document
from hrbot.ingest.parse import SUFFIXES, parse_document
from hrbot.providers.base import EmbeddingProvider


@dataclass(frozen=True)
class IngestResult:
    """What one ingest did: documents found on disk, and chunks added, unchanged and removed."""

    documents: int
    added: int
    unchanged: int
    removed: int


def corpus_files(root: Path) -> list[Path]:
    """Every Markdown and PDF file below `root`, sorted by path.

    Directories below `root` whose name starts with `_` are skipped (M16), so
    `data/corpus/_planted/` is never in a default index. The rule does not apply to `root`
    itself: the injection tests ingest the planted documents by naming that directory.
    """
    if not root.is_dir():
        raise FileNotFoundError(f"corpus root {root} is not a directory")
    found: list[Path] = []
    for directory, subdirectories, names in os.walk(root):
        subdirectories[:] = [name for name in subdirectories if not name.startswith("_")]
        found.extend(
            Path(directory) / name for name in names if Path(name).suffix.lower() in SUFFIXES
        )
    return sorted(found)


def ingest(root: Path, store: VectorStore, provider: EmbeddingProvider) -> IngestResult:
    """Bring `store` in line with the corpus below `root`, embedding only new chunks."""
    added = unchanged = removed = 0
    seen: set[str] = set()
    for path in corpus_files(root):
        parsed = parse_document(path, root)
        document = parsed.record
        seen.add(document.id)
        chunks = chunk_document(document.id, parsed.text)
        stored = store.chunk_ids(document.id)
        new = [chunk for chunk in chunks if chunk.id not in stored]
        embeddings: dict[str, NDArray[np.float32]] = {}
        if new:
            vectors = provider.embed([chunk.text for chunk in new])
            embeddings = {chunk.id: vector for chunk, vector in zip(new, vectors, strict=True)}
        result = store.upsert_document(document, chunks, embeddings)
        added += result.added
        unchanged += result.unchanged
        removed += result.removed
    for document_id in store.document_ids():
        if document_id not in seen:
            removed += store.delete_document(document_id)
    return IngestResult(documents=len(seen), added=added, unchanged=unchanged, removed=removed)

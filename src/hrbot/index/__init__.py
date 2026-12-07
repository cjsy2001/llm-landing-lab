"""The embedded vector index (research.md R-03)."""

from hrbot.index.store import (
    ChunkRecord,
    DocumentRecord,
    ProviderMismatchError,
    SearchHit,
    SqliteVectorStore,
    UpsertResult,
    VectorStore,
    chunk_id,
)

__all__ = [
    "ChunkRecord",
    "DocumentRecord",
    "ProviderMismatchError",
    "SearchHit",
    "SqliteVectorStore",
    "UpsertResult",
    "VectorStore",
    "chunk_id",
]

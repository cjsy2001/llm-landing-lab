"""The vector index: one SQLite file per embedding provider, searched by exact cosine in numpy.

The schema is the one in data-model.md. A file records which provider, model and dimension
built it and refuses to be opened with another, so stub vectors are never compared with Azure
vectors.
"""

import hashlib
import sqlite3
import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from types import TracebackType
from typing import Literal, Protocol, Self, runtime_checkable

import numpy as np
from numpy.typing import NDArray

SCHEMA_VERSION = "1"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS documents (
  id           TEXT PRIMARY KEY,
  source_path  TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  title        TEXT NOT NULL,
  type         TEXT NOT NULL CHECK (type IN ('md','pdf')),
  ingested_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chunks (
  id           TEXT PRIMARY KEY,
  document_id  TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  ordinal      INTEGER NOT NULL,
  text         TEXT NOT NULL,
  embedding    BLOB NOT NULL,
  UNIQUE (document_id, ordinal)
);
"""


class ProviderMismatchError(RuntimeError):
    """The index was built by another embedding provider, model or dimension."""


@dataclass(frozen=True)
class DocumentRecord:
    """A source document. `id` is its path relative to the corpus root."""

    id: str
    source_path: str
    content_hash: str
    title: str
    type: Literal["md", "pdf"]
    ingested_at: str | None = None  # set by the store on write


@dataclass(frozen=True)
class ChunkRecord:
    """A chunk of a document. `id` is `chunk_id(document_id, ordinal, text)`."""

    id: str
    document_id: str
    ordinal: int
    text: str


@dataclass(frozen=True)
class UpsertResult:
    """What one `upsert_document` call did, in chunks."""

    added: int
    unchanged: int
    removed: int


@dataclass(frozen=True)
class SearchHit:
    """A chunk and its cosine similarity to the query."""

    chunk_id: str
    document_id: str
    ordinal: int
    text: str
    score: float


def chunk_id(document_id: str, ordinal: int, text: str) -> str:
    """sha256(document_id || '\\n' || ordinal || '\\n' || text): the idempotency key."""
    return hashlib.sha256(f"{document_id}\n{ordinal}\n{text}".encode()).hexdigest()


@runtime_checkable
class VectorStore(Protocol):
    """What ingest and retrieval need from an index."""

    def upsert_document(
        self,
        document: DocumentRecord,
        chunks: Sequence[ChunkRecord],
        embeddings: Mapping[str, NDArray[np.float32]],
    ) -> UpsertResult: ...

    def delete_document(self, document_id: str) -> int: ...

    def document_ids(self) -> list[str]: ...

    def get_document(self, document_id: str) -> DocumentRecord | None: ...

    def chunk_ids(self, document_id: str) -> set[str]: ...

    def count_chunks(self) -> int: ...

    def search(self, query: NDArray[np.float32], k: int) -> list[SearchHit]: ...

    def corpus_hash(self) -> str: ...

    def centroid(self) -> NDArray[np.float32]: ...

    def meta(self) -> dict[str, str]: ...

    def close(self) -> None: ...


class SqliteVectorStore:
    """`VectorStore` over one SQLite file.

    Vectors are float32 little-endian blobs. Search loads them once into a matrix and keeps it
    until the next write. `read_only=True` opens an existing file without creating or changing
    anything, which is how the API reads the index baked into the image.
    """

    def __init__(
        self,
        path: Path | str,
        *,
        provider_id: str,
        model_id: str,
        dimension: int,
        read_only: bool = False,
    ) -> None:
        self.path = Path(path)
        self.provider_id = provider_id
        self.model_id = model_id
        self.dimension = dimension
        self.read_only = read_only
        self._lock = threading.RLock()
        self._cache: tuple[list[tuple[str, str, int, str]], NDArray[np.float32]] | None = None

        if read_only:
            if not self.path.is_file():
                raise FileNotFoundError(f"no index at {self.path}; run `hrbot ingest` first")
            uri = f"{self.path.resolve().as_uri()}?mode=ro"
            self._db = sqlite3.connect(uri, uri=True, check_same_thread=False)
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.execute("PRAGMA foreign_keys = ON")
        try:
            if not read_only:
                self._create()
            self._check_provider()
        except Exception:
            self._db.close()
            raise

    # --- setup ---------------------------------------------------------------------------

    def _create(self) -> None:
        with self._db:
            self._db.executescript(_SCHEMA)
            initial = {
                "schema_version": SCHEMA_VERSION,
                "embedding_provider": self.provider_id,
                "embedding_model": self.model_id,
                "embedding_dim": str(self.dimension),
                "corpus_hash": hashlib.sha256(b"").hexdigest(),
                "built_at": _now(),
            }
            self._db.executemany(
                "INSERT OR IGNORE INTO meta (key, value) VALUES (?, ?)", list(initial.items())
            )

    def _check_provider(self) -> None:
        stored = self.meta()
        expected = {
            "embedding_provider": ("provider", self.provider_id),
            "embedding_model": ("model", self.model_id),
            "embedding_dim": ("dimension", str(self.dimension)),
        }
        for key, (label, wanted) in expected.items():
            found = stored.get(key)
            if found != wanted:
                raise ProviderMismatchError(
                    f"{self.path} was built with embedding {label} {found!r}, "
                    f"not {wanted!r}; each provider has its own index file"
                )

    # --- writes --------------------------------------------------------------------------

    def upsert_document(
        self,
        document: DocumentRecord,
        chunks: Sequence[ChunkRecord],
        embeddings: Mapping[str, NDArray[np.float32]],
    ) -> UpsertResult:
        """Make the stored chunks of `document` equal to `chunks`.

        A chunk whose id is already stored is left alone and needs no vector. A new chunk needs
        its vector in `embeddings`. Stored chunks that are not in `chunks` are removed. Nothing
        is written when a check fails.
        """
        for chunk in chunks:
            if chunk.document_id != document.id:
                raise ValueError(
                    f"chunk {chunk.id} belongs to document {chunk.document_id!r}, "
                    f"not {document.id!r}"
                )
        wanted = {chunk.id for chunk in chunks}
        with self._lock:
            stored = self.chunk_ids(document.id)
            new = [chunk for chunk in chunks if chunk.id not in stored]
            rows = []
            for chunk in new:
                vector = embeddings.get(chunk.id)
                if vector is None:
                    raise ValueError(f"no embedding for new chunk {chunk.id} of {document.id!r}")
                rows.append(
                    (chunk.id, chunk.document_id, chunk.ordinal, chunk.text, self._blob(vector))
                )
            removed = sorted(stored - wanted)
            with self._db:
                self._db.execute(
                    "INSERT INTO documents"
                    " (id, source_path, content_hash, title, type, ingested_at)"
                    " VALUES (?, ?, ?, ?, ?, ?)"
                    " ON CONFLICT(id) DO UPDATE SET source_path = excluded.source_path,"
                    " content_hash = excluded.content_hash, title = excluded.title,"
                    " type = excluded.type, ingested_at = excluded.ingested_at",
                    (
                        document.id,
                        document.source_path,
                        document.content_hash,
                        document.title,
                        document.type,
                        _now(),
                    ),
                )
                # Removals first: a changed chunk frees its (document_id, ordinal) slot.
                self._db.executemany("DELETE FROM chunks WHERE id = ?", [(i,) for i in removed])
                self._db.executemany(
                    "INSERT INTO chunks (id, document_id, ordinal, text, embedding)"
                    " VALUES (?, ?, ?, ?, ?)",
                    rows,
                )
                self._after_write()
            return UpsertResult(
                added=len(new), unchanged=len(wanted & stored), removed=len(removed)
            )

    def delete_document(self, document_id: str) -> int:
        """Remove a document and its chunks. Returns how many chunks went with it."""
        with self._lock:
            count = len(self.chunk_ids(document_id))
            with self._db:
                self._db.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
                self._db.execute("DELETE FROM documents WHERE id = ?", (document_id,))
                self._after_write()
            return count

    def _after_write(self) -> None:
        self._cache = None
        self._db.executemany(
            "INSERT INTO meta (key, value) VALUES (?, ?)"
            " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            [("corpus_hash", self.corpus_hash()), ("built_at", _now())],
        )

    def _blob(self, vector: NDArray[np.float32]) -> bytes:
        array = np.asarray(vector, dtype="<f4")
        if array.shape != (self.dimension,):
            raise ValueError(
                f"embedding has shape {array.shape}, expected dimension {self.dimension}"
            )
        return array.tobytes()

    # --- reads ---------------------------------------------------------------------------

    def document_ids(self) -> list[str]:
        with self._lock:
            return [row[0] for row in self._db.execute("SELECT id FROM documents ORDER BY id")]

    def get_document(self, document_id: str) -> DocumentRecord | None:
        with self._lock:
            row = self._db.execute(
                "SELECT id, source_path, content_hash, title, type, ingested_at"
                " FROM documents WHERE id = ?",
                (document_id,),
            ).fetchone()
        return DocumentRecord(*row) if row else None

    def chunk_ids(self, document_id: str) -> set[str]:
        with self._lock:
            rows = self._db.execute("SELECT id FROM chunks WHERE document_id = ?", (document_id,))
            return {row[0] for row in rows}

    def count_chunks(self) -> int:
        with self._lock:
            return int(self._db.execute("SELECT count(*) FROM chunks").fetchone()[0])

    def corpus_hash(self) -> str:
        """sha256 over the sorted chunk ids, joined by newlines."""
        with self._lock:
            ids = [row[0] for row in self._db.execute("SELECT id FROM chunks ORDER BY id")]
        return hashlib.sha256("\n".join(ids).encode()).hexdigest()

    def meta(self) -> dict[str, str]:
        with self._lock:
            try:
                return dict(self._db.execute("SELECT key, value FROM meta"))
            except sqlite3.OperationalError:  # not an index file: no meta table
                return {}

    def search(self, query: NDArray[np.float32], k: int) -> list[SearchHit]:
        """The `k` chunks closest to `query` by cosine similarity, best first.

        Equal scores are ordered by document id, then ordinal.
        """
        vector = np.asarray(query, dtype=np.float32)
        if vector.shape != (self.dimension,):
            raise ValueError(f"query has shape {vector.shape}, expected dimension {self.dimension}")
        rows, matrix = self._load()
        if not rows or k <= 0:
            return []
        norm = float(np.linalg.norm(vector))
        unit = vector / norm if norm > 0.0 else vector
        scores = np.clip(matrix @ unit, -1.0, 1.0)
        order = np.argsort(-scores, kind="stable")[:k]
        return [
            SearchHit(
                chunk_id=rows[i][0],
                document_id=rows[i][1],
                ordinal=rows[i][2],
                text=rows[i][3],
                score=float(scores[i]) + 0.0,  # + 0.0 turns -0.0 into 0.0
            )
            for i in order
        ]

    def centroid(self) -> NDArray[np.float32]:
        """The L2-normalized mean of the chunk vectors (the HR-domain gate's reference point).

        Computed from the matrix that search already holds, so it costs one pass after the index
        is loaded. An empty index has the zero vector.
        """
        _, matrix = self._load()
        if matrix.shape[0] == 0:
            return np.zeros(self.dimension, dtype=np.float32)
        mean = matrix.mean(axis=0, dtype=np.float64)
        norm = float(np.linalg.norm(mean))
        if norm > 0.0:
            mean = mean / norm
        return np.asarray(mean, dtype=np.float32)

    def _load(self) -> tuple[list[tuple[str, str, int, str]], NDArray[np.float32]]:
        """All chunks in (document id, ordinal) order with their unit vectors, cached."""
        with self._lock:
            if self._cache is None:
                found = self._db.execute(
                    "SELECT id, document_id, ordinal, text, embedding FROM chunks"
                    " ORDER BY document_id, ordinal"
                ).fetchall()
                rows = [(row[0], row[1], int(row[2]), row[3]) for row in found]
                matrix = np.zeros((len(found), self.dimension), dtype=np.float32)
                for n, row in enumerate(found):
                    matrix[n] = np.frombuffer(row[4], dtype="<f4")
                norms = np.linalg.norm(matrix, axis=1, keepdims=True)
                np.divide(matrix, norms, out=matrix, where=norms > 0.0)
                self._cache = (rows, matrix)
            return self._cache

    # --- lifecycle -----------------------------------------------------------------------

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

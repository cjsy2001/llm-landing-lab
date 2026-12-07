"""SqliteVectorStore: schema of data-model.md, upsert/skip/delete, exact cosine search."""

import hashlib
import sqlite3
from pathlib import Path

import numpy as np
import pytest

from hrbot.index.store import (
    ChunkRecord,
    DocumentRecord,
    ProviderMismatchError,
    SqliteVectorStore,
    VectorStore,
    chunk_id,
)

DIM = 4


def open_store(path: Path, **overrides: object) -> SqliteVectorStore:
    args: dict[str, object] = {"provider_id": "stub", "model_id": "stub-hash", "dimension": DIM}
    args.update(overrides)
    return SqliteVectorStore(path, **args)  # type: ignore[arg-type]


def doc(doc_id: str = "leave/parental.md", content: str = "v1") -> DocumentRecord:
    return DocumentRecord(
        id=doc_id,
        source_path=f"data/corpus/{doc_id}",
        content_hash=hashlib.sha256(content.encode()).hexdigest(),
        title="Parental leave",
        type="md",
    )


def chunks(doc_id: str, *texts: str) -> list[ChunkRecord]:
    return [
        ChunkRecord(id=chunk_id(doc_id, n, text), document_id=doc_id, ordinal=n, text=text)
        for n, text in enumerate(texts)
    ]


def vectors(items: list[ChunkRecord], *rows: list[float]) -> dict[str, np.ndarray]:
    return {c.id: np.array(row, dtype=np.float32) for c, row in zip(items, rows, strict=True)}


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "index" / "hr-stub.sqlite"


@pytest.fixture
def store(path: Path) -> SqliteVectorStore:
    return open_store(path)


# --- ids -------------------------------------------------------------------------------------


def test_chunk_id_formula() -> None:
    expected = hashlib.sha256(b"leave/parental.md\n3\nsome text").hexdigest()
    assert chunk_id("leave/parental.md", 3, "some text") == expected


def test_identical_chunks_in_one_document_get_different_ids() -> None:
    assert chunk_id("a.md", 0, "same") != chunk_id("a.md", 1, "same")
    assert chunk_id("a.md", 0, "same") != chunk_id("b.md", 0, "same")


# --- schema and meta -------------------------------------------------------------------------


def test_store_implements_the_protocol(store: SqliteVectorStore) -> None:
    assert isinstance(store, VectorStore)


def test_new_store_creates_the_file_and_schema(store: SqliteVectorStore, path: Path) -> None:
    assert path.is_file()
    store.close()
    con = sqlite3.connect(path)
    tables = {row[0] for row in con.execute("select name from sqlite_master where type='table'")}
    assert {"meta", "documents", "chunks"} <= tables
    columns = [row[1] for row in con.execute("pragma table_info(chunks)")]
    assert columns == ["id", "document_id", "ordinal", "text", "embedding"]
    columns = [row[1] for row in con.execute("pragma table_info(documents)")]
    assert columns == ["id", "source_path", "content_hash", "title", "type", "ingested_at"]
    con.close()


def test_meta_records_provider_model_and_dimension(store: SqliteVectorStore) -> None:
    meta = store.meta()
    assert meta["embedding_provider"] == "stub"
    assert meta["embedding_model"] == "stub-hash"
    assert meta["embedding_dim"] == str(DIM)
    assert {"schema_version", "corpus_hash", "built_at"} <= set(meta)


def test_reopening_with_the_same_provider_keeps_the_data(path: Path) -> None:
    first = open_store(path)
    items = chunks("a.md", "one")
    first.upsert_document(doc("a.md"), items, vectors(items, [1, 0, 0, 0]))
    first.close()
    second = open_store(path)
    assert second.count_chunks() == 1
    assert second.document_ids() == ["a.md"]


def test_provider_id_mismatch_raises(path: Path) -> None:
    open_store(path).close()
    with pytest.raises(ProviderMismatchError, match="stub"):
        open_store(path, provider_id="azure")


def test_dimension_mismatch_raises(path: Path) -> None:
    open_store(path).close()
    with pytest.raises(ProviderMismatchError, match="dimension"):
        open_store(path, dimension=DIM + 1)


def test_model_mismatch_raises(path: Path) -> None:
    open_store(path).close()
    with pytest.raises(ProviderMismatchError, match="model"):
        open_store(path, model_id="another-model")


def test_read_only_store_refuses_a_missing_file(path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        open_store(path, read_only=True)
    assert not path.exists()


def test_read_only_store_reads_and_refuses_writes(path: Path) -> None:
    writer = open_store(path)
    items = chunks("a.md", "one")
    writer.upsert_document(doc("a.md"), items, vectors(items, [1, 0, 0, 0]))
    writer.close()
    reader = open_store(path, read_only=True)
    assert reader.count_chunks() == 1
    assert reader.search(np.array([1, 0, 0, 0], dtype=np.float32), k=1)[0].chunk_id == items[0].id
    with pytest.raises(sqlite3.OperationalError):
        reader.delete_document("a.md")


# --- upsert ----------------------------------------------------------------------------------


def test_upsert_adds_document_and_chunks(store: SqliteVectorStore) -> None:
    items = chunks("leave/parental.md", "one", "two")
    result = store.upsert_document(doc(), items, vectors(items, [1, 0, 0, 0], [0, 1, 0, 0]))
    assert (result.added, result.unchanged, result.removed) == (2, 0, 0)
    assert store.count_chunks() == 2
    assert store.document_ids() == ["leave/parental.md"]
    stored = store.get_document("leave/parental.md")
    assert stored is not None
    assert stored.title == "Parental leave"
    assert stored.type == "md"
    assert stored.content_hash == doc().content_hash
    assert store.chunk_ids("leave/parental.md") == {c.id for c in items}


def test_upsert_of_unchanged_chunks_is_skipped_without_embeddings(store: SqliteVectorStore) -> None:
    items = chunks("leave/parental.md", "one", "two")
    store.upsert_document(doc(), items, vectors(items, [1, 0, 0, 0], [0, 1, 0, 0]))
    # No vector is needed for a chunk that is already stored: ingest never re-embeds it.
    result = store.upsert_document(doc(), items, {})
    assert (result.added, result.unchanged, result.removed) == (0, 2, 0)
    assert store.count_chunks() == 2


def test_upsert_of_a_changed_document_replaces_its_chunks(store: SqliteVectorStore) -> None:
    old = chunks("leave/parental.md", "one", "two", "three")
    store.upsert_document(doc(), old, vectors(old, [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]))
    new = chunks("leave/parental.md", "one", "two changed")
    result = store.upsert_document(
        doc(content="v2"), new, vectors(new[1:], [0, 0, 0, 1])
    )
    assert (result.added, result.unchanged, result.removed) == (1, 1, 2)
    assert store.chunk_ids("leave/parental.md") == {c.id for c in new}
    stored = store.get_document("leave/parental.md")
    assert stored is not None
    assert stored.content_hash == doc(content="v2").content_hash


def test_upsert_without_a_vector_for_a_new_chunk_fails_and_writes_nothing(
    store: SqliteVectorStore,
) -> None:
    items = chunks("a.md", "one", "two")
    with pytest.raises(ValueError, match="embedding"):
        store.upsert_document(doc("a.md"), items, vectors(items[:1], [1, 0, 0, 0]))
    assert store.count_chunks() == 0
    assert store.document_ids() == []


def test_upsert_with_a_wrong_dimension_fails(store: SqliteVectorStore) -> None:
    items = chunks("a.md", "one")
    with pytest.raises(ValueError, match="dimension"):
        store.upsert_document(doc("a.md"), items, {items[0].id: np.ones(DIM + 1, np.float32)})
    assert store.count_chunks() == 0


def test_upsert_rejects_a_chunk_of_another_document(store: SqliteVectorStore) -> None:
    items = chunks("b.md", "one")
    with pytest.raises(ValueError, match="document"):
        store.upsert_document(doc("a.md"), items, vectors(items, [1, 0, 0, 0]))


def test_embeddings_are_stored_as_float32_little_endian(
    store: SqliteVectorStore, path: Path
) -> None:
    items = chunks("a.md", "one")
    store.upsert_document(doc("a.md"), items, vectors(items, [0.5, -1.5, 2.0, 0.0]))
    store.close()
    con = sqlite3.connect(path)
    (blob,) = con.execute("select embedding from chunks").fetchone()
    con.close()
    assert len(blob) == DIM * 4
    assert np.frombuffer(blob, dtype="<f4").tolist() == [0.5, -1.5, 2.0, 0.0]


# --- delete ----------------------------------------------------------------------------------


def test_delete_document_removes_its_chunks_only(store: SqliteVectorStore) -> None:
    a = chunks("a.md", "one", "two")
    b = chunks("b.md", "three")
    store.upsert_document(doc("a.md"), a, vectors(a, [1, 0, 0, 0], [0, 1, 0, 0]))
    store.upsert_document(doc("b.md"), b, vectors(b, [0, 0, 1, 0]))
    assert store.delete_document("a.md") == 2
    assert store.document_ids() == ["b.md"]
    assert store.count_chunks() == 1
    assert store.get_document("a.md") is None
    hits = store.search(np.array([1, 0, 0, 0], dtype=np.float32), k=5)
    assert [hit.document_id for hit in hits] == ["b.md"]


def test_delete_of_an_unknown_document_is_a_no_op(store: SqliteVectorStore) -> None:
    assert store.delete_document("missing.md") == 0


# --- search ----------------------------------------------------------------------------------


def fill(store: SqliteVectorStore) -> list[ChunkRecord]:
    a = chunks("a.md", "east", "north")
    b = chunks("b.md", "north-east")
    store.upsert_document(doc("a.md"), a, vectors(a, [2, 0, 0, 0], [0, 3, 0, 0]))
    store.upsert_document(doc("b.md"), b, vectors(b, [1, 1, 0, 0]))
    return a + b


def test_search_orders_by_cosine_similarity(store: SqliteVectorStore) -> None:
    east, north, north_east = fill(store)
    hits = store.search(np.array([10, 0, 0, 0], dtype=np.float32), k=3)
    assert [hit.chunk_id for hit in hits] == [east.id, north_east.id, north.id]
    # Cosine, not dot product: vector length does not matter.
    assert [hit.score for hit in hits] == pytest.approx([1.0, 2**-0.5, 0.0], abs=1e-6)
    assert hits[0].text == "east"
    assert hits[0].document_id == "a.md"
    assert hits[0].ordinal == 0


def test_search_respects_k(store: SqliteVectorStore) -> None:
    fill(store)
    assert len(store.search(np.array([1, 1, 0, 0], dtype=np.float32), k=2)) == 2
    assert len(store.search(np.array([1, 1, 0, 0], dtype=np.float32), k=10)) == 3


def test_search_on_an_empty_store_returns_nothing(store: SqliteVectorStore) -> None:
    assert store.search(np.array([1, 0, 0, 0], dtype=np.float32), k=5) == []


def test_search_with_a_zero_query_scores_zero(store: SqliteVectorStore) -> None:
    fill(store)
    hits = store.search(np.zeros(DIM, dtype=np.float32), k=3)
    assert [hit.score for hit in hits] == [0.0, 0.0, 0.0]


def test_search_ties_are_ordered_deterministically(store: SqliteVectorStore) -> None:
    items = chunks("a.md", "x", "y", "z")
    store.upsert_document(
        doc("a.md"), items, vectors(items, [1, 0, 0, 0], [1, 0, 0, 0], [1, 0, 0, 0])
    )
    hits = store.search(np.array([1, 0, 0, 0], dtype=np.float32), k=3)
    assert [hit.ordinal for hit in hits] == [0, 1, 2]


def test_search_with_a_wrong_dimension_fails(store: SqliteVectorStore) -> None:
    fill(store)
    with pytest.raises(ValueError, match="dimension"):
        store.search(np.ones(DIM + 1, dtype=np.float32), k=1)


def test_search_sees_writes_made_after_the_first_search(store: SqliteVectorStore) -> None:
    fill(store)
    query = np.array([0, 0, 1, 0], dtype=np.float32)
    assert store.search(query, k=1)[0].score == pytest.approx(0.0)
    c = chunks("c.md", "up")
    store.upsert_document(doc("c.md"), c, vectors(c, [0, 0, 1, 0]))
    assert store.search(query, k=1)[0].chunk_id == c[0].id


# --- corpus hash -----------------------------------------------------------------------------


def test_corpus_hash_is_sha256_of_the_sorted_chunk_ids(store: SqliteVectorStore) -> None:
    items = fill(store)
    expected = hashlib.sha256("\n".join(sorted(c.id for c in items)).encode()).hexdigest()
    assert store.corpus_hash() == expected
    assert store.meta()["corpus_hash"] == expected


def test_corpus_hash_changes_with_the_content(store: SqliteVectorStore) -> None:
    fill(store)
    before = store.corpus_hash()
    store.delete_document("b.md")
    assert store.corpus_hash() != before
    assert store.meta()["corpus_hash"] == store.corpus_hash()

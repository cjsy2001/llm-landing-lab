"""Retrieval for the RAG answer (plan.md § RAG): top-k by cosine, then the relevance threshold."""

from hrbot.index.store import SearchHit, VectorStore
from hrbot.providers.base import EmbeddingProvider

TOP_K = 5


def build_query(question: str, previous_question: str | None = None) -> str:
    """The text to embed: the question, with the previous user question appended if there is one."""
    if previous_question:
        return f"{question}\n{previous_question}"
    return question


def retrieve(
    question: str,
    *,
    store: VectorStore,
    provider: EmbeddingProvider,
    threshold: float,
    top_k: int = TOP_K,
    previous_question: str | None = None,
) -> list[SearchHit]:
    """Up to `top_k` chunks with `score >= threshold`, best first. One embedding call."""
    query = build_query(question, previous_question)
    vector = provider.embed([query])[0]
    hits = store.search(vector, top_k)
    return [
        hit for hit in sorted(hits, key=lambda h: h.score, reverse=True) if hit.score >= threshold
    ]

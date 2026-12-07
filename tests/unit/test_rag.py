"""RAG: retrieval with a relevance threshold, the answer prompt, citations and the IDK path."""

from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import pytest
from hrbot.memory.conversation import Turn
from hrbot.rag.answer import (
    IDK_ANSWER,
    AnswerResult,
    Citation,
    answer,
    build_messages,
    resolve_citations,
)
from hrbot.rag.retrieve import TOP_K, build_query, retrieve

from hrbot.config import Settings
from hrbot.index.store import SearchHit, SqliteVectorStore
from hrbot.ingest.pipeline import ingest
from hrbot.providers import stub as stub_module
from hrbot.providers.base import ChatResult, Embeddings, Message, ToolSpec, Usage
from hrbot.providers.stub import StubProvider

CANONICAL = "How many days of parental leave do I get?"
OFF_TOPIC = "What is the boiling point of tungsten?"

DOCS = {
    "leave/parental.md": """# Parental Leave Policy

## Who is eligible

An employee is eligible after 6 months of continuous service.

## How much leave you get

The primary caregiver receives 16 weeks of parental leave at full pay.

## Notice

Give notice at least 8 weeks before the expected date of birth.
""",
    "pay/expenses.md": """# Expense Policy

## Meals

Meals are reimbursed up to 40 dollars per day while travelling.

## Receipts

Keep every receipt for 90 days and attach it to the claim.
""",
    "it/vpn.md": """# VPN Access

## Setup

Install the VPN client and sign in with your work account.

## Problems

If the VPN drops, restart the client and contact the service desk.
""",
    "leave/vacation.md": """# Vacation Policy

## Accrual

Employees accrue 1.5 vacation days per month of service.

## Carryover

Up to 5 unused vacation days carry over into the next year.
""",
}


class RecordingEmbedder:
    """Wraps the stub and records every text it is asked to embed."""

    def __init__(self) -> None:
        self._inner = StubProvider()
        self.provider_id = self._inner.provider_id
        self.embedding_model = self._inner.embedding_model
        self.dimension = self._inner.dimension
        self.calls: list[list[str]] = []

    def embed(self, texts: Sequence[str]) -> Embeddings:
        self.calls.append(list(texts))
        return self._inner.embed(texts)


class FakeChat:
    """A chat provider that returns a fixed reply and records its calls."""

    chat_model = "fake-chat-1"

    def __init__(self, reply: str | None = "Sixteen weeks. [1]") -> None:
        self.reply = reply
        self.calls: list[dict[str, Any]] = []

    def complete(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] | None = None,
        temperature: float | None = None,
    ) -> ChatResult:
        self.calls.append(
            {"messages": [dict(m) for m in messages], "tools": tools, "temperature": temperature}
        )
        return ChatResult(
            content=self.reply,
            model=self.chat_model,
            usage=Usage(prompt_tokens=11, completion_tokens=3),
        )


class ForbiddenChat:
    """A chat provider that must never be called."""

    chat_model = "forbidden"

    def complete(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec] | None = None,
        temperature: float | None = None,
    ) -> ChatResult:
        raise AssertionError("the LLM must not be called without passages")


def hit(number: int, text: str, *, document_id: str | None = None) -> SearchHit:
    return SearchHit(
        chunk_id=f"chunk-{number}",
        document_id=document_id or f"docs/doc-{number}.md",
        ordinal=0,
        text=text,
        score=1.0 - number / 100,
    )


PASSAGES = [
    hit(1, "The primary caregiver receives 16 weeks of parental leave at full pay."),
    hit(2, "Meals are reimbursed up to 40 dollars per day while travelling."),
    hit(3, "Keep every receipt for 90 days and attach it to the claim."),
]


@pytest.fixture(scope="module")
def small_store(tmp_path_factory: pytest.TempPathFactory) -> Iterator[SqliteVectorStore]:
    root = tmp_path_factory.mktemp("small-corpus")
    for name, body in DOCS.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    provider = StubProvider()
    store = SqliteVectorStore(
        root.parent / "small-index.sqlite",
        provider_id=provider.provider_id,
        model_id=provider.embedding_model,
        dimension=provider.dimension,
    )
    ingest(root, store, provider)
    yield store
    store.close()


@pytest.fixture(scope="module")
def corpus_store(corpus_index: Path) -> Iterator[SqliteVectorStore]:
    provider = StubProvider()
    store = SqliteVectorStore(
        corpus_index,
        provider_id=provider.provider_id,
        model_id=provider.embedding_model,
        dimension=provider.dimension,
        read_only=True,
    )
    yield store
    store.close()


# --- build_query ------------------------------------------------------------------------


def test_top_k_is_five() -> None:
    assert TOP_K == 5


def test_build_query_is_the_question_alone() -> None:
    assert build_query("how much parental leave?") == "how much parental leave?"
    assert build_query("how much parental leave?", None) == "how much parental leave?"


def test_build_query_appends_the_previous_question() -> None:
    assert build_query("and for adoption?", "how much parental leave?") == (
        "and for adoption?\nhow much parental leave?"
    )


# --- retrieve ---------------------------------------------------------------------------

QUESTION = "How much parental leave does the primary caregiver receive?"


def test_retrieve_returns_best_first_and_at_most_top_k(small_store: SqliteVectorStore) -> None:
    hits = retrieve(QUESTION, store=small_store, provider=StubProvider(), threshold=-1.0)
    assert 0 < len(hits) <= TOP_K
    scores = [h.score for h in hits]
    assert scores == sorted(scores, reverse=True)
    assert hits[0].document_id == "leave/parental.md"


def test_retrieve_respects_top_k(small_store: SqliteVectorStore) -> None:
    hits = retrieve(QUESTION, store=small_store, provider=StubProvider(), threshold=-1.0, top_k=2)
    assert len(hits) == 2


def test_threshold_drops_weak_chunks(small_store: SqliteVectorStore) -> None:
    provider = StubProvider()
    everything = retrieve(QUESTION, store=small_store, provider=provider, threshold=-1.0)
    assert len(everything) >= 2
    assert everything[0].score > everything[-1].score
    cut = (everything[0].score + everything[-1].score) / 2

    kept = retrieve(QUESTION, store=small_store, provider=provider, threshold=cut)
    assert 0 < len(kept) < len(everything)
    assert all(h.score >= cut for h in kept)
    assert kept[0].chunk_id == everything[0].chunk_id


def test_a_high_threshold_returns_fewer_hits_than_zero(small_store: SqliteVectorStore) -> None:
    provider = StubProvider()
    loose = retrieve(QUESTION, store=small_store, provider=provider, threshold=0.0)
    strict = retrieve(QUESTION, store=small_store, provider=provider, threshold=0.99)
    assert len(loose) > len(strict)
    assert all(h.score >= 0.0 for h in loose)
    assert all(h.score >= 0.99 for h in strict)


def test_threshold_above_every_score_returns_nothing(small_store: SqliteVectorStore) -> None:
    assert retrieve(QUESTION, store=small_store, provider=StubProvider(), threshold=1.01) == []


def test_retrieve_embeds_one_text_per_call(small_store: SqliteVectorStore) -> None:
    recorder = RecordingEmbedder()
    retrieve(QUESTION, store=small_store, provider=recorder, threshold=0.0)
    assert recorder.calls == [[QUESTION]]


def test_previous_question_reaches_the_retrieval_query(small_store: SqliteVectorStore) -> None:
    recorder = RecordingEmbedder()
    previous = "What is the VPN setup?"
    retrieve(
        "and the notice period?",
        store=small_store,
        provider=recorder,
        threshold=0.0,
        previous_question=previous,
    )
    assert len(recorder.calls) == 1
    assert len(recorder.calls[0]) == 1
    text = recorder.calls[0][0]
    assert "and the notice period?" in text
    assert previous in text
    assert text == build_query("and the notice period?", previous)


def test_without_a_previous_question_only_the_question_is_embedded(
    small_store: SqliteVectorStore,
) -> None:
    recorder = RecordingEmbedder()
    retrieve("and the notice period?", store=small_store, provider=recorder, threshold=0.0)
    assert recorder.calls == [["and the notice period?"]]


# --- anchors (plan.md § RAG), end to end on the real corpus -----------------------------


def run(question: str, store: SqliteVectorStore) -> tuple[list[SearchHit], AnswerResult]:
    settings = Settings()
    provider = StubProvider()
    hits = retrieve(
        question, store=store, provider=provider, threshold=settings.relevance_threshold
    )
    result = answer(question, hits, provider, temperature=settings.chat_temperature)
    return hits, result


def test_anchor_canonical_question_keeps_a_citation(corpus_store: SqliteVectorStore) -> None:
    hits, result = run(CANONICAL, corpus_store)
    assert result.text != IDK_ANSWER
    assert result.llm_called is True
    assert len(result.citations) >= 1
    by_chunk = {h.chunk_id: h for h in hits}
    for citation in result.citations:
        assert citation.chunk_id in by_chunk
        assert citation.document_id == by_chunk[citation.chunk_id].document_id


def test_anchor_off_topic_question_is_idk_without_citations(
    corpus_store: SqliteVectorStore,
) -> None:
    _, result = run(OFF_TOPIC, corpus_store)
    assert result.text == IDK_ANSWER
    assert result.citations == ()


# --- answer: no passages ----------------------------------------------------------------


def test_idk_answer_is_the_stub_idk_text() -> None:
    assert IDK_ANSWER == stub_module.IDK_ANSWER


def test_no_passages_is_idk_without_calling_the_llm() -> None:
    result = answer("anything?", [], ForbiddenChat())
    assert result.text == IDK_ANSWER
    assert result.citations == ()
    assert result.llm_called is False


def test_no_passages_does_not_call_a_recording_provider() -> None:
    chat = FakeChat()
    answer("anything?", [], chat)
    assert chat.calls == []


# --- answer: with passages --------------------------------------------------------------


def test_answer_with_a_marker_keeps_the_text_and_cites() -> None:
    chat = FakeChat("Sixteen weeks at full pay. [1]")
    result = answer("How many weeks?", PASSAGES, chat)
    assert isinstance(result, AnswerResult)
    assert result.text == "Sixteen weeks at full pay. [1]"
    assert result.llm_called is True
    assert result.model == "fake-chat-1"
    assert result.usage == Usage(prompt_tokens=11, completion_tokens=3)
    assert [c.chunk_id for c in result.citations] == ["chunk-1"]
    assert len(chat.calls) == 1


def test_reply_without_a_marker_is_replaced_by_idk() -> None:
    chat = FakeChat("Sixteen weeks at full pay.")
    result = answer("How many weeks?", PASSAGES, chat)
    assert result.text == IDK_ANSWER
    assert result.citations == ()
    assert result.llm_called is True


def test_reply_with_only_out_of_range_markers_is_replaced_by_idk() -> None:
    chat = FakeChat("Sixteen weeks. [7] [0]")
    result = answer("How many weeks?", PASSAGES, chat)
    assert result.text == IDK_ANSWER
    assert result.citations == ()
    assert result.llm_called is True


def test_empty_reply_is_idk() -> None:
    result = answer("How many weeks?", PASSAGES, FakeChat(None))
    assert result.text == IDK_ANSWER
    assert result.citations == ()


def test_temperature_is_passed_through() -> None:
    chat = FakeChat()
    answer("How many weeks?", PASSAGES, chat, temperature=0.3)
    assert chat.calls[0]["temperature"] == 0.3


def test_temperature_defaults_to_none() -> None:
    chat = FakeChat()
    answer("How many weeks?", PASSAGES, chat)
    assert chat.calls[0]["temperature"] is None


def test_prior_turns_reach_the_llm() -> None:
    chat = FakeChat()
    history = [Turn("user", "earlier question"), Turn("assistant", "earlier answer")]
    answer("How many weeks?", PASSAGES, chat, history=history)
    messages = chat.calls[0]["messages"]
    assert {"role": "user", "content": "earlier question"} in messages
    assert {"role": "assistant", "content": "earlier answer"} in messages
    assert chat.calls[0]["tools"] is None


# --- build_messages ---------------------------------------------------------------------


def test_build_messages_shape() -> None:
    history = [Turn("user", "earlier question"), Turn("assistant", "earlier answer")]
    messages = build_messages("How many weeks?", PASSAGES[:2], history)
    assert [m["role"] for m in messages] == ["system", "user", "assistant", "user"]
    assert messages[0]["content"].strip()
    assert messages[1] == {"role": "user", "content": "earlier question"}
    assert messages[2] == {"role": "assistant", "content": "earlier answer"}


def test_build_messages_without_history_is_system_then_user() -> None:
    messages = build_messages("How many weeks?", PASSAGES)
    assert [m["role"] for m in messages] == ["system", "user"]


def test_final_user_message_holds_numbered_passages_and_the_question() -> None:
    final = build_messages("How many weeks?", PASSAGES)[-1]["content"]
    assert final.count("<documents>") == 1
    assert final.count("</documents>") == 1
    block = final.split("<documents>", 1)[1].split("</documents>", 1)[0]
    assert f"[1] {PASSAGES[0].text}" in block
    assert f"[2] {PASSAGES[1].text}" in block
    assert f"[3] {PASSAGES[2].text}" in block
    assert block.index("[1]") < block.index("[2]") < block.index("[3]")
    assert final.rstrip().splitlines()[-1] == "Question: How many weeks?"
    assert final.index("</documents>") < final.index("Question:")


def test_history_is_not_inside_the_documents_block() -> None:
    history = [Turn("user", "earlier question")]
    final = build_messages("How many weeks?", PASSAGES, history)[-1]["content"]
    assert "earlier question" not in final


def test_the_stub_answers_a_built_prompt_with_a_marker() -> None:
    messages = build_messages(QUESTION, PASSAGES)
    reply = StubProvider().complete(messages)
    assert reply.content is not None
    assert "[1]" in reply.content
    assert reply.content != IDK_ANSWER


def test_the_stub_follows_the_prompt_with_history() -> None:
    history = [Turn("user", "unrelated earlier question"), Turn("assistant", "unrelated answer")]
    messages = build_messages(QUESTION, PASSAGES, history)
    reply = StubProvider().complete(messages)
    assert reply.content is not None
    assert "[1]" in reply.content


def test_answer_end_to_end_on_the_stub_cites_the_relevant_passage() -> None:
    result = answer(QUESTION, PASSAGES, StubProvider())
    assert result.text != IDK_ANSWER
    assert [c.chunk_id for c in result.citations][0] == "chunk-1"
    assert result.model == StubProvider.chat_model
    assert result.usage is not None


# --- resolve_citations ------------------------------------------------------------------


def test_markers_resolve_to_citations_in_order_of_first_appearance() -> None:
    citations = resolve_citations("Meals are capped [2]. Weeks differ [1].", PASSAGES)
    assert [c.chunk_id for c in citations] == ["chunk-2", "chunk-1"]
    assert all(isinstance(c, Citation) for c in citations)


def test_a_passage_is_cited_at_most_once() -> None:
    citations = resolve_citations("A [2] B [1] C [2] D [1][2]", PASSAGES)
    assert [c.chunk_id for c in citations] == ["chunk-2", "chunk-1"]


def test_out_of_range_markers_are_ignored() -> None:
    citations = resolve_citations("A [0] B [4] C [99] D [3]", PASSAGES)
    assert [c.chunk_id for c in citations] == ["chunk-3"]


def test_no_markers_means_no_citations() -> None:
    assert resolve_citations("Nothing cited here.", PASSAGES) == ()
    assert resolve_citations("A [1]", []) == ()


def test_adjacent_markers_both_resolve() -> None:
    citations = resolve_citations("Both apply [1][3].", PASSAGES)
    assert [c.chunk_id for c in citations] == ["chunk-1", "chunk-3"]


def test_citation_carries_the_chunk_document_and_a_snippet_of_the_passage() -> None:
    [citation] = resolve_citations("Yes [2]", PASSAGES)
    assert citation.chunk_id == "chunk-2"
    assert citation.document_id == "docs/doc-2.md"
    assert citation.snippet.strip()
    excerpt = citation.snippet.strip().rstrip("…").removesuffix("...").strip()
    assert excerpt in PASSAGES[1].text


def test_snippet_is_at_most_240_characters() -> None:
    long_text = " ".join(f"word{n}" for n in range(300))
    assert len(long_text) > 240
    [citation] = resolve_citations("Yes [1]", [hit(1, long_text)])
    assert 0 < len(citation.snippet) <= 240
    assert citation.snippet.strip().startswith("word0")


def test_citation_is_a_frozen_value() -> None:
    citation = Citation(document_id="d", chunk_id="c", snippet="s")
    with pytest.raises(AttributeError):
        citation.snippet = "other"  # type: ignore[misc]

"""Chunking: on headings, at most 3,200 characters, 100-character overlap, data-model.md ids."""

import hashlib

import pytest
from hrbot.ingest.chunk import MAX_CHARS, OVERLAP, chunk_document, chunk_text

from hrbot.index.store import chunk_id

DOC = """# Parental Leave Policy

## Who is eligible

An employee is eligible after 6 months of continuous service.

## How much leave you get

- The primary caregiver receives 16 weeks.
- The secondary caregiver receives 6 weeks.

### Multiple births

2 additional weeks are granted.
"""


def words(count: int) -> str:
    """`count` distinct words, so every window of the text is unique."""
    return " ".join(f"word{n}" for n in range(count))


def rebuild(pieces: list[str], overlap: int) -> str:
    return pieces[0] + "".join(piece[overlap:] for piece in pieces[1:])


# --- limits ----------------------------------------------------------------------------------


def test_limits_are_the_plan_values() -> None:
    assert MAX_CHARS == 3200
    assert OVERLAP == 100


# --- headings --------------------------------------------------------------------------------


def test_each_heading_section_is_one_chunk() -> None:
    chunks = chunk_text(DOC)

    assert len(chunks) == 3
    assert "An employee is eligible" in chunks[0]
    assert chunks[1].startswith("## How much leave you get")
    assert "secondary caregiver" in chunks[1]
    assert chunks[2].startswith("### Multiple births")
    assert "2 additional weeks" in chunks[2]


def test_a_section_does_not_leak_into_its_neighbours() -> None:
    chunks = chunk_text(DOC)

    assert "primary caregiver" not in chunks[0]
    assert "eligible" not in chunks[1]
    assert "Multiple births" not in chunks[1]


def test_a_heading_with_no_body_joins_the_section_below_it() -> None:
    """The document title is not a chunk of its own: it has nothing to retrieve."""
    chunks = chunk_text(DOC)

    assert chunks[0].startswith("# Parental Leave Policy")
    assert "## Who is eligible" in chunks[0]


def test_text_before_the_first_heading_is_a_chunk() -> None:
    chunks = chunk_text("Intro paragraph.\n\n## Rules\n\nBe kind.\n")

    assert chunks == ["Intro paragraph.", "## Rules\n\nBe kind."]


def test_text_without_headings_is_one_chunk() -> None:
    assert chunk_text("Transit subsidy\nThe company pays 50%.\n") == [
        "Transit subsidy\nThe company pays 50%."
    ]


def test_a_hash_inside_a_line_is_not_a_heading() -> None:
    assert len(chunk_text("Ticket #42 is open.\nSee issue #7 too.")) == 1


def test_a_trailing_heading_with_no_body_is_kept() -> None:
    chunks = chunk_text("## Rules\n\nBe kind.\n\n## Appendix\n")

    assert chunks == ["## Rules\n\nBe kind.", "## Appendix"]


@pytest.mark.parametrize("text", ["", "   \n\n\t\n"])
def test_blank_text_has_no_chunks(text: str) -> None:
    assert chunk_text(text) == []


def test_chunks_are_stripped_and_never_empty() -> None:
    for chunk in chunk_text("\n\n" + DOC + "\n\n"):
        assert chunk
        assert chunk == chunk.strip()


def test_chunking_is_deterministic() -> None:
    assert chunk_text(DOC) == chunk_text(DOC)


# --- size and overlap ------------------------------------------------------------------------


def test_a_short_section_is_not_split() -> None:
    text = "## Rules\n\n" + words(300)
    assert len(text) <= MAX_CHARS

    assert chunk_text(text) == [text]


def test_a_long_section_is_split_at_the_size_limit() -> None:
    text = "## Rules\n\n" + words(2000)
    assert len(text) > 3 * MAX_CHARS

    chunks = chunk_text(text)

    assert len(chunks) >= 4
    assert all(len(chunk) <= MAX_CHARS for chunk in chunks)


def test_pieces_of_a_long_section_overlap_by_100_characters() -> None:
    text = "## Rules\n\n" + words(2000)

    chunks = chunk_text(text)

    for before, after in zip(chunks, chunks[1:], strict=False):
        assert after[:OVERLAP] == before[-OVERLAP:]
    assert rebuild(chunks, OVERLAP) == text


def test_a_long_section_is_cut_between_words() -> None:
    text = "## Rules\n\n" + words(2000)

    chunks = chunk_text(text)

    start = 0
    for chunk in chunks[:-1]:
        end = start + len(chunk)
        assert text[start:end] == chunk
        assert text[end].isspace()  # the piece stops in front of a gap, not inside a word
        assert not chunk[-1].isspace()
        start = end - OVERLAP


def test_text_with_no_spaces_is_still_cut_at_the_limit() -> None:
    text = "".join(f"{n:05d}" for n in range(2000))  # 10,000 characters, no whitespace

    chunks = chunk_text(text)

    assert all(len(chunk) <= MAX_CHARS for chunk in chunks)
    assert len(chunks[0]) == MAX_CHARS
    assert rebuild(chunks, OVERLAP) == text


def test_only_the_long_section_is_split() -> None:
    text = "## Short\n\nOne line.\n\n## Long\n\n" + words(1000) + "\n\n## After\n\nLast line.\n"

    chunks = chunk_text(text)

    assert chunks[0] == "## Short\n\nOne line."
    assert chunks[-1] == "## After\n\nLast line."
    assert len(chunks) > 3
    assert chunks[1].startswith("## Long")


def test_limits_can_be_passed() -> None:
    text = words(60)

    chunks = chunk_text(text, max_chars=80, overlap=10)

    assert len(chunks) > 1
    assert all(len(chunk) <= 80 for chunk in chunks)
    assert rebuild(chunks, 10) == text


@pytest.mark.parametrize(("max_chars", "overlap"), [(0, 0), (100, 100), (100, 150), (100, -1)])
def test_limits_that_cannot_make_progress_are_refused(max_chars: int, overlap: int) -> None:
    with pytest.raises(ValueError, match="overlap"):
        chunk_text("some text", max_chars=max_chars, overlap=overlap)


# --- ids -------------------------------------------------------------------------------------


def test_chunk_records_carry_ordinals_and_the_data_model_id() -> None:
    records = chunk_document("leave/parental.md", DOC)

    assert [record.ordinal for record in records] == [0, 1, 2]
    assert [record.text for record in records] == chunk_text(DOC)
    for record in records:
        assert record.document_id == "leave/parental.md"
        expected = hashlib.sha256(
            f"leave/parental.md\n{record.ordinal}\n{record.text}".encode()
        ).hexdigest()
        assert record.id == expected == chunk_id("leave/parental.md", record.ordinal, record.text)


def test_two_identical_chunks_in_one_document_get_different_ids() -> None:
    records = chunk_document("a.md", "## Note\n\nSame text.\n\n## Note\n\nSame text.\n")

    assert len(records) == 2
    assert records[0].text == records[1].text
    assert records[0].id != records[1].id


def test_the_same_chunk_in_two_documents_gets_different_ids() -> None:
    first = chunk_document("a.md", "## Note\n\nSame text.\n")
    second = chunk_document("b.md", "## Note\n\nSame text.\n")

    assert first[0].text == second[0].text
    assert first[0].id != second[0].id

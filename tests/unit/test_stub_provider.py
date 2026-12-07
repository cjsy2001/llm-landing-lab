"""StubProvider: deterministic embeddings, extractive answers, scripted tool calls, judge scores."""

import json
import subprocess
import sys

import numpy as np
import pytest

from hrbot.providers.base import ChatProvider, ChatResult, EmbeddingProvider
from hrbot.providers.stub import JUDGE_MARKER, StubProvider

DOCS = (
    "<documents>\n"
    "[1] Employees accrue 1.5 vacation days per month of service.\n"
    "[2] Parental leave is 16 weeks at full pay for every employee. "
    "It must start within 12 months of the birth.\n"
    "</documents>"
)


@pytest.fixture
def stub() -> StubProvider:
    return StubProvider()


def ask(question: str, docs: str = DOCS) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": "Answer from the documents only and cite them as [n]."},
        {"role": "user", "content": f"{docs}\n\nQuestion: {question}"},
    ]


def judge_prompt(answer: str, expected: str) -> list[dict[str, str]]:
    content = (
        f"{JUDGE_MARKER}\n"
        "Score the answer.\n"
        f"<expected_answer>\n{expected}\n</expected_answer>\n"
        f"<answer>\n{answer}\n</answer>\n"
    )
    return [{"role": "user", "content": content}]


# --- interface -----------------------------------------------------------------------------


def test_stub_implements_both_protocols(stub: StubProvider) -> None:
    assert isinstance(stub, ChatProvider)
    assert isinstance(stub, EmbeddingProvider)
    assert stub.provider_id == "stub"
    assert stub.dimension == 256
    assert stub.embedding_model
    assert stub.chat_model


# --- embeddings ----------------------------------------------------------------------------


def test_embed_shape_and_dtype(stub: StubProvider) -> None:
    out = stub.embed(["parental leave policy", "expense report", "remote work"])
    assert out.shape == (3, 256)
    assert out.dtype == np.float32


def test_embed_empty_batch(stub: StubProvider) -> None:
    assert stub.embed([]).shape == (0, 256)


def test_embed_is_l2_normalized(stub: StubProvider) -> None:
    out = stub.embed(["How many weeks of parental leave do I get?", "x"])
    assert np.linalg.norm(out, axis=1) == pytest.approx([1.0, 1.0], abs=1e-5)


def test_embed_of_text_without_tokens_is_zero(stub: StubProvider) -> None:
    out = stub.embed(["", "   ?!  "])
    assert not out.any()


def test_embed_is_deterministic_in_process(stub: StubProvider) -> None:
    text = ["Parental leave is 16 weeks at full pay."]
    assert np.array_equal(stub.embed(text), stub.embed(text))
    assert np.array_equal(stub.embed(text), StubProvider().embed(text))


def test_embed_does_not_depend_on_batch(stub: StubProvider) -> None:
    alone = stub.embed(["vacation carry-over cap"])[0]
    batched = stub.embed(["something else", "vacation carry-over cap"])[1]
    assert np.array_equal(alone, batched)


def test_embed_is_deterministic_across_processes(stub: StubProvider) -> None:
    # An index is built by one process and queried by another, so the hash must not be
    # Python's per-process randomized hash().
    text = "Parental leave is 16 weeks at full pay."
    code = (
        "import json, sys; from hrbot.providers.stub import StubProvider; "
        "print(json.dumps(StubProvider().embed([sys.argv[1]])[0].tolist()))"
    )
    out = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code, text],
        capture_output=True,
        text=True,
        check=True,
        env={"PYTHONHASHSEED": "12345"},
    )
    other = np.array(json.loads(out.stdout), dtype=np.float32)
    assert np.array_equal(stub.embed([text])[0], other)


def test_embed_ignores_case_and_punctuation(stub: StubProvider) -> None:
    a, b = stub.embed(["Parental LEAVE, policy!", "parental leave policy"])
    assert np.array_equal(a, b)


def test_related_text_scores_higher_than_unrelated(stub: StubProvider) -> None:
    query, related, unrelated = stub.embed(
        [
            "How many weeks of parental leave do I get?",
            "Parental leave is 16 weeks at full pay for every employee.",
            "Tungsten has the highest boiling point of all metals.",
        ]
    )
    assert float(query @ related) > float(query @ unrelated)
    assert float(query @ related) > 0.2


# --- chat: extractive answer -----------------------------------------------------------------


def test_answer_is_extracted_from_the_best_passage_with_a_citation(stub: StubProvider) -> None:
    result = stub.complete(ask("How many weeks of parental leave do I get?"))
    assert isinstance(result, ChatResult)
    assert result.content is not None
    assert "16 weeks" in result.content
    assert "[2]" in result.content
    assert "[1]" not in result.content
    assert result.tool_calls == ()
    assert result.finish_reason == "stop"
    assert result.model == stub.chat_model


def test_answer_text_comes_from_the_passage(stub: StubProvider) -> None:
    result = stub.complete(ask("How many vacation days do employees accrue?"))
    assert result.content is not None
    assert result.content.replace(" [1]", "") in DOCS


def test_answer_without_passages_is_i_dont_know(stub: StubProvider) -> None:
    empty = "<documents>\n</documents>"
    result = stub.complete(ask("How many weeks of parental leave?", docs=empty))
    assert result.content == "I don't know."


def test_answer_with_unrelated_passages_is_i_dont_know(stub: StubProvider) -> None:
    result = stub.complete(ask("What is the boiling point of tungsten?"))
    assert result.content == "I don't know."


def test_complete_is_deterministic_and_accepts_temperature(stub: StubProvider) -> None:
    messages = ask("How many weeks of parental leave do I get?")
    first = stub.complete(messages)
    assert stub.complete(messages) == first
    assert stub.complete(messages, temperature=0) == first
    assert stub.complete(messages, tools=None, temperature=None) == first


def test_usage_is_reported(stub: StubProvider) -> None:
    result = stub.complete(ask("How many weeks of parental leave do I get?"))
    assert result.usage.prompt_tokens > 0
    assert result.usage.completion_tokens > 0


# --- chat: judge branch ----------------------------------------------------------------------


def parse_scores(result: ChatResult) -> dict[str, float]:
    assert result.content is not None
    scores = json.loads(result.content)
    assert set(scores) == {"groundedness", "correctness"}
    for value in scores.values():
        assert isinstance(value, float)
        assert 0.0 <= value <= 1.0
    return scores  # type: ignore[no-any-return]


def test_judge_answer_is_well_formed(stub: StubProvider) -> None:
    result = stub.complete(judge_prompt("Parental leave is 16 weeks.", "16 weeks at full pay"))
    parse_scores(result)
    assert result.tool_calls == ()


def test_judge_scores_follow_token_overlap(stub: StubProvider) -> None:
    expected = "Parental leave is 16 weeks at full pay."
    same = parse_scores(stub.complete(judge_prompt(expected, expected)))
    partial = parse_scores(stub.complete(judge_prompt("Parental leave is 16 weeks.", expected)))
    wrong = parse_scores(stub.complete(judge_prompt("I don't know.", expected)))
    assert same["correctness"] == 1.0
    assert 0.0 < partial["correctness"] < 1.0
    assert wrong["correctness"] == 0.0


@pytest.mark.parametrize(
    "content",
    [
        f"{JUDGE_MARKER}\nno tagged blocks at all",
        f"{JUDGE_MARKER}\n<answer></answer>\n<expected_answer></expected_answer>",
    ],
)
def test_judge_answer_is_well_formed_for_degenerate_prompts(
    stub: StubProvider, content: str
) -> None:
    parse_scores(stub.complete([{"role": "user", "content": content}]))


def test_judge_marker_must_be_a_line_of_its_own(stub: StubProvider) -> None:
    # A question that merely contains the word is answered, not scored.
    result = stub.complete(ask("Who is the JUDGE of parental leave requests?"))
    assert result.content is not None
    assert not result.content.startswith("{")


# --- chat: scripted planner for tool-enabled calls -------------------------------------------

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_hr_docs",
            "description": "Search the HR policies.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_leave_balance",
            "description": "The caller's leave balance.",
            "parameters": {
                "type": "object",
                "properties": {"leave_type": {"type": "string"}},
                "required": ["leave_type"],
            },
        },
    },
]


def test_tool_call_comes_first_when_tools_are_offered(stub: StubProvider) -> None:
    messages = [{"role": "user", "content": "Question: How many weeks of parental leave do I get?"}]
    result = stub.complete(messages, tools=TOOLS)
    assert result.content is None
    assert result.finish_reason == "tool_calls"
    assert [call.name for call in result.tool_calls] == ["search_hr_docs"]
    assert "parental leave" in result.tool_calls[0].arguments["query"]
    assert result.tool_calls[0].id
    assert stub.complete(messages, tools=TOOLS) == result


def test_tool_results_are_followed_by_an_answer(stub: StubProvider) -> None:
    question = "Question: How many weeks of parental leave do I get?"
    messages = [{"role": "user", "content": question}]
    first = stub.complete(messages, tools=TOOLS)
    messages += [
        {"role": "assistant", "content": None, "tool_calls": [first.tool_calls[0].id]},
        {"role": "tool", "tool_call_id": first.tool_calls[0].id, "content": DOCS},
    ]
    second = stub.complete(messages, tools=TOOLS)
    assert second.tool_calls == ()
    assert second.content is not None
    assert "16 weeks" in second.content
    assert "[2]" in second.content


def test_only_offered_tools_are_called(stub: StubProvider) -> None:
    messages = [{"role": "user", "content": "Question: What is my vacation leave balance?"}]
    both = stub.complete(messages, tools=TOOLS)
    assert {call.name for call in both.tool_calls} == {"search_hr_docs", "get_leave_balance"}
    balance = next(call for call in both.tool_calls if call.name == "get_leave_balance")
    assert balance.arguments == {"leave_type": "vacation"}
    search_only = stub.complete(messages, tools=TOOLS[:1])
    assert [call.name for call in search_only.tool_calls] == ["search_hr_docs"]

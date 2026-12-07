"""ConversationMemory: bounded, LRU-capped, TTL-limited, keyed by (principal, conversation)."""

import pytest

from hrbot.memory.conversation import ConversationMemory, Turn

A = "00000000-0000-0000-0000-0000000000a1"
B = "00000000-0000-0000-0000-0000000000b2"


class FakeClock:
    """A clock the test moves by hand."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


def test_turns_come_back_oldest_first() -> None:
    memory = ConversationMemory()
    memory.append(A, "c1", "user", "first question")
    memory.append(A, "c1", "assistant", "first answer")
    assert memory.turns(A, "c1") == [
        Turn("user", "first question"),
        Turn("assistant", "first answer"),
    ]


def test_unknown_conversation_is_empty() -> None:
    memory = ConversationMemory()
    assert memory.turns(A, "nope") == []
    assert memory.last_user_question(A, "nope") is None
    assert len(memory) == 0


def test_turn_is_a_frozen_value() -> None:
    assert Turn("user", "x") == Turn(role="user", text="x")
    with pytest.raises(AttributeError):
        Turn("user", "x").text = "y"  # type: ignore[misc]


def test_max_turns_drops_the_oldest() -> None:
    memory = ConversationMemory(max_turns=3)
    for number in range(5):
        role = "user" if number % 2 == 0 else "assistant"
        memory.append(A, "c1", role, f"t{number}")
    assert [turn.text for turn in memory.turns(A, "c1")] == ["t2", "t3", "t4"]


def test_max_turns_applies_to_each_conversation() -> None:
    memory = ConversationMemory(max_turns=2)
    for number in range(3):
        memory.append(A, "c1", "user", f"a{number}")
        memory.append(A, "c2", "user", f"b{number}")
    assert [turn.text for turn in memory.turns(A, "c1")] == ["a1", "a2"]
    assert [turn.text for turn in memory.turns(A, "c2")] == ["b1", "b2"]


def test_defaults_are_6_turns_1000_conversations_1800_seconds(clock: FakeClock) -> None:
    memory = ConversationMemory(clock=clock)
    for number in range(8):
        memory.append(A, "c1", "user", f"t{number}")
    assert [turn.text for turn in memory.turns(A, "c1")] == [f"t{n}" for n in range(2, 8)]

    many = ConversationMemory(clock=clock)
    for number in range(1001):
        many.append(A, f"c{number}", "user", "q")
    assert len(many) == 1000
    assert many.turns(A, "c0") == []  # the least recently used one went
    assert many.turns(A, "c1000") != []

    ttl = ConversationMemory(clock=clock)
    ttl.append(A, "c1", "user", "q")
    clock.advance(1799)
    assert ttl.turns(A, "c1") != []
    clock.advance(1801)  # idle 1801 s since the read above
    assert ttl.turns(A, "c1") == []


def test_least_recently_used_conversation_is_evicted() -> None:
    memory = ConversationMemory(max_conversations=2)
    memory.append(A, "c1", "user", "one")
    memory.append(A, "c2", "user", "two")
    memory.append(A, "c3", "user", "three")
    assert len(memory) == 2
    assert memory.turns(A, "c1") == []
    assert memory.turns(A, "c2") != []
    assert memory.turns(A, "c3") != []


def test_reading_a_conversation_protects_it_from_eviction() -> None:
    memory = ConversationMemory(max_conversations=2)
    memory.append(A, "c1", "user", "one")
    memory.append(A, "c2", "user", "two")
    assert memory.turns(A, "c1") != []  # c1 is now the most recently used
    memory.append(A, "c3", "user", "three")
    assert len(memory) == 2
    assert memory.turns(A, "c2") == []
    assert memory.turns(A, "c1") != []
    assert memory.turns(A, "c3") != []


def test_appending_protects_a_conversation_from_eviction() -> None:
    memory = ConversationMemory(max_conversations=2)
    memory.append(A, "c1", "user", "one")
    memory.append(A, "c2", "user", "two")
    memory.append(A, "c1", "assistant", "one again")
    memory.append(A, "c3", "user", "three")
    assert memory.turns(A, "c2") == []
    assert len(memory.turns(A, "c1")) == 2


def test_conversation_idle_under_the_ttl_is_still_there(clock: FakeClock) -> None:
    memory = ConversationMemory(ttl_seconds=100.0, clock=clock)
    memory.append(A, "c1", "user", "q")
    clock.advance(99.0)
    assert memory.turns(A, "c1") == [Turn("user", "q")]
    assert len(memory) == 1


def test_conversation_idle_over_the_ttl_is_gone(clock: FakeClock) -> None:
    memory = ConversationMemory(ttl_seconds=100.0, clock=clock)
    memory.append(A, "c1", "user", "q")
    clock.advance(101.0)
    assert memory.turns(A, "c1") == []
    assert memory.last_user_question(A, "c1") is None
    assert len(memory) == 0


def test_activity_refreshes_the_ttl(clock: FakeClock) -> None:
    memory = ConversationMemory(ttl_seconds=100.0, clock=clock)
    memory.append(A, "c1", "user", "q")
    clock.advance(60.0)
    memory.append(A, "c1", "assistant", "a")
    clock.advance(60.0)  # 120 s since the first turn, 60 s since the last
    assert len(memory.turns(A, "c1")) == 2
    clock.advance(101.0)
    assert memory.turns(A, "c1") == []


def test_reading_refreshes_the_ttl(clock: FakeClock) -> None:
    memory = ConversationMemory(ttl_seconds=100.0, clock=clock)
    memory.append(A, "c1", "user", "q")
    clock.advance(60.0)
    assert memory.turns(A, "c1") != []
    clock.advance(60.0)
    assert memory.turns(A, "c1") != []


def test_expired_conversation_starts_empty_when_written_again(clock: FakeClock) -> None:
    memory = ConversationMemory(ttl_seconds=100.0, clock=clock)
    memory.append(A, "c1", "user", "old")
    clock.advance(500.0)
    memory.append(A, "c1", "user", "new")
    assert memory.turns(A, "c1") == [Turn("user", "new")]


def test_other_principal_with_the_same_conversation_id_sees_nothing() -> None:
    memory = ConversationMemory()
    memory.append(A, "shared", "user", "a private question")
    memory.append(A, "shared", "assistant", "a private answer")
    assert memory.turns(B, "shared") == []
    assert memory.last_user_question(B, "shared") is None


def test_writing_as_another_principal_does_not_change_the_first_turns() -> None:
    memory = ConversationMemory()
    memory.append(A, "shared", "user", "from a")
    before = memory.turns(A, "shared")
    memory.append(B, "shared", "user", "from b")
    memory.append(B, "shared", "assistant", "to b")
    assert memory.turns(A, "shared") == before == [Turn("user", "from a")]
    assert [turn.text for turn in memory.turns(B, "shared")] == ["from b", "to b"]
    assert len(memory) == 2


def test_last_user_question_is_the_latest_user_turn() -> None:
    memory = ConversationMemory()
    memory.append(A, "c1", "user", "first")
    memory.append(A, "c1", "assistant", "answer to first")
    assert memory.last_user_question(A, "c1") == "first"
    memory.append(A, "c1", "user", "second")
    memory.append(A, "c1", "assistant", "answer to second")
    assert memory.last_user_question(A, "c1") == "second"


def test_last_user_question_is_none_without_a_user_turn() -> None:
    memory = ConversationMemory()
    memory.append(A, "c1", "assistant", "unprompted")
    assert memory.last_user_question(A, "c1") is None

"""Bounded short-term conversation memory, keyed by (principal_id, conversation_id).

See plan.md "Conversation memory" (D-014): a deque of turns per conversation, an LRU cap on the
number of conversations and a TTL on idle ones. The key includes the caller's principal id, so
sending someone else's conversation id starts an empty conversation. Every turn is PII-redacted
when it is stored (plan.md § Guardrails), so nothing that is read back holds the raw value.
"""

import threading
import time
from collections import OrderedDict, deque
from collections.abc import Callable
from dataclasses import dataclass

from hrbot.guardrails.pii import redact


@dataclass(frozen=True)
class Turn:
    """One message in a conversation."""

    role: str
    text: str


@dataclass
class _Conversation:
    turns: deque[Turn]
    last_seen: float


class ConversationMemory:
    """In-process, thread-safe store; expired and least recently used conversations are dropped."""

    def __init__(
        self,
        max_turns: int = 6,
        max_conversations: int = 1000,
        ttl_seconds: float = 1800.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_turns = max_turns
        self.max_conversations = max_conversations
        self.ttl_seconds = ttl_seconds
        self._clock = clock
        self._lock = threading.Lock()
        # Ordered least recently used first; last_seen rises along the same order.
        self._conversations: OrderedDict[tuple[str, str], _Conversation] = OrderedDict()

    def append(self, principal_id: str, conversation_id: str, role: str, text: str) -> None:
        """Add a turn (redacted), starting the conversation if it is new or expired."""
        key = (principal_id, conversation_id)
        with self._lock:
            now = self._clock()
            self._purge(now)
            conversation = self._conversations.get(key)
            if conversation is None:
                conversation = _Conversation(deque(maxlen=self.max_turns), now)
                self._conversations[key] = conversation
            conversation.turns.append(Turn(role, redact(text)))
            self._touch(key, conversation, now)
            while len(self._conversations) > self.max_conversations:
                self._conversations.popitem(last=False)

    def turns(self, principal_id: str, conversation_id: str) -> list[Turn]:
        """Return the turns oldest first; a read counts as use."""
        with self._lock:
            return self._read((principal_id, conversation_id))

    def last_user_question(self, principal_id: str, conversation_id: str) -> str | None:
        """Return the text of the latest user turn, or None."""
        with self._lock:
            for turn in reversed(self._read((principal_id, conversation_id))):
                if turn.role == "user":
                    return turn.text
        return None

    def __len__(self) -> int:
        with self._lock:
            self._purge(self._clock())
            return len(self._conversations)

    def _read(self, key: tuple[str, str]) -> list[Turn]:
        now = self._clock()
        self._purge(now)
        conversation = self._conversations.get(key)
        if conversation is None:
            return []
        self._touch(key, conversation, now)
        return list(conversation.turns)

    def _touch(self, key: tuple[str, str], conversation: _Conversation, now: float) -> None:
        conversation.last_seen = now
        self._conversations.move_to_end(key)

    def _purge(self, now: float) -> None:
        """Remove expired conversations; the oldest-used ones are at the front."""
        while self._conversations:
            key, conversation = next(iter(self._conversations.items()))
            if now - conversation.last_seen <= self.ttl_seconds:
                break
            del self._conversations[key]

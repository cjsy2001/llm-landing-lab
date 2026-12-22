"""What the agent loop sends to the model: the planner prompt and the tool messages.

One prompt (`planner_v2.md`) covers planning and the final answer, because the same
conversation does both: the model calls tools until it can answer. Passages go to the model as
`[n] text` entries in a `<documents>` block inside the tool message, as in the RAG answer prompt
(R-09), and `n` counts across the whole request so a `[n]` in the answer names one passage.
"""

import json
from collections.abc import Sequence
from functools import cache
from importlib.resources import files
from typing import Any

from hrbot.index.store import SearchHit
from hrbot.memory.conversation import Turn
from hrbot.providers.base import ToolCall
from hrbot.rag.answer import neutralize

PLANNER_PROMPT_VERSION = "v2"

NO_NEW_PASSAGES = "No new passages were found for this query."
WITHHELD = "The tool result was withheld because it did not pass a safety check."


@cache
def system_prompt() -> str:
    """The planner system prompt of the current version, read from the package."""
    name = f"planner_{PLANNER_PROMPT_VERSION}.md"
    return files("hrbot.agent.prompts").joinpath(name).read_text("utf-8")


def first_messages(question: str, history: Sequence[Turn] = ()) -> list[dict[str, Any]]:
    """System prompt, the prior turns, then the question."""
    messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt()}]
    messages.extend({"role": turn.role, "content": turn.text} for turn in history)
    messages.append({"role": "user", "content": f"Question: {question}"})
    return messages


def assistant_message(content: str | None, calls: Sequence[ToolCall]) -> dict[str, Any]:
    """The model's own turn that asked for `calls`, in the Chat Completions shape."""
    return {
        "role": "assistant",
        "content": content,
        "tool_calls": [
            {
                "id": call.id,
                "type": "function",
                "function": {"name": call.name, "arguments": json.dumps(call.arguments)},
            }
            for call in calls
        ],
    }


def tool_message(call: ToolCall, content: str) -> dict[str, Any]:
    """The result of one tool call."""
    return {"role": "tool", "tool_call_id": call.id, "content": content}


def passages_block(passages: Sequence[SearchHit], first_number: int) -> str:
    """`passages` as one `<documents>` block, numbered from `first_number`."""
    if not passages:
        return NO_NEW_PASSAGES
    lines = "\n".join(
        f"[{number}] {neutralize(passage.text)}"
        for number, passage in enumerate(passages, start=first_number)
    )
    return f"<documents>\n{lines}\n</documents>"

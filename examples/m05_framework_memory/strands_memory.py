"""Short-term and durable memory in Strands.

* **Short-term:** the conversation. ``SlidingWindowConversationManager`` bounds how many messages are re-sent.
* **Durable facts:** ``agent.state``, a JSON key-value store that is NOT sent to the model unless you put it
  in the prompt. You choose what to inject, which keeps the context small and the prompt prefix stable.

For long-term memory across sessions use AgentCore Memory (see ``docs/07-aws/agentcore-memory``).
"""

from __future__ import annotations

import json
from typing import Any

from tools.live import load_env
from tools.mocks import FakeBedrockRuntime
from workforce.runtime import mode, strands_model

TURNS = [
    "I am planning a Houston crew.",
    "Their home city is Pune.",
    "We need welders.",
    "Dates are 2026-09-14 to 2026-09-18.",
    "Any hotel preference? I prefer the cheapest.",
    "Remind me what we agreed.",
]


def run(window_size: int | None = 4, fake: FakeBedrockRuntime | None = None) -> dict[str, Any]:
    """Run the same conversation with a window (``window_size``) or without one (``None``)."""
    from strands import Agent
    from strands.agent.conversation_manager import NullConversationManager, SlidingWindowConversationManager

    fake = fake or FakeBedrockRuntime(default_text="Noted.")
    manager = (
        SlidingWindowConversationManager(window_size=window_size)
        if window_size
        else NullConversationManager()
    )
    agent = Agent(
        model=strands_model(fake),
        system_prompt="You collect mobilization details. Reply in one short sentence.",
        conversation_manager=manager,
        callback_handler=None,
    )
    for turn in TURNS:
        facts = agent.state.get("facts") or {}
        # Inject only the durable facts, in the user turn, so the system prompt prefix never changes.
        prefix = f"<known_facts>{json.dumps(facts)}</known_facts>\n" if facts else ""
        agent(prefix + turn)
        if "Houston" in turn:
            agent.state.set("facts", {**facts, "destination": "Houston"})
        if "Pune" in turn:
            agent.state.set("facts", {**facts, "origin": "Pune"})
    return {
        "mode": mode(fake),
        "messages_sent_per_call": [len(c.request["messages"]) for c in fake.calls],
        "input_tokens_per_call": [c.usage["inputTokens"] for c in fake.calls],
        "final_facts": agent.state.get("facts"),
    }


def main() -> None:
    load_env()
    for size in (None, 4):
        print(f"window_size={size}:", json.dumps(run(size)))


if __name__ == "__main__":
    main()

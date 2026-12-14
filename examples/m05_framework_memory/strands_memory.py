"""Short-term context and durable facts in Strands.

* **Short-term context:** the conversation. ``context_manager`` with
  ``Offload.drop("*").when(preserve_recent=N)`` drops older messages before every model call and
  keeps the newest N, so the re-sent history stays bounded.
* **Large tool results:** ``Offload.truncate("tool_results", ...)`` cuts an oversized tool result to a preview
  before the model reads it (see :func:`truncate_large_tool_results`).
* **Durable facts:** ``agent.state``, a JSON key-value store that is NOT sent to the model unless you put it
  in the prompt. You choose what to inject, which keeps the context small and the prompt prefix stable.

``context_manager`` replaces the older ``conversation_manager`` classes (``SlidingWindowConversationManager``,
``SummarizingConversationManager``), which the Strands docs mark as deprecated. Do not combine the two.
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


def window(keep_recent: int, *, archive: bool = False):
    """A context manager config that keeps only the newest ``keep_recent`` messages on every call.

    By default the Strands context manager also *archives* what it removes and registers a
    ``retrieve_context`` tool so the model can fetch it back. That tool's schema is sent on every call
    (about 360 approximate tokens in this repository's measurement), which costs more than it saves in a
    short conversation. Turn the archive on only when dropped content may really be needed again.
    """
    from strands.context_manager import Offload

    return {"strategies": [Offload.drop("*").when(preserve_recent=keep_recent)], "archive": archive}


def run(keep_recent: int | None = 4, fake: FakeBedrockRuntime | None = None) -> dict[str, Any]:
    """Run the same conversation with a bounded window (``keep_recent``) or none (``None``)."""
    from strands import Agent

    fake = fake or FakeBedrockRuntime(default_text="Noted.")
    agent = Agent(
        model=strands_model(fake),
        system_prompt="You collect mobilization details. Reply in one short sentence.",
        context_manager=window(keep_recent) if keep_recent else False,  # False: no context management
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


def truncate_large_tool_results(preview_tokens: int = 200, threshold: int = 400) -> dict[str, int]:
    """A tool returns a 22,000-character log; Strands sends the model only a preview of it."""
    from strands import Agent, tool
    from strands.context_manager import Offload

    big = "ERROR disk full on node-7\n" * 850

    @tool
    def read_logs() -> str:
        """Return the deployment logs."""
        return big

    fake = FakeBedrockRuntime().reply_tool_use("read_logs", {}).reply_text("Disk full on node-7.")
    agent = Agent(
        model=strands_model(fake),
        tools=[read_logs],
        context_manager={
            "strategies": [
                Offload.truncate("tool_results", {"preview_tokens": preview_tokens}).when(
                    block_threshold=threshold
                )
            ]
        },
        callback_handler=None,
    )
    agent("Why did the deployment fail?")
    sent = fake.calls[1].request["messages"][-1]["content"][0]["toolResult"]["content"][0]["text"]
    return {"tool_output_chars": len(big), "chars_sent_to_model": len(sent)}


def main() -> None:
    load_env()
    for keep in (None, 4):
        print(f"keep_recent={keep}:", json.dumps(run(keep)))
    print("large tool result:", truncate_large_tool_results())


if __name__ == "__main__":
    main()

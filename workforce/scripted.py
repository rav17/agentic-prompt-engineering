"""Script a fake model so the real Strands and LangGraph agent loops run offline and deterministically.

The framework still builds real requests, parses real tool-use blocks and runs your real tools. Only the
*model's decisions* are scripted. That is exactly what you want to test about your own code: given this
decision, do my tools, limits and approvals behave? It tells you nothing about how a real model decides.
Use ``PEL_LIVE=1`` and the eval runner for that.
"""

from __future__ import annotations

from typing import Any

from tools.mocks import FakeBedrockRuntime

Step = tuple[str, ...] | tuple[str, str, dict[str, Any]]


def script(*steps: Step, model_prefix_tokens: int = 512) -> FakeBedrockRuntime:
    """Build a fake runtime from steps: ``("text", "answer")`` or ``("tool", "name", {args})``."""
    fake = FakeBedrockRuntime(min_cache_tokens=model_prefix_tokens)
    for step in steps:
        if step[0] == "text":
            fake.reply_text(step[1])
        elif step[0] == "tool":
            fake.reply_tool_use(step[1], step[2])
        else:
            raise ValueError(f"unknown step kind: {step[0]!r}")
    return fake


def trajectory(fake: FakeBedrockRuntime) -> list[tuple[str, dict[str, Any]]]:
    """The tool calls the *model asked for*, in order. Compare this with what the application allowed."""
    asked: list[tuple[str, dict[str, Any]]] = []
    for record in fake.calls:
        for block in record.response["output"]["message"]["content"]:
            if "toolUse" in block:
                asked.append((block["toolUse"]["name"], block["toolUse"]["input"]))
    return asked


def system_text(fake: FakeBedrockRuntime, call: int = 0) -> str:
    """The system prompt text sent on one model call (cache points removed)."""
    return "\n".join(b["text"] for b in fake.calls[call].request.get("system", []) if "text" in b)


def tool_names_offered(fake: FakeBedrockRuntime, call: int = 0) -> list[str]:
    """Names of the tools the model was shown on one call."""
    tools = fake.calls[call].request.get("toolConfig", {}).get("tools", [])
    return [t["toolSpec"]["name"] for t in tools if "toolSpec" in t]

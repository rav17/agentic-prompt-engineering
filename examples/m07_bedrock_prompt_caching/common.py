"""Shared data and model configuration for the prompt-caching lesson."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tools.live import model_id

EXAMPLE_DIR = Path(__file__).parent
SYSTEM_PROMPT = (EXAMPLE_DIR / "system_prompt.md").read_text(encoding="utf-8")
TOOL_CONFIG = {
    "tools": [
        {"toolSpec": spec} for spec in json.loads((EXAMPLE_DIR / "tools.json").read_text(encoding="utf-8"))
    ]
}
QUESTIONS = (
    "What is the return window for an unused backpack?",
    "How long do I have to return a jacket?",
    "Can I get a refund to the original payment method?",
)


def build_request(question: str, *, timestamp: str | None = None, cached: bool = True) -> dict[str, Any]:
    system = SYSTEM_PROMPT
    if timestamp is not None:
        system += f"\nRequest timestamp: {timestamp}"
    system_blocks: list[dict[str, Any]] = [{"text": system}]
    if cached:
        system_blocks.append({"cachePoint": {"type": "default"}})
    return {
        "modelId": model_id(),
        "messages": [{"role": "user", "content": [{"text": question}]}],
        "system": system_blocks,
        "toolConfig": TOOL_CONFIG,
        "inferenceConfig": {"maxTokens": 120, "temperature": 0},
    }


def display_usage(calls: list[Any]) -> list[dict[str, Any]]:
    return [
        {
            "inputTokens": call.usage.get("inputTokens", 0),
            "cacheReadInputTokens": call.usage.get("cacheReadInputTokens", 0),
            "cacheWriteInputTokens": call.usage.get("cacheWriteInputTokens", 0),
            "outputTokens": call.usage.get("outputTokens", 0),
        }
        for call in calls
    ]

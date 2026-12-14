"""Offline token counting shared by every tool and mock.

Approximate mode matches the defaults of ``langchain_core.messages.utils.count_tokens_approximately``:
about 4 characters per token plus 3 tokens of overhead per message. Real tokenizers differ by model, so
every number produced here is labeled ``approx.``. Use ``count_tokens_bedrock`` (live, free API) for real
counts.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable
from typing import Any

CHARS_PER_TOKEN = 4.0
MESSAGE_OVERHEAD_TOKENS = 3


def approx_tokens(text: str) -> int:
    """Approximate the token count of a string (ceil of chars / 4)."""
    if not text:
        return 0
    return math.ceil(len(text) / CHARS_PER_TOKEN)


def block_text(block: Any) -> str:
    """Flatten one Converse content block (or any JSON-able value) into the text a model would see."""
    if isinstance(block, str):
        return block
    if not isinstance(block, dict):
        return json.dumps(block, default=str)
    if "cachePoint" in block:
        return ""
    if "text" in block:
        return str(block["text"])
    if "toolUse" in block:
        tu = block["toolUse"]
        return tu.get("name", "") + json.dumps(tu.get("input", {}), sort_keys=True)
    if "toolResult" in block:
        return "".join(block_text(c) for c in block["toolResult"].get("content", []))
    if "json" in block:
        return json.dumps(block["json"], sort_keys=True)
    if "toolSpec" in block:
        return json.dumps(block["toolSpec"], sort_keys=True)
    if "reasoningContent" in block:
        return str(block["reasoningContent"].get("reasoningText", {}).get("text", ""))
    return json.dumps(block, sort_keys=True, default=str)


def blocks_tokens(blocks: Iterable[Any]) -> int:
    return sum(approx_tokens(block_text(b)) for b in blocks)


def messages_tokens(messages: Iterable[dict[str, Any]]) -> int:
    """Approximate tokens for Converse-format messages, including per-message overhead."""
    total = 0
    for m in messages:
        content = m.get("content", [])
        if isinstance(content, str):
            content = [{"text": content}]
        total += blocks_tokens(content) + MESSAGE_OVERHEAD_TOKENS
    return total


def converse_request_tokens(request: dict[str, Any]) -> int:
    """Approximate input tokens of a Converse request: tools + system + messages."""
    tools = request.get("toolConfig", {}).get("tools", [])
    return (
        blocks_tokens(tools)
        + blocks_tokens(request.get("system", []))
        + messages_tokens(request.get("messages", []))
    )


def count_tokens_bedrock(request: dict[str, Any], model_id: str, client: Any = None) -> int:
    """Real input-token count via the Bedrock CountTokens API (free; needs bedrock:CountTokens).

    Only call this in live mode. ``request`` is a Converse-style dict with messages/system/toolConfig.
    """
    if client is None:
        import boto3

        client = boto3.client("bedrock-runtime")
    converse = {k: request[k] for k in ("messages", "system", "toolConfig") if k in request}
    return int(client.count_tokens(modelId=model_id, input={"converse": converse})["inputTokens"])

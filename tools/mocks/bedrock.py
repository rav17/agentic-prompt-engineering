"""FakeBedrockRuntime: an offline stand-in for the boto3 ``bedrock-runtime`` client.

It implements ``converse``, ``converse_stream`` and ``count_tokens`` with the real request and response
shapes. Strands ``BedrockModel``, LangChain ``ChatBedrockConverse`` and raw boto3 code can all run against
it unchanged. Each framework builds its real request, including ``cachePoint`` blocks, and the fake
simulates Bedrock prompt caching from that request:

* Content is read in Bedrock order: ``tools -> system -> messages``. Changing an earlier section changes
  every later prefix, so it misses the cache.
* A ``cachePoint`` marks a prefix. It is cacheable only when the **cumulative** prefix reaches
  ``min_cache_tokens`` (model-specific in Bedrock; 512 for current Claude 5.x models, higher for some others).
* Like Claude, each checkpoint looks back up to ``LOOKBACK_BLOCKS`` content blocks and reads the longest
  prefix an earlier request wrote. A conversation that grows turn by turn therefore reads the previous
  turn's prefix and writes only the new part.
* ``additionalModelRequestFields={"cache_control": {"type": "ephemeral"}}`` (automatic caching) adds a
  checkpoint after the last content block. It uses one of the 4 checkpoint slots.
* An entry expires ``ttl_seconds`` after its last write or hit (``"ttl": "1h"`` on a ``cachePoint`` means
  3,600 s). Longer TTLs must come before shorter ones, as in Bedrock.
* There can be at most 4 cache points per request, as in Bedrock.

Token counts are approximate (see ``tools.tokens``). Use the fake to compare designs, not to predict a bill.
"""

from __future__ import annotations

import copy
import hashlib
import json
import time
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

from botocore.exceptions import ClientError

from tools.tokens import approx_tokens, block_text, converse_request_tokens

MAX_CACHE_POINTS = 4
LOOKBACK_BLOCKS = 20
TTL_SECONDS = {"5m": 300.0, "1h": 3600.0}


@dataclass
class FakeClock:
    """Manual clock so tests can move time forward to expire cache entries."""

    now: float = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@dataclass
class CallRecord:
    request: dict[str, Any]
    usage: dict[str, int]
    response: dict[str, Any]


@dataclass
class FakeBedrockRuntime:
    """Scripted Bedrock runtime with prompt-cache simulation.

    Queue replies with ``reply_text`` / ``reply_tool_use``, or pass a ``responder(request) -> reply``.
    When nothing is queued, the reply is ``default_text``.
    """

    min_cache_tokens: int = 512
    ttl_seconds: float = 300.0
    clock: Callable[[], float] = time.monotonic
    responder: Callable[[dict[str, Any]], dict[str, Any]] | None = None
    default_text: str = "OK"
    calls: list[CallRecord] = field(default_factory=list)
    _queue: list[dict[str, Any]] = field(default_factory=list)
    _cache: dict[str, tuple[float, float]] = field(default_factory=dict)  # digest -> (expires_at, ttl)

    def reply_text(self, text: str) -> FakeBedrockRuntime:
        self._queue.append({"text": text})
        return self

    def reply_tool_use(
        self, name: str, tool_input: dict[str, Any], tool_use_id: str | None = None
    ) -> FakeBedrockRuntime:
        self._queue.append({"tool_use": {"name": name, "input": tool_input, "id": tool_use_id}})
        return self

    def converse(self, **request: Any) -> dict[str, Any]:
        reply = self._next_reply(request)
        usage = self._usage(request, reply)
        response = self._response(reply, usage)
        # Store copies: frameworks such as LangChain mutate the response dict they receive.
        self.calls.append(CallRecord(copy.deepcopy(request), usage, copy.deepcopy(response)))
        return response

    def converse_stream(self, **request: Any) -> dict[str, Any]:
        response = self.converse(**request)
        return {"stream": _EventStream(_stream_events(response))}

    def count_tokens(self, *, modelId: str, input: dict[str, Any]) -> dict[str, int]:  # noqa: A002, N803
        if "converse" in input:
            return {"inputTokens": converse_request_tokens(input["converse"])}
        body = input.get("invokeModel", {}).get("body", "")
        return {"inputTokens": approx_tokens(body if isinstance(body, str) else body.decode())}

    def install(self, client: Any) -> Any:
        """Replace the network methods of a real boto3 bedrock-runtime client with this fake."""
        client.converse = self.converse
        client.converse_stream = self.converse_stream
        client.count_tokens = self.count_tokens
        return client

    @property
    def total_usage(self) -> dict[str, int]:
        keys = ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheWriteInputTokens", "totalTokens")
        return {k: sum(c.usage.get(k, 0) for c in self.calls) for k in keys}

    def _next_reply(self, request: dict[str, Any]) -> dict[str, Any]:
        if self._queue:
            return self._queue.pop(0)
        if self.responder is not None:
            return self.responder(request)
        return {"text": self.default_text}

    def _usage(self, request: dict[str, Any], reply: dict[str, Any]) -> dict[str, int]:
        total_in = converse_request_tokens(request)
        boundaries, points = _prefix_map(request)
        if len(points) > MAX_CACHE_POINTS:
            raise _validation_error("Too many cache points (max 4).")
        ttls = [p.ttl or self.ttl_seconds for p in points]
        if any(later > earlier for earlier, later in zip(ttls, ttls[1:], strict=False)):
            raise _validation_error("Cache entries with a longer TTL must appear before shorter TTLs.")
        now = self.clock()
        self._cache = {k: v for k, v in self._cache.items() if v[0] > now}
        eligible = [p for p in points if p.tokens >= self.min_cache_tokens]
        read, hit = 0, None
        for p in eligible:
            window = boundaries[max(0, p.blocks - LOOKBACK_BLOCKS) : p.blocks + 1]
            for tokens, digest in reversed(window):
                if tokens <= read or tokens < self.min_cache_tokens:
                    break
                if digest in self._cache:
                    read, hit = tokens, digest
                    break
        write = 0
        if eligible and eligible[-1].tokens > read:
            write = eligible[-1].tokens - read
        if hit is not None:
            self._cache[hit] = (now + self._cache[hit][1], self._cache[hit][1])
        for p in eligible:
            ttl = p.ttl or self.ttl_seconds
            self._cache[p.digest] = (now + ttl, ttl)
        output = approx_tokens(_reply_text(reply))
        uncached = total_in - read - write
        return {
            "inputTokens": uncached,
            "outputTokens": output,
            "cacheReadInputTokens": read,
            "cacheWriteInputTokens": write,
            "totalTokens": uncached + output + read + write,
        }

    @staticmethod
    def _response(reply: dict[str, Any], usage: dict[str, int]) -> dict[str, Any]:
        if "tool_use" in reply:
            tu = reply["tool_use"]
            content = [
                {
                    "toolUse": {
                        "toolUseId": tu.get("id") or f"tooluse_{uuid.uuid4().hex[:12]}",
                        "name": tu["name"],
                        "input": tu["input"],
                    }
                }
            ]
            stop = "tool_use"
        else:
            content = [{"text": reply["text"]}]
            stop = reply.get("stop_reason", "end_turn")
        return {
            "output": {"message": {"role": "assistant", "content": content}},
            "stopReason": stop,
            "usage": usage,
            "metrics": {"latencyMs": 1},
            "ResponseMetadata": {"HTTPStatusCode": 200, "RequestId": "fake"},
        }


def _reply_text(reply: dict[str, Any]) -> str:
    if "tool_use" in reply:
        return reply["tool_use"]["name"] + json.dumps(reply["tool_use"]["input"])
    return reply.get("text", "")


def _validation_error(message: str) -> ClientError:
    return ClientError({"Error": {"Code": "ValidationException", "Message": message}}, "Converse")


@dataclass(frozen=True)
class _CachePoint:
    tokens: int  # cumulative prefix tokens before the checkpoint
    digest: str  # identity of that prefix
    blocks: int  # content blocks before the checkpoint
    ttl: float | None  # None = the client default


def _prefix_map(request: dict[str, Any]) -> tuple[list[tuple[int, str]], list[_CachePoint]]:
    """Return the (cumulative_tokens, digest) after each content block, and the cache points.

    Blocks are read in Bedrock order. ``boundaries[i]`` describes the prefix made of the first ``i`` blocks.
    """
    model = request.get("modelId", "")
    sequence: list[tuple[str, Any]] = []
    for tool in request.get("toolConfig", {}).get("tools", []):
        sequence.append(("tools", tool))
    for block in request.get("system", []):
        sequence.append(("system", block))
    for i, msg in enumerate(request.get("messages", [])):
        content = msg.get("content", [])
        for block in content if isinstance(content, list) else [{"text": content}]:
            sequence.append((f"msg{i}:{msg.get('role')}", block))
    hasher = hashlib.sha256(model.encode())
    boundaries = [(0, hasher.hexdigest())]
    points: list[_CachePoint] = []
    tokens = 0
    for section, block in sequence:
        if isinstance(block, dict) and "cachePoint" in block:
            ttl = TTL_SECONDS.get(block["cachePoint"].get("ttl", ""))
            points.append(_CachePoint(tokens, boundaries[-1][1], len(boundaries) - 1, ttl))
            continue
        text = block_text(block)
        tokens += approx_tokens(text)
        hasher.update(section.encode() + b"\x00" + text.encode() + b"\x00")
        boundaries.append((tokens, hasher.hexdigest()))
    automatic = request.get("additionalModelRequestFields", {}).get("cache_control")
    if automatic and len(boundaries) > 1:
        ttl = TTL_SECONDS.get(automatic.get("ttl", ""))
        points.append(_CachePoint(tokens, boundaries[-1][1], len(boundaries) - 1, ttl))
    return boundaries, points


class _EventStream:
    def __init__(self, events: Iterator[dict[str, Any]]):
        self._events = events

    def __iter__(self) -> Iterator[dict[str, Any]]:
        return self._events

    def close(self) -> None:
        self._events = iter(())


def _stream_events(response: dict[str, Any]) -> Iterator[dict[str, Any]]:
    yield {"messageStart": {"role": "assistant"}}
    for idx, block in enumerate(response["output"]["message"]["content"]):
        if "toolUse" in block:
            tu = block["toolUse"]
            yield {
                "contentBlockStart": {
                    "start": {"toolUse": {"toolUseId": tu["toolUseId"], "name": tu["name"]}},
                    "contentBlockIndex": idx,
                }
            }
            yield {
                "contentBlockDelta": {
                    "delta": {"toolUse": {"input": json.dumps(tu["input"])}},
                    "contentBlockIndex": idx,
                }
            }
        else:
            yield {"contentBlockDelta": {"delta": {"text": block["text"]}, "contentBlockIndex": idx}}
        yield {"contentBlockStop": {"contentBlockIndex": idx}}
    yield {"messageStop": {"stopReason": response["stopReason"]}}
    yield {"metadata": {"usage": response["usage"], "metrics": response["metrics"]}}


def offline_session(region_name: str = "us-east-1"):
    """A boto3 session with dummy credentials. Clients can be created; nothing is ever sent."""
    import boto3

    return boto3.session.Session(
        aws_access_key_id="offline", aws_secret_access_key="offline", region_name=region_name
    )


def fake_boto_client(fake: FakeBedrockRuntime, region_name: str = "us-east-1"):
    """A real boto3 bedrock-runtime client whose network methods are served by ``fake``."""
    return fake.install(offline_session(region_name).client("bedrock-runtime"))

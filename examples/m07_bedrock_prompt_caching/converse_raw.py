"""Compare uncached, stable cached and timestamp-broken Converse prefixes."""

from __future__ import annotations

import json
from typing import Any

from examples.m07_bedrock_prompt_caching.common import QUESTIONS, build_request, display_usage
from tools.live import is_live, load_env, model_id
from tools.live_budget import bedrock_runtime
from tools.mocks import FakeBedrockRuntime, fake_boto_client


def run(
    client: Any = None,
    *,
    cached: bool = True,
    timestamp_in_prefix: bool = False,
    questions: tuple[str, ...] = QUESTIONS,
) -> dict[str, Any]:
    """Run a small conversation using a provided client or the offline fake."""
    fake = client if isinstance(client, FakeBedrockRuntime) else None
    if client is None:
        if is_live():
            client = bedrock_runtime()
        else:
            fake = FakeBedrockRuntime()
            client = fake_boto_client(fake)

    replies = []
    for index, question in enumerate(questions):
        timestamp = f"2026-12-13T10:{index:02d}:00Z" if timestamp_in_prefix else None
        request = build_request(question, timestamp=timestamp, cached=cached)
        request["modelId"] = model_id()
        response = client.converse(**request)
        replies.append(
            {
                "text": response["output"]["message"]["content"][0].get("text", ""),
                "usage": response["usage"],
            }
        )
    return {
        "mode": "offline mock" if fake else ("live" if is_live() else "external client"),
        "cached_prefix": cached,
        "timestamp_in_prefix": timestamp_in_prefix,
        "replies": replies,
        "usage": display_usage(fake.calls) if fake else [r["usage"] for r in replies],
    }


def main() -> None:
    load_env()
    if not is_live():
        # Each variant gets its own cache to keep the comparison independent.
        variants = {
            "uncached": run(FakeBedrockRuntime(), cached=False),
            "cached": run(FakeBedrockRuntime(), cached=True),
            "timestamp breaks prefix": run(FakeBedrockRuntime(), cached=True, timestamp_in_prefix=True),
        }
        print(json.dumps(variants, indent=2))
        return
    print(json.dumps(run(), indent=2))


if __name__ == "__main__":
    main()

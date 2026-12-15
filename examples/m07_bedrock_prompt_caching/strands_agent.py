"""Strands agent with automatic Bedrock prompt caching."""

from __future__ import annotations

import json
from typing import Any

from examples.m07_bedrock_prompt_caching.common import QUESTIONS, SYSTEM_PROMPT
from tools.live import is_live, load_env, model_id
from tools.live_budget import live_meter, live_session
from tools.mocks import FakeBedrockRuntime, strands_bedrock_model


def run(fake: FakeBedrockRuntime | None = None) -> dict[str, Any]:
    from strands import Agent
    from strands.models import BedrockModel
    from strands.models.model import CacheConfig

    if fake is None and not is_live():
        fake = FakeBedrockRuntime()
    if fake is not None:
        model = strands_bedrock_model(fake, model_id(), cache_config=CacheConfig(strategy="auto"))
    else:
        model = BedrockModel(  # metered session; non-streaming so usage can be counted
            model_id=model_id(),
            boto_session=live_session(),
            streaming=False,
            cache_config=CacheConfig(strategy="auto"),
        )
    agent = Agent(
        model=model,
        system_prompt=SYSTEM_PROMPT,
        callback_handler=None,
    )
    results = [agent(question) for question in QUESTIONS]
    return {
        "mode": "offline mock" if fake else "live",
        "answers": [str(result) for result in results],
        "usage": fake.total_usage if fake else live_meter().summary(),
    }


def main() -> None:
    load_env()
    print(json.dumps(run(), indent=2))


if __name__ == "__main__":
    main()

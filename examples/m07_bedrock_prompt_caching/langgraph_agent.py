"""LangGraph create_agent with Bedrock prompt-caching middleware."""

from __future__ import annotations

import json
from typing import Any

from examples.m07_bedrock_prompt_caching.common import QUESTIONS, SYSTEM_PROMPT
from tools.live import is_live, load_env, model_id, region
from tools.live_budget import live_meter, live_session
from tools.mocks import FakeBedrockRuntime, langchain_bedrock_chat


def run(fake: FakeBedrockRuntime | None = None) -> dict[str, Any]:
    from langchain.agents import create_agent
    from langchain_aws import ChatBedrockConverse
    from langchain_aws.middleware.prompt_caching import BedrockPromptCachingMiddleware
    from langgraph.checkpoint.memory import InMemorySaver

    if fake is None and not is_live():
        fake = FakeBedrockRuntime()
    if fake is not None:
        model = langchain_bedrock_chat(fake, model_id())
    else:
        session = live_session()  # metered: every Converse call counts against the limits
        model = ChatBedrockConverse(
            model_id=model_id(),
            region_name=region(),
            client=session.client("bedrock-runtime"),
            bedrock_client=session.client("bedrock"),
        )
    agent = create_agent(
        model,
        system_prompt=SYSTEM_PROMPT,
        middleware=[BedrockPromptCachingMiddleware()],
        checkpointer=InMemorySaver(),
    )
    config = {"configurable": {"thread_id": "acme-support-demo"}}
    results = [
        agent.invoke({"messages": [{"role": "user", "content": question}]}, config) for question in QUESTIONS
    ]
    usage = [result["messages"][-1].usage_metadata for result in results]
    return {
        "mode": "offline mock" if fake else "live",
        "answers": [str(result["messages"][-1].content) for result in results],
        "usage": usage if fake else live_meter().summary(),
    }


def main() -> None:
    load_env()
    print(json.dumps(run(), indent=2, default=str))


if __name__ == "__main__":
    main()

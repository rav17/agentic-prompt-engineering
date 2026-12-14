"""The same agent with LangChain ``create_agent``, which builds and runs a LangGraph graph for you."""

from __future__ import annotations

import json
from typing import Any

from examples.m04_tool_agents.common import QUESTION, new_gateway, scripted_model, summarize
from tools.live import load_env
from tools.mocks import FakeBedrockRuntime
from workforce import prompts
from workforce.adapters import langchain_tools
from workforce.runtime import langchain_model, mode


def run(
    question: str = QUESTION, *, fake: FakeBedrockRuntime | None = None, role: str = "coordinator"
) -> dict[str, Any]:
    from langchain.agents import create_agent

    fake = fake or scripted_model()
    gateway = new_gateway(role)
    agent = create_agent(  # a compiled LangGraph graph with a model node and a tool node
        langchain_model(fake),
        tools=langchain_tools(gateway),
        system_prompt=prompts.load("coordinator"),
    )
    state = agent.invoke({"messages": [{"role": "user", "content": question}]})
    return summarize(str(state["messages"][-1].content), fake, gateway, mode(fake))


def main() -> None:
    load_env()
    print(json.dumps(run(), indent=2))


if __name__ == "__main__":
    main()

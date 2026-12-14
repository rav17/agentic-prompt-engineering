"""A tool-calling agent in Strands: system prompt + tools + the agent loop, all managed by the framework."""

from __future__ import annotations

import json
from typing import Any

from examples.m04_tool_agents.common import QUESTION, new_gateway, scripted_model, summarize
from tools.live import load_env
from tools.mocks import FakeBedrockRuntime
from workforce import prompts
from workforce.adapters import strands_tools
from workforce.runtime import mode, strands_model


def run(
    question: str = QUESTION, *, fake: FakeBedrockRuntime | None = None, role: str = "coordinator"
) -> dict[str, Any]:
    from strands import Agent

    fake = fake or scripted_model()
    gateway = new_gateway(role)
    agent = Agent(
        model=strands_model(fake),
        system_prompt=prompts.load("coordinator"),
        tools=strands_tools(gateway),  # role-based exposure: tools the user may not use are not registered
        callback_handler=None,  # no streaming print-out; we read the result object
    )
    result = agent(question)  # Strands runs the loop: model -> tool request -> your tool -> model ...
    return summarize(str(result), fake, gateway, mode(fake))


def main() -> None:
    load_env()
    print(json.dumps(run(), indent=2))


if __name__ == "__main__":
    main()

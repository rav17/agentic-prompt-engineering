"""Structured output in LangChain/LangGraph: ``response_format`` fills ``structured_response``."""

from __future__ import annotations

from examples.m04_structured_output.strands_structured import MESSAGE, SCRIPTED
from tools.live import load_env
from tools.mocks import FakeBedrockRuntime
from workforce import prompts
from workforce.models import Classification
from workforce.runtime import langchain_model


def run(message: str = MESSAGE, fake: FakeBedrockRuntime | None = None) -> Classification:
    from langchain.agents import create_agent

    if fake is None:
        fake = FakeBedrockRuntime().reply_tool_use("Classification", SCRIPTED)
    agent = create_agent(
        langchain_model(fake, small=True),
        tools=[],
        system_prompt=prompts.load("classifier"),
        response_format=Classification,
    )
    state = agent.invoke({"messages": [{"role": "user", "content": message}]})
    return state["structured_response"]


def main() -> None:
    load_env()
    print(run().model_dump_json(indent=2))


if __name__ == "__main__":
    main()

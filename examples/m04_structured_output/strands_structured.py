"""Structured output in Strands: pass a Pydantic model and read ``result.structured_output``."""

from __future__ import annotations

from tools.live import load_env
from tools.mocks import FakeBedrockRuntime
from workforce import prompts
from workforce.models import Classification
from workforce.runtime import strands_model

MESSAGE = "Send 2 welders from Pune to Houston next week."

SCRIPTED = {
    "category": "mobilization",
    "missing_fields": ["start_date", "end_date"],
    "reason": "Dates are relative; exact dates are missing.",
}


def run(message: str = MESSAGE, fake: FakeBedrockRuntime | None = None) -> Classification:
    from strands import Agent

    if fake is None:
        fake = FakeBedrockRuntime().reply_tool_use("Classification", SCRIPTED)
    agent = Agent(
        model=strands_model(fake, small=True),  # classification needs a small model, not a large one
        system_prompt=prompts.load("classifier"),
        structured_output_model=Classification,
        callback_handler=None,
    )
    result = agent(message)
    return result.structured_output


def main() -> None:
    load_env()
    print(run().model_dump_json(indent=2))


if __name__ == "__main__":
    main()

"""Do you need multiple agents? Measure the same task both ways.

Rule of thumb: start with one agent and tools. Add agents only when you have *measured* a benefit:
isolation of risky tools, independent parallel work, different models per sub-task, or a prompt that has
grown too large for one agent to follow. Each extra agent adds model calls, tokens and failure modes.
"""

from __future__ import annotations

from typing import Any

from examples.m04_multi_agent import strands_multi
from examples.m04_multi_agent.scripts import TASK, single_agent_script
from workforce import prompts
from workforce.adapters import strands_tools
from workforce.policy import Principal, ToolGateway
from workforce.runtime import strands_model

NEEDED_TOOLS = {"check_availability", "search_flights", "search_hotels"}


def single(fake=None, tool_names: set[str] | None = None) -> dict[str, Any]:
    """One agent. ``tool_names=None`` exposes every tool the role allows (the careless default)."""
    from strands import Agent

    fake = fake or single_agent_script()
    gateway = ToolGateway(Principal("demo", "coordinator"))
    agent = Agent(
        model=strands_model(fake),
        system_prompt=prompts.load("coordinator"),
        tools=strands_tools(gateway, tool_names),
        callback_handler=None,
    )
    agent(TASK)
    return {"model_calls": len(fake.calls), "usage": fake.total_usage}


def compare() -> dict[str, Any]:
    """Three designs for one task. Look at calls AND tokens: they move independently."""
    all_tools = single()
    needed_only = single(tool_names=NEEDED_TOOLS)
    multi = strands_multi.agents_as_tools()
    return {
        "single_all_tools": {
            "model_calls": all_tools["model_calls"],
            "tokens": all_tools["usage"]["totalTokens"],
        },
        "single_needed_tools": {
            "model_calls": needed_only["model_calls"],
            "tokens": needed_only["usage"]["totalTokens"],
        },
        "multi_agent": {"model_calls": multi["model_calls"], "tokens": multi["usage"]["totalTokens"]},
        "call_ratio_multi_vs_single": round(multi["model_calls"] / all_tools["model_calls"], 2),
    }


def main() -> None:
    for name, row in compare().items():
        print(f"{name:>28}: {row}")
    print(
        "Multi-agent doubles the calls (more latency). Here its tokens fall only because each worker "
        "sees fewer tool schemas. Trimming the single agent's tool list gets most of that saving for free."
    )


if __name__ == "__main__":
    main()

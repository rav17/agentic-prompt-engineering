"""Agentic patterns in Strands. The control flow is ordinary Python around small, single-purpose agents.

Strands gives you the agent loop; *you* decide how agents are chained. That keeps simple patterns simple:
a loop is a ``for``, a branch is an ``if``, parallel work is a thread pool. Reach for ``GraphBuilder`` or
``Swarm`` (see ``examples/m04_multi_agent``) only when you need their extra features.

Each function returns the result and the number of model calls it used, because calls are the cost.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

from examples.m03_patterns.common import (
    FACTS,
    FLIGHT_WORKER,
    HOTEL_WORKER,
    deterministic_route,
    parse_classification,
    scripted_roles,
    step_tool_name,
)
from tools.mocks import FakeBedrockRuntime
from workforce import prompts
from workforce.runtime import strands_model


def ask(fake: FakeBedrockRuntime, system: str, text: str, *, small: bool = False) -> str:
    """One fresh, tool-less agent with its own empty context."""
    from strands import Agent

    agent = Agent(model=strands_model(fake, small=small), system_prompt=system, callback_handler=None)
    return str(agent(text)).strip()


def route(message: str, fake: FakeBedrockRuntime) -> dict[str, Any]:
    """Routing: cheap deterministic check first, small-model classifier second."""
    shortcut = deterministic_route(message)
    if shortcut:
        return {"category": shortcut, "model_calls": 0}
    reply = ask(fake, prompts.load("classifier"), message, small=True)
    return {"category": parse_classification(reply), "model_calls": 1}


def reflect(fake: FakeBedrockRuntime, max_rounds: int = 2) -> dict[str, Any]:
    """Reflection: writer drafts, critic reviews, writer revises. The round cap bounds the cost."""
    draft = ask(fake, prompts.load("status_writer"), f"Facts: {FACTS}")
    calls, rounds = 1, 0
    for _ in range(max_rounds):
        rounds += 1
        verdict = ask(fake, prompts.load("critic"), f"Facts: {FACTS}\nDraft: {draft}", small=True)
        calls += 1
        if verdict.startswith("APPROVE"):
            break
        draft = ask(fake, prompts.load("status_writer"), f"Facts: {FACTS}\nDraft: {draft}\n{verdict}")
        calls += 1
    return {"final": draft, "rounds": rounds, "model_calls": calls}


def plan_and_execute(fake: FakeBedrockRuntime) -> dict[str, Any]:
    """Plan-and-execute: ONE model call writes the plan, plain Python runs the steps.

    Compare a ReAct agent that calls the model again after every tool result. Here the executor is
    deterministic code, so the plan costs one call no matter how many steps it has.
    """
    from workforce.policy import Principal, ToolGateway

    plan = ask(fake, prompts.load("planner"), "Send 1 welder from Pune to Houston, 2026-09-14 to 2026-09-18.")
    gateway = ToolGateway(Principal("demo", "coordinator"))
    args = {
        "check_availability": {
            "skill": "welder",
            "city": "Pune",
            "start_date": "2026-09-14",
            "end_date": "2026-09-18",
        },
        "search_flights": {"origin": "Pune", "destination": "Houston"},
        "search_hotels": {"city": "Houston"},
    }
    steps = [step_tool_name(line) for line in plan.splitlines() if line.strip()]
    outcomes = [(name, gateway.call(name, args[name]).code) for name in steps]  # unknown names raise KeyError
    return {"plan": steps, "outcomes": outcomes, "model_calls": 1}


def parallel(fake: FakeBedrockRuntime) -> dict[str, Any]:
    """Parallelization: two independent sub-tasks run at the same time and are merged in code."""
    jobs = {
        "flight": (FLIGHT_WORKER, "Options: FL-PNQ-HOU-1 1250, FL-PNQ-HOU-2 1890"),
        "hotel": (HOTEL_WORKER, "Options: HT-HOU-1 140, HT-HOU-2 210"),
    }
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        futures = {
            name: pool.submit(ask, fake, system, text, small=True) for name, (system, text) in jobs.items()
        }
        picks = {name: f.result() for name, f in futures.items()}
    return {"picks": picks, "model_calls": len(jobs)}


def main() -> None:
    fake = scripted_roles()
    print("route:", route("Send 2 welders to Houston", fake), route("Status of REQ-1001?", fake))
    print("reflect:", reflect(fake))
    print("plan-and-execute:", plan_and_execute(fake))
    print("parallel:", parallel(fake))


if __name__ == "__main__":
    main()

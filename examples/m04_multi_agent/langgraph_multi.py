"""Multi-agent shapes in LangGraph.

* **Supervisor with workers as tools**: the same shape as Strands agents-as-tools. Each worker is its own
  ``create_agent`` graph; a ``@tool`` wrapper returns only the worker's last message.
* **Handoff with ``Command``**: a node returns ``Command(goto=..., update=...)`` to choose the next node
  and to pass along only the fields the next node needs.
* **Fan-out with ``Send``**: run one node per item in parallel, then merge with a reducer.
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, Literal, TypedDict

from langgraph.types import Command, Send

from examples.m04_multi_agent.scripts import TASK, supervisor_script
from tools.mocks import FakeBedrockRuntime
from workforce import prompts
from workforce.adapters import langchain_tools
from workforce.policy import Principal, ToolGateway
from workforce.runtime import langchain_model


def supervisor_with_workers(fake: FakeBedrockRuntime | None = None) -> dict[str, Any]:
    from langchain.agents import create_agent
    from langchain_core.tools import tool

    fake = fake or supervisor_script()
    gateway = ToolGateway(Principal("demo", "coordinator"))
    availability = create_agent(
        langchain_model(fake, small=True),
        tools=langchain_tools(gateway, {"check_availability"}),
        system_prompt=prompts.load("availability_specialist"),
    )
    travel = create_agent(
        langchain_model(fake, small=True),
        tools=langchain_tools(gateway, {"search_flights", "search_hotels"}),
        system_prompt=prompts.load("travel_specialist"),
    )

    def run_worker(worker: Any, task: str) -> str:
        # Only the final message goes back. The worker's tool calls and results stay in its own context.
        return str(worker.invoke({"messages": [{"role": "user", "content": task}]})["messages"][-1].text)

    @tool
    def availability_specialist(input: str) -> str:  # noqa: A002
        """Find free employees. Input: skill, city, dates, headcount."""
        return run_worker(availability, input)

    @tool
    def travel_specialist(input: str) -> str:  # noqa: A002
        """Price flight and hotel. Input: route, headcount, nights."""
        return run_worker(travel, input)

    supervisor = create_agent(
        langchain_model(fake),
        tools=[availability_specialist, travel_specialist],
        system_prompt=prompts.load("supervisor"),
    )
    state = supervisor.invoke({"messages": [{"role": "user", "content": TASK}]})
    return {
        "answer": str(state["messages"][-1].text),
        "model_calls": len(fake.calls),
        "tools_run_by_application": [a["tool"] for a in gateway.audit],
        "usage": fake.total_usage,
    }


# --- handoff with Command ----------------------------------------------------------------------------
class HandoffState(TypedDict, total=False):
    request: str
    people: list[str]
    note: str


def handoff_graph():
    """availability -> (enough people?) -> travel, or stop. The handoff passes only ``people``."""
    from langgraph.graph import END, START, StateGraph

    gateway = ToolGateway(Principal("demo", "coordinator"))
    args = {"skill": "welder", "city": "Pune", "start_date": "2026-09-14", "end_date": "2026-09-18"}

    def availability(state: HandoffState) -> Command[Literal["travel", "__end__"]]:
        found = gateway.call("check_availability", args).data["available"]
        ids = [p["id"] for p in found]
        if not ids:
            return Command(goto=END, update={"note": "no one available: escalate"})
        return Command(goto="travel", update={"people": ids})  # handoff: choose the node, pass minimal data

    def travel(state: HandoffState) -> HandoffState:
        return {"note": f"pricing travel for {len(state['people'])} people: {', '.join(state['people'])}"}

    graph = StateGraph(HandoffState)
    graph.add_node("availability", availability)
    graph.add_node("travel", travel)
    graph.add_edge(START, "availability")
    graph.add_edge("travel", END)
    return graph.compile()


# --- fan-out with Send -------------------------------------------------------------------------------
class FanState(TypedDict, total=False):
    skills: list[str]
    counts: Annotated[list[tuple[str, int]], operator.add]  # reducer: parallel results are concatenated


def fan_out_graph():
    from langgraph.graph import END, START, StateGraph

    gateway = ToolGateway(Principal("demo", "coordinator"))

    def dispatch(state: FanState) -> list[Send]:
        return [Send("check", {"skill": s}) for s in state["skills"]]  # one parallel task per skill

    def check(task: dict[str, str]) -> FanState:
        args = {"skill": task["skill"], "city": "Pune", "start_date": "2026-09-14", "end_date": "2026-09-18"}
        return {"counts": [(task["skill"], gateway.call("check_availability", args).data["count"])]}

    graph = StateGraph(FanState)
    graph.add_node("check", check)
    graph.add_conditional_edges(START, dispatch, ["check"])
    graph.add_edge("check", END)
    return graph.compile()


def main() -> None:
    print("supervisor:", supervisor_with_workers())
    print("handoff:", handoff_graph().invoke({"request": TASK}))
    print("fan-out:", fan_out_graph().invoke({"skills": ["welder", "electrician", "crane-operator"]}))


if __name__ == "__main__":
    main()

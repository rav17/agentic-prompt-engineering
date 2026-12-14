"""The same four patterns as explicit LangGraph graphs.

LangGraph makes the *shape* of the workflow visible: nodes do work, edges decide what runs next, and a
shared state carries the data. A conditional edge is where a loop condition or a router lives. The
benefits are inspectable control flow, checkpointing and interrupts. The price is more code than a Python
``for`` loop for the same idea, so use a graph when you need those benefits.
"""

from __future__ import annotations

from typing import Any, TypedDict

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
from workforce.runtime import langchain_model


def ask(fake: FakeBedrockRuntime, system: str, text: str, *, small: bool = False) -> str:
    reply = langchain_model(fake, small=small).invoke([("system", system), ("human", text)])
    return str(reply.text).strip()


# --- routing -----------------------------------------------------------------------------------------
class RouteState(TypedDict, total=False):
    message: str
    category: str


def build_router(fake: FakeBedrockRuntime):
    from langgraph.graph import END, START, StateGraph

    def shortcut(state: RouteState) -> RouteState:
        return {"category": deterministic_route(state["message"]) or ""}

    def classify(state: RouteState) -> RouteState:
        return {
            "category": parse_classification(
                ask(fake, prompts.load("classifier"), state["message"], small=True)
            )
        }

    graph = StateGraph(RouteState)
    graph.add_node("shortcut", shortcut)
    graph.add_node("classify", classify)
    graph.add_edge(START, "shortcut")
    # The conditional edge IS the routing decision: undecided messages go to the model, others finish.
    graph.add_conditional_edges("shortcut", lambda s: END if s["category"] else "classify")
    graph.add_edge("classify", END)
    return graph.compile()


def route(message: str, fake: FakeBedrockRuntime) -> dict[str, Any]:
    before = len(fake.calls)
    out = build_router(fake).invoke({"message": message})
    return {"category": out["category"], "model_calls": len(fake.calls) - before}


# --- reflection --------------------------------------------------------------------------------------
class ReflectState(TypedDict, total=False):
    draft: str
    verdict: str
    rounds: int


def build_reflection(fake: FakeBedrockRuntime, max_rounds: int = 2):
    from langgraph.graph import END, START, StateGraph

    def write(state: ReflectState) -> ReflectState:
        extra = f"\nDraft: {state['draft']}\n{state['verdict']}" if state.get("draft") else ""
        return {"draft": ask(fake, prompts.load("status_writer"), f"Facts: {FACTS}{extra}")}

    def critique(state: ReflectState) -> ReflectState:
        verdict = ask(fake, prompts.load("critic"), f"Facts: {FACTS}\nDraft: {state['draft']}", small=True)
        return {"verdict": verdict, "rounds": state.get("rounds", 0) + 1}

    def done(state: ReflectState) -> str:
        # Stop when approved OR when the round cap is hit. Without the cap this loop could run forever.
        return END if state["verdict"].startswith("APPROVE") or state["rounds"] >= max_rounds else "write"

    graph = StateGraph(ReflectState)
    graph.add_node("write", write)
    graph.add_node("critique", critique)
    graph.add_edge(START, "write")
    graph.add_edge("write", "critique")
    graph.add_conditional_edges("critique", done)
    return graph.compile()


def reflect(fake: FakeBedrockRuntime, max_rounds: int = 2) -> dict[str, Any]:
    before = len(fake.calls)
    out = build_reflection(fake, max_rounds).invoke({})
    return {"final": out["draft"], "rounds": out["rounds"], "model_calls": len(fake.calls) - before}


# --- plan and execute --------------------------------------------------------------------------------
class PlanState(TypedDict, total=False):
    plan: list[str]
    outcomes: list[tuple[str, str]]


def build_plan_execute(fake: FakeBedrockRuntime):
    from langgraph.graph import END, START, StateGraph

    from workforce.policy import Principal, ToolGateway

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

    def plan(state: PlanState) -> PlanState:
        text = ask(
            fake, prompts.load("planner"), "Send 1 welder from Pune to Houston, 2026-09-14 to 2026-09-18."
        )
        return {"plan": [step_tool_name(line) for line in text.splitlines() if line.strip()]}

    def execute(state: PlanState) -> PlanState:  # deterministic: no model call per step
        return {"outcomes": [(name, gateway.call(name, args[name]).code) for name in state["plan"]]}

    graph = StateGraph(PlanState)
    graph.add_node("plan", plan)
    graph.add_node("execute", execute)
    graph.add_edge(START, "plan")
    graph.add_edge("plan", "execute")
    graph.add_edge("execute", END)
    return graph.compile()


def plan_and_execute(fake: FakeBedrockRuntime) -> dict[str, Any]:
    before = len(fake.calls)
    out = build_plan_execute(fake).invoke({})
    return {"plan": out["plan"], "outcomes": out["outcomes"], "model_calls": len(fake.calls) - before}


# --- parallelization ---------------------------------------------------------------------------------
class ParallelState(TypedDict, total=False):
    flight: str
    hotel: str


def build_parallel(fake: FakeBedrockRuntime):
    from langgraph.graph import END, START, StateGraph

    def flight(state: ParallelState) -> ParallelState:
        return {
            "flight": ask(fake, FLIGHT_WORKER, "Options: FL-PNQ-HOU-1 1250, FL-PNQ-HOU-2 1890", small=True)
        }

    def hotel(state: ParallelState) -> ParallelState:
        return {"hotel": ask(fake, HOTEL_WORKER, "Options: HT-HOU-1 140, HT-HOU-2 210", small=True)}

    graph = StateGraph(ParallelState)
    graph.add_node("flight", flight)
    graph.add_node("hotel", hotel)
    graph.add_edge(START, "flight")  # two edges out of START: both nodes run in the same step
    graph.add_edge(START, "hotel")
    graph.add_edge("flight", END)
    graph.add_edge("hotel", END)
    return graph.compile()


def parallel(fake: FakeBedrockRuntime) -> dict[str, Any]:
    before = len(fake.calls)
    out = build_parallel(fake).invoke({})
    return {
        "picks": {"flight": out["flight"], "hotel": out["hotel"]},
        "model_calls": len(fake.calls) - before,
    }


def main() -> None:
    fake = scripted_roles()
    print("route:", route("Send 2 welders to Houston", fake), route("Status of REQ-1001?", fake))
    print("reflect:", reflect(fake))
    print("plan-and-execute:", plan_and_execute(fake))
    print("parallel:", parallel(fake))


if __name__ == "__main__":
    main()

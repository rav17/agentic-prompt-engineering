"""Capstone, LangGraph version: the same stages as nodes in a ``StateGraph``.

What LangGraph adds over the Strands version:

* The control flow is declared as edges, so it can be inspected and drawn.
* Human approval is a real pause. The ``approval`` node calls ``interrupt()``; the graph stops, the
  checkpointer saves the state under the ``thread_id``, and :func:`resume` continues it later, even from
  another process when you use a durable checkpointer (``langgraph-checkpoint-aws``) instead of
  ``InMemorySaver``.

The stage functions are imported from :mod:`capstone.pipeline`; nodes only adapt them.
"""

from __future__ import annotations

import json
import operator
from typing import Annotated, Any, TypedDict

from capstone import pipeline as p
from capstone.scripts import SCENARIOS, fake_for
from tools.live import is_live, load_env
from tools.mocks import FakeBedrockRuntime
from workforce.policy import Principal, ToolGateway
from workforce.runtime import langchain_model, mode


class CapstoneState(TypedDict, total=False):
    message: str
    request_id: str
    model_calls: int
    outcomes: list
    category: str
    missing_fields: list[str]
    phase: str
    reply: str
    status: dict
    request: dict
    extraction_errors: list[str]
    plan: list[str]
    plan_corrected: bool
    available_ids: list[str]
    flight: dict
    hotel: dict
    failed_step: dict
    escalation_reason: str
    pending_booking: dict
    total_usd: int
    approver_role: str
    approval_error: str
    booking_id: str
    status_update: dict
    tenant: str
    user_id: str
    recalled: dict
    remembered: dict
    trace: Annotated[list[str], operator.add]  # node names in the order they ran


def make_caller(fake: FakeBedrockRuntime | None):
    def call(system: str, text: str) -> str:
        reply = langchain_model(fake).invoke([("system", system), ("human", text)])
        return str(reply.text).strip()

    return call


def build_graph(call, gateway: ToolGateway, checkpointer=None, memory: p.ProfileStore | None = None):
    """``memory`` holds durable requester facts across threads (for example ``LangGraphProfileStore``)."""
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.graph import END, START, StateGraph
    from langgraph.types import interrupt

    def node(name, fn, *, logged: bool = True):
        def run(state: CapstoneState) -> CapstoneState:
            update = p.run_stage(name, state, lambda: fn(state)) if logged else fn(state)
            return {**update, "trace": [name]}

        return run

    def out_of_scope(state):
        return {"phase": "out_of_scope", "reply": "I handle workforce mobilization requests only."}

    def ask_for_info(state):
        return {"phase": "needs_info"}

    def decide_escalation(state):
        reason = p.needs_escalation(state)
        return p.escalate(state, gateway, reason) if reason else {}

    def approval(state):
        # Pauses the graph. The payload is what your approval UI shows; resume() supplies the decision.
        decision = interrupt(
            {
                "request_id": state["request_id"],
                "booking": state["pending_booking"],
                "total_usd": state["total_usd"],
                "approver_role": state["approver_role"],
            }
        )
        approver = Principal(decision["approver_id"], decision["role"]) if decision.get("approved") else None
        # interrupt() pauses by raising, so only the booking after the decision is a logged stage.
        return p.run_stage("book", state, lambda: p.book(state, gateway, approver))

    g = StateGraph(CapstoneState)
    g.add_node("classify", node("classify", lambda s: p.classify(s, call)))
    g.add_node("out_of_scope", node("out_of_scope", out_of_scope))
    g.add_node("lookup_status", node("lookup_status", lambda s: p.lookup_status(s, gateway)))
    g.add_node("ask_for_info", node("ask_for_info", ask_for_info))
    g.add_node("recall", node("recall", lambda s: p.recall(s, memory)))
    g.add_node("extract", node("extract", lambda s: p.extract(s, call)))
    g.add_node("remember", node("remember", lambda s: p.remember(s, memory)))
    g.add_node("plan", node("plan", lambda s: p.plan(s, call)))
    g.add_node("execute", node("execute", lambda s: p.execute(s, gateway)))
    g.add_node("check_shortfall", node("check_shortfall", decide_escalation))
    g.add_node("propose_booking", node("propose_booking", lambda s: p.propose_booking(s, gateway)))
    g.add_node("approval", node("approval", approval, logged=False))
    g.add_node("report", node("report", lambda s: p.report(s, call)))

    def after_classify(s):
        if s["category"] == "out_of_scope":
            return "out_of_scope"
        if s["category"] == "status_query":
            return "lookup_status"
        return "recall"

    g.add_edge(START, "classify")
    g.add_conditional_edges("classify", after_classify)
    g.add_edge("out_of_scope", END)
    g.add_edge("lookup_status", "report")
    g.add_conditional_edges("recall", lambda s: "ask_for_info" if s["missing_fields"] else "extract")
    g.add_edge("ask_for_info", "report")
    g.add_conditional_edges("extract", lambda s: "report" if s.get("phase") == "needs_info" else "remember")
    g.add_edge("remember", "plan")
    g.add_edge("plan", "execute")
    g.add_edge("execute", "check_shortfall")
    g.add_conditional_edges(
        "check_shortfall", lambda s: "report" if s.get("phase") == "escalated" else "propose_booking"
    )
    g.add_conditional_edges(
        "propose_booking", lambda s: "approval" if s.get("phase") == "awaiting_approval" else "report"
    )
    g.add_edge("approval", "report")
    g.add_edge("report", END)
    return g.compile(checkpointer=checkpointer or InMemorySaver())


def thread_config(thread_id: str, actor_id: str | None) -> dict[str, Any]:
    """``AgentCoreMemorySaver`` needs an ``actor_id`` beside ``thread_id``; ``InMemorySaver`` ignores it."""
    configurable = {"thread_id": thread_id}
    if actor_id:
        configurable["actor_id"] = actor_id
    return {"configurable": configurable}


def start(
    graph,
    message: str,
    thread_id: str,
    *,
    user_id: str = "capstone-user",
    request_id: str = "REQ-2001",
    actor_id: str | None = None,
) -> dict[str, Any]:
    """Run until the graph finishes or pauses. ``result["__interrupt__"]`` is set when it pauses."""
    state = p.new_state(message, request_id, user_id=user_id)
    return graph.invoke(state, thread_config(thread_id, actor_id))


def resume(
    graph,
    thread_id: str,
    *,
    approved: bool,
    approver_id: str = "",
    role: str = "",
    actor_id: str | None = None,
) -> dict[str, Any]:
    from langgraph.types import Command

    decision = {"approved": approved, "approver_id": approver_id, "role": role}
    return graph.invoke(Command(resume=decision), thread_config(thread_id, actor_id))


def demo(scenario: str = "welder_houston") -> dict[str, Any]:
    fake = None if is_live() else fake_for(scenario)
    gateway = ToolGateway(Principal("capstone-user", "coordinator"))
    graph = build_graph(make_caller(fake), gateway)
    state = start(graph, SCENARIOS[scenario]["message"], thread_id=scenario)
    paused = "__interrupt__" in state
    if paused:
        payload = state["__interrupt__"][0].value
        state = resume(graph, scenario, approved=True, approver_id="lead-1", role=payload["approver_role"])
    result = p.summary(state)
    result |= {"paused_for_approval": paused, "trace": state.get("trace", []), "mode": mode(fake)}
    result["tokens"] = fake.total_usage["totalTokens"] if fake else None
    return result


def main() -> None:
    load_env()
    for scenario in ("welder_houston", "shortfall", "missing_dates"):
        print(f"\n=== {scenario} ===")
        print(json.dumps(demo(scenario), indent=2))


if __name__ == "__main__":
    main()

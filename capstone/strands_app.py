"""Capstone, Strands version: the stages run in ordinary Python, one small agent per model step.

Control flow is plain ``if`` statements, which is how Strands expects you to compose fixed workflows.
Human approval is application-level: :func:`run` returns ``phase == "awaiting_approval"`` with the
pending booking, and your UI later calls :func:`confirm` with the approver. Nothing is paused inside
the framework, so the pending state must be stored by your application (for example in DynamoDB).
"""

from __future__ import annotations

import json
from typing import Any

from capstone import pipeline as p
from capstone.scripts import SCENARIOS, fake_for
from tools.live import is_live, load_env
from tools.mocks import FakeBedrockRuntime
from workforce.policy import Principal, ToolGateway
from workforce.runtime import mode, strands_model


def make_caller(fake: FakeBedrockRuntime | None):
    """``call_model(system, text)`` backed by a fresh tool-less Strands agent per call (no shared context)."""

    def call(system: str, text: str) -> str:
        from strands import Agent

        agent = Agent(model=strands_model(fake), system_prompt=system, callback_handler=None)
        return str(agent(text)).strip()

    return call


def run(
    message: str,
    *,
    fake: FakeBedrockRuntime | None = None,
    gateway: ToolGateway | None = None,
    memory: p.ProfileStore | None = None,
    request_id: str = "REQ-2001",
) -> dict:
    gateway = gateway or ToolGateway(Principal("capstone-user", "coordinator"))
    call = make_caller(fake)
    state = p.new_state(message, request_id, user_id=gateway.principal.user_id)

    def stage(name: str, fn) -> None:
        state.update(p.run_stage(name, state, fn))

    stage("classify", lambda: p.classify(state, call))
    if state["category"] == "out_of_scope":
        stage(
            "out_of_scope",
            lambda: {"phase": "out_of_scope", "reply": "I handle workforce mobilization requests only."},
        )
        return state  # no report call: a fixed reply needs no model
    if state["category"] == "status_query":
        stage("lookup_status", lambda: p.lookup_status(state, gateway))
        stage("report", lambda: p.report(state, call))
        return state
    stage("recall", lambda: p.recall(state, memory))
    if state["missing_fields"]:
        stage("ask_for_info", lambda: {"phase": "needs_info"})
        stage("report", lambda: p.report(state, call))
        return state

    stage("extract", lambda: p.extract(state, call))
    if state.get("phase") == "needs_info":
        stage("report", lambda: p.report(state, call))
        return state
    stage("remember", lambda: p.remember(state, memory))
    stage("plan", lambda: p.plan(state, call))
    stage("execute", lambda: p.execute(state, gateway))
    reason = p.needs_escalation(state)
    if reason:
        stage("escalate", lambda: p.escalate(state, gateway, reason))
    else:
        stage("propose_booking", lambda: p.propose_booking(state, gateway))
    stage("report", lambda: p.report(state, call))
    return state


def confirm(state: dict, gateway: ToolGateway, approver: Principal | None) -> dict:
    """Called by your approval UI. ``approver=None`` means the human rejected the booking."""
    return state | p.run_stage("book", state, lambda: p.book(state, gateway, approver))


def demo(scenario: str = "welder_houston") -> dict[str, Any]:
    fake = None if is_live() else fake_for(scenario)
    gateway = ToolGateway(Principal("capstone-user", "coordinator"))
    state = run(SCENARIOS[scenario]["message"], fake=fake, gateway=gateway)
    if state.get("phase") == "awaiting_approval":
        approver = Principal("lead-1", state["approver_role"])
        state = confirm(state, gateway, approver)
    result = p.summary(state)
    result["mode"] = mode(fake)
    result["tokens"] = fake.total_usage["totalTokens"] if fake else None
    return result


def main() -> None:
    load_env()
    for scenario in ("welder_houston", "shortfall", "missing_dates"):
        print(f"\n=== {scenario} ===")
        print(json.dumps(demo(scenario), indent=2))


if __name__ == "__main__":
    main()

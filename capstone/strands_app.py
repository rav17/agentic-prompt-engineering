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


def run(message: str, *, fake: FakeBedrockRuntime | None = None, gateway: ToolGateway | None = None) -> dict:
    gateway = gateway or ToolGateway(Principal("capstone-user", "coordinator"))
    call = make_caller(fake)
    state = p.new_state(message)
    state |= p.classify(state, call)

    if state["category"] == "out_of_scope":
        state["phase"] = "out_of_scope"  # no report call: a fixed reply needs no model
        state["reply"] = "I handle workforce mobilization requests only."
        return state
    if state["category"] == "status_query":
        state |= p.lookup_status(state, gateway)
        state |= p.report(state, call)
        return state
    if state["missing_fields"]:
        state["phase"] = "needs_info"
        state |= p.report(state, call)
        return state

    state |= p.extract(state, call)
    if state.get("phase") == "needs_info":
        state |= p.report(state, call)
        return state
    state |= p.plan(state, call)
    state |= p.execute(state, gateway)
    reason = p.needs_escalation(state)
    state |= p.escalate(state, gateway, reason) if reason else p.propose_booking(state, gateway)
    state |= p.report(state, call)
    return state


def confirm(state: dict, gateway: ToolGateway, approver: Principal | None) -> dict:
    """Called by your approval UI. ``approver=None`` means the human rejected the booking."""
    return state | p.book(state, gateway, approver)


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

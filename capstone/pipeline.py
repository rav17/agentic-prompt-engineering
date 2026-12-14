"""Capstone stages, shared by the Strands and LangGraph apps.

Each stage is a plain function that reads a state dict and returns an update dict. The Strands app
calls them in ordinary Python; the LangGraph app wires the same functions into a ``StateGraph`` and
pauses for human approval with ``interrupt()``. Neither app duplicates business logic.

Stages and who does the work:

====================  ===================================  =======================
Stage                 What happens                         Model or code?
====================  ===================================  =======================
classify              category + missing fields            model (structured JSON)
lookup_status         status of an existing REQ-####       code (gateway tool)
extract               a validated ``MobilizationRequest``  model, validate-and-retry
plan                  which read-only tools to run         model, then code checks it
execute               run the plan through the gateway     code
propose_booking       cheapest option, cost, approval      code
book                  approved booking                     code (gateway enforces it)
report                requester-facing ``StatusUpdate``    model writes the summary
====================  ===================================  =======================

Design notes:

* Decisions that need no judgement (picking the cheapest flight, computing nights and cost, routing a
  shortfall to escalation) are deterministic Python. They cost no tokens and cannot hallucinate.
* State holds only what later stages need (ids and prices, not whole tool responses).
* This is deliberately one pipeline, not a multi-agent system. The task has one owner and a fixed
  order of steps; ``examples/m04_multi_agent/single_vs_multi.py`` measures what extra agents would cost.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import date
from typing import Any

from examples.m04_structured_output.validate_retry import parse_with_retry
from examples.m09_evaluation.trajectory_eval import TrajectorySpec, evaluate
from workforce import prompts
from workforce.models import Classification, MobilizationRequest, StatusUpdate
from workforce.policy import Principal, ToolGateway

CallModel = Callable[[str, str], str]  # (system prompt, user text) -> reply text
State = dict[str, Any]

READ_STEPS = ("check_availability", "search_flights", "search_hotels")
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")
_REQ_ID = re.compile(r"\bREQ-\d{4}\b")


def _json_text(raw: str) -> str:
    """Remove a Markdown code fence a model may wrap around JSON."""
    return _FENCE.sub("", raw.strip())


def new_state(message: str, request_id: str = "REQ-2001") -> State:
    """Initial state. ``request_id`` is assigned by the application, never by the model."""
    return {"message": message, "request_id": request_id, "model_calls": 0, "outcomes": []}


# --- stages -----------------------------------------------------------------------------------------
def classify(state: State, call_model: CallModel) -> State:
    raw = call_model(prompts.load("classifier"), state["message"])
    result = Classification.model_validate_json(_json_text(raw))
    return {
        "category": result.category,
        "missing_fields": result.missing_fields,
        "model_calls": state["model_calls"] + 1,
    }


def lookup_status(state: State, gateway: ToolGateway) -> State:
    """Status queries need no model at all: find the ID with a regex and call the tool."""
    match = _REQ_ID.search(state["message"])
    if not match:
        return {"phase": "needs_info", "missing_fields": ["request_id"]}
    outcome = gateway.call("get_request_status", {"request_id": match.group()})
    update: State = {"outcomes": [*state["outcomes"], ("get_request_status", outcome.code)]}
    update["status"] = outcome.data if outcome.ok else {"error": outcome.error}
    update["phase"] = "status_reported"
    return update


def extract(state: State, call_model: CallModel) -> State:
    """Turn the message into a validated request. One retry with the validation error, then stop."""
    calls = {"n": 0}

    def ask(prompt: str) -> str:
        calls["n"] += 1
        return _json_text(call_model(prompts.load("extractor"), prompt))

    outcome = parse_with_retry(ask, MobilizationRequest, state["message"], max_retries=1)
    update: State = {"model_calls": state["model_calls"] + calls["n"]}
    if outcome.value is None:
        update["phase"] = "needs_info"
        update["extraction_errors"] = outcome.errors
        return update
    update["request"] = json.loads(outcome.value.model_dump_json())
    return update


def plan(state: State, call_model: CallModel) -> State:
    """The model proposes the steps; code checks them against the allowed, required set.

    A plan that names an unknown tool or skips a required step is replaced by the default plan, and the
    correction is recorded. Never execute a plan you have not validated.
    """
    text = call_model(prompts.load("planner"), json.dumps(state["request"]))
    steps = [m.group(1) for line in text.splitlines() if (m := re.match(r"\s*\d+\.\s*([a-z_]+)", line))]
    valid = [s for s in steps if s in READ_STEPS]
    corrected = valid != list(READ_STEPS)
    return {
        "plan": list(READ_STEPS) if corrected else valid,
        "plan_corrected": corrected,
        "model_calls": state["model_calls"] + 1,
    }


def execute(state: State, gateway: ToolGateway) -> State:
    """Run the validated plan with arguments built from the extracted request."""
    req = state["request"]
    args = {
        "check_availability": {
            "skill": req["skill"],
            "city": req["origin_city"],
            "start_date": req["start_date"],
            "end_date": req["end_date"],
        },
        "search_flights": {"origin": req["origin_city"], "destination": req["destination_city"]},
        "search_hotels": {"city": req["destination_city"]},
    }
    outcomes = list(state["outcomes"])
    found: State = {}
    for step in state["plan"]:
        result = gateway.call(step, args[step])
        outcomes.append((step, result.code))
        if not result.ok:
            found["failed_step"] = {"tool": step, "error": result.error}
            break
        if step == "check_availability":
            found["available_ids"] = [p["id"] for p in result.data["available"]]
        elif step == "search_flights":
            cheapest = result.data["flights"][0]  # the tool returns flights sorted by price
            found["flight"] = {"id": cheapest["id"], "price": cheapest["price"]}
        elif step == "search_hotels":
            cheapest = result.data["hotels"][0]
            found["hotel"] = {"id": cheapest["id"], "nightly_rate": cheapest["nightly_rate"]}
    return {"outcomes": outcomes, **found}


def needs_escalation(state: State) -> str | None:
    """Why a human must take over, or ``None``. Plain Python: no model decides this."""
    if "failed_step" in state:
        return f"{state['failed_step']['tool']} failed: {state['failed_step']['error']}"
    have, want = len(state.get("available_ids", [])), state["request"]["headcount"]
    if have < want:
        return f"only {have} of {want} {state['request']['skill']}(s) available for the dates"
    return None


def escalate(state: State, gateway: ToolGateway, reason: str) -> State:
    result = gateway.call(
        "escalate_exception", {"request_id": state["request_id"], "reason": reason, "severity": "high"}
    )
    return {
        "phase": "escalated",
        "escalation_reason": reason,
        "outcomes": [*state["outcomes"], ("escalate_exception", result.code)],
    }


def booking_args(state: State) -> State:
    req = state["request"]
    nights = (date.fromisoformat(req["end_date"]) - date.fromisoformat(req["start_date"])).days
    return {
        "employee_ids": state["available_ids"][: req["headcount"]],
        "flight_id": state["flight"]["id"],
        "hotel_id": state["hotel"]["id"],
        "nights": max(nights, 1),
    }


def propose_booking(state: State, gateway: ToolGateway) -> State:
    """Price the cheapest option and ask the gateway to book it. The gateway must refuse until approved."""
    args = booking_args(state)
    per_person = state["flight"]["price"] + state["hotel"]["nightly_rate"] * args["nights"]
    total = per_person * len(args["employee_ids"])
    result = gateway.call("book_travel", args)  # expected: needs_approval
    return {
        "phase": "awaiting_approval" if result.code == "needs_approval" else "booking_error",
        "pending_booking": args,
        "total_usd": total,
        "approver_role": gateway.approvals.required_role("book_travel", args),
        "outcomes": [*state["outcomes"], ("book_travel", result.code)],
    }


def book(state: State, gateway: ToolGateway, approver: Principal | None) -> State:
    """Record the human decision. Approval is bound to the exact pending arguments."""
    if approver is None:
        return {"phase": "rejected"}
    try:
        gateway.approve("book_travel", state["pending_booking"], approver)
    except PermissionError as exc:
        return {"phase": "approval_denied", "approval_error": str(exc)}
    result = gateway.call("book_travel", state["pending_booking"])
    update: State = {"outcomes": [*state["outcomes"], ("book_travel", result.code)]}
    if result.ok:
        update["phase"] = "travel_booked"
        update["booking_id"] = result.data["booking_id"]
    else:
        update["phase"] = "booking_error"
    return update


_STATE_FOR_PHASE = {
    "needs_info": "needs_info",
    "status_reported": "planned",
    "escalated": "escalated",
    "awaiting_approval": "awaiting_approval",
    "travel_booked": "travel_booked",
}


def facts_for_report(state: State) -> State:
    """Only the facts the status writer needs. Smaller input, fewer chances to invent details."""
    keys = (
        "phase",
        "request",
        "missing_fields",
        "escalation_reason",
        "total_usd",
        "approver_role",
        "booking_id",
        "status",
    )
    return {k: state[k] for k in keys if k in state}


def report(state: State, call_model: CallModel) -> State:
    """The model writes the summary; code fixes the state, the flags and the next action."""
    phase = state.get("phase", "needs_info")
    summary = call_model(prompts.load("status_writer"), json.dumps(facts_for_report(state), default=str))
    next_action = {
        "needs_info": "Reply with: " + ", ".join(state.get("missing_fields") or ["the missing details"]),
        "awaiting_approval": f"A {state.get('approver_role', 'coordinator')} must approve the booking.",
        "escalated": "Operations will contact you about the shortfall.",
        "travel_booked": "Share the itinerary with the crew.",
        "status_reported": "No action needed.",
    }.get(phase, "Contact operations.")
    update = StatusUpdate(
        request_id=state["request_id"],
        state=_STATE_FOR_PHASE.get(phase, "escalated"),
        summary=summary.strip()[:280],
        next_action=next_action[:160],
        needs_human=phase in {"awaiting_approval", "escalated"},
    )
    return {"status_update": json.loads(update.model_dump_json()), "model_calls": state["model_calls"] + 1}


def trajectory_score(state: State) -> float | None:
    """Score the read-only tool sequence. ``None`` when the request never reached execution."""
    read = [tool for tool, _ in state["outcomes"] if tool in READ_STEPS]
    if not read:
        return None
    spec = TrajectorySpec(expected_tools=list(READ_STEPS), forbidden_tools=[], max_calls=len(READ_STEPS))
    return evaluate(read, spec).score


def summary(state: State) -> State:
    """A compact, JSON-friendly view of the final state for printing and tests."""
    keys = (
        "category",
        "phase",
        "missing_fields",
        "request",
        "plan",
        "plan_corrected",
        "outcomes",
        "pending_booking",
        "total_usd",
        "approver_role",
        "booking_id",
        "escalation_reason",
        "status_update",
        "model_calls",
    )
    out = {k: state[k] for k in keys if k in state}
    out["outcomes"] = [list(o) for o in state.get("outcomes", [])]
    out["trajectory_score"] = trajectory_score(state)
    return out

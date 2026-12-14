"""Shared pieces for the pattern examples: a role-aware scripted model and deterministic helpers.

The scripted model picks its reply from the *system prompt* it receives, so the same fake serves every
agent in a pattern and stays correct even when calls run in parallel.
"""

from __future__ import annotations

import json
import re
from typing import Any

from tools.mocks import FakeBedrockRuntime
from workforce import prompts

FACTS = "request REQ-2001: 1 welder (E100), flight FL-PNQ-HOU-1, hotel HT-HOU-1, 4 nights, total 1810 USD"

FLIGHT_WORKER = "Pick the cheapest flight id from the list you are given. Reply with the id only."
HOTEL_WORKER = "Pick the cheapest hotel id from the list you are given. Reply with the id only."

PLAN = (
    "1. check_availability: confirm a welder is free.\n"
    "2. search_flights: find the cheapest route.\n"
    "3. search_hotels: find the cheapest hotel."
)


def _text(blocks: list[dict[str, Any]]) -> str:
    return " ".join(b.get("text", "") for b in blocks if isinstance(b, dict))


def _last_user_text(request: dict[str, Any]) -> str:
    for message in reversed(request["messages"]):
        if message["role"] == "user":
            return _text(message["content"])
    return ""


def scripted_roles() -> FakeBedrockRuntime:
    """A fake model that answers according to which agent is asking.

    State is local to this call so each test gets a fresh, independent instance.
    """
    critic_calls = [0]  # list so the closure can mutate without ``nonlocal``

    def responder(request: dict[str, Any]) -> dict[str, Any]:
        system = _text(request.get("system", []))
        user = _last_user_text(request)
        if system.startswith(prompts.load("classifier")[:30]):
            if "welder" in user.lower():
                body = {"category": "mobilization", "missing_fields": [], "reason": "crew request"}
            else:
                body = {"category": "out_of_scope", "missing_fields": [], "reason": "not about mobilization"}
            return {"text": json.dumps(body)}
        if system.startswith(prompts.load("critic")[:30]):
            critic_calls[0] += 1
            return {"text": "REVISE: add the total cost." if critic_calls[0] == 1 else "APPROVE"}
        if system.startswith(prompts.load("status_writer")[:30]):
            text = "Welder E100 is planned for Houston."
            if "REVISE" in user:
                text += " Total cost: 1810 USD."
            return {"text": text}
        if system.startswith(prompts.load("planner")[:30]):
            return {"text": PLAN}
        if system == FLIGHT_WORKER:
            return {"text": "FL-PNQ-HOU-1"}
        if system == HOTEL_WORKER:
            return {"text": "HT-HOU-1"}
        return {"text": "OK"}

    return FakeBedrockRuntime(responder=responder)


REQ_ID = re.compile(r"\bREQ-\d{4}\b")


def deterministic_route(message: str) -> str | None:
    """Route obvious cases with plain Python and skip the model call entirely. ``None`` = undecided."""
    if REQ_ID.search(message):
        return "status_query"
    return None


def parse_classification(text: str) -> str:
    return str(json.loads(text)["category"])


def step_tool_name(step: str) -> str:
    """Extract the tool name from a plan line like '1. check_availability: ...'."""
    match = re.match(r"\s*\d+\.\s*([a-z_]+):", step)
    if not match:
        raise ValueError(f"cannot read a tool name from plan step: {step!r}")
    return match.group(1)

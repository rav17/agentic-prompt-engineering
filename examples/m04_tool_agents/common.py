"""Shared scenario for the tool-calling agents: one request, one scripted "model" decision path."""

from __future__ import annotations

from typing import Any

from tools.mocks import FakeBedrockRuntime
from workforce.policy import Principal, ToolGateway
from workforce.scripted import script, trajectory

QUESTION = "Send 1 welder from Pune to Houston, 2026-09-14 to 2026-09-18. Cheapest options, please."

AVAIL = {"skill": "welder", "city": "Pune", "start_date": "2026-09-14", "end_date": "2026-09-18"}

# The scripted "model" decides: check people, then flights, then hotels, then answer.
HAPPY_PATH = (
    ("tool", "check_availability", AVAIL),
    ("tool", "search_flights", {"origin": "Pune", "destination": "Houston"}),
    ("tool", "search_hotels", {"city": "Houston"}),
    (
        "text",
        "Plan: Priya Nair (E100), flight FL-PNQ-HOU-1, hotel HT-HOU-1, "
        "4 nights, total 1810 USD. Confirm to book.",
    ),
)


def scripted_model() -> FakeBedrockRuntime:
    return script(*HAPPY_PATH)


def new_gateway(role: str = "coordinator") -> ToolGateway:
    return ToolGateway(Principal(user_id="demo-user", role=role))


def summarize(answer: str, fake: FakeBedrockRuntime, gateway: ToolGateway, mode: str) -> dict[str, Any]:
    """The same result shape for both frameworks so tests and learners can compare them."""
    return {
        "mode": mode,
        "answer": answer,
        "model_calls": len(fake.calls),
        "tools_requested_by_model": [name for name, _ in trajectory(fake)],
        "tools_run_by_application": [a["tool"] for a in gateway.audit if a["ok"]],
        "usage": fake.total_usage,
    }

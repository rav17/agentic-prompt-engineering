"""Scripted model decisions for the multi-agent examples. Replies are consumed in execution order."""

from __future__ import annotations

from tools.mocks import FakeBedrockRuntime
from workforce.scripted import script

AVAIL = {"skill": "welder", "city": "Pune", "start_date": "2026-09-14", "end_date": "2026-09-18"}
TASK = "Send 1 welder from Pune to Houston, 2026-09-14 to 2026-09-18."


def supervisor_script() -> FakeBedrockRuntime:
    """Supervisor delegates twice. Each worker runs its own small tool loop. Eight model calls in total."""
    return script(
        (
            "tool",
            "availability_specialist",
            {"input": "skill=welder city=Pune 2026-09-14..2026-09-18 headcount=1"},
        ),
        ("tool", "check_availability", AVAIL),  # availability worker
        ("text", "E100 free (1 of 1 requested)"),  # availability worker answer
        ("tool", "travel_specialist", {"input": "Pune->Houston, headcount=1, nights=4"}),
        ("tool", "search_flights", {"origin": "Pune", "destination": "Houston"}),  # travel worker
        ("tool", "search_hotels", {"city": "Houston"}),
        ("text", "FL-PNQ-HOU-1, HT-HOU-1, total 1810 USD"),  # travel worker answer
        (
            "text",
            "Plan: E100, FL-PNQ-HOU-1, HT-HOU-1, 1810 USD. Awaiting human approval.",
        ),  # supervisor answer
    )


def single_agent_script() -> FakeBedrockRuntime:
    """The same task with one agent that owns all tools. Four model calls."""
    return script(
        ("tool", "check_availability", AVAIL),
        ("tool", "search_flights", {"origin": "Pune", "destination": "Houston"}),
        ("tool", "search_hotels", {"city": "Houston"}),
        ("text", "Plan: E100, FL-PNQ-HOU-1, HT-HOU-1, 1810 USD. Awaiting human approval."),
    )

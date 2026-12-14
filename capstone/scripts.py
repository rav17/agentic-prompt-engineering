"""Scripted model replies for offline capstone runs.

Each scenario lists the replies a model would give, in the order the pipeline asks for them. The
pipeline, tools, gateway and approval logic are all real; only the model's text is scripted. This proves
the application behaves correctly *given* those replies. It says nothing about how a real model replies:
run with ``PEL_LIVE=1`` for that.
"""

from __future__ import annotations

import json

from tools.mocks import FakeBedrockRuntime


def _cls(category: str, missing: list[str] | None = None) -> str:
    return json.dumps({"category": category, "missing_fields": missing or [], "reason": "scripted"})


def _req(skill: str, n: int, origin: str, dest: str, start: str, end: str) -> str:
    return json.dumps(
        {
            "skill": skill,
            "headcount": n,
            "origin_city": origin,
            "destination_city": dest,
            "start_date": start,
            "end_date": end,
        }
    )


PLAN = "1. check_availability: who is free.\n2. search_flights: route.\n3. search_hotels: stay."

SCENARIOS: dict[str, dict] = {
    "welder_houston": {
        "message": "Send 1 welder from Pune to Houston, 2026-09-14 to 2026-09-18.",
        "replies": [
            _cls("mobilization"),
            _req("welder", 1, "Pune", "Houston", "2026-09-14", "2026-09-18"),
            PLAN,
            "1 welder planned for Houston, 1810 USD total. Waiting for approval.",
        ],
    },
    "electrician_chennai": {
        "message": "We need 1 electrician from Chennai in Houston from 2026-10-01 to 2026-10-03.",
        "replies": [
            _cls("mobilization"),
            _req("electrician", 1, "Chennai", "Houston", "2026-10-01", "2026-10-03"),
            PLAN,
            "1 electrician planned for Houston. Waiting for approval.",
        ],
    },
    "big_crew_needs_manager": {
        "message": "Send 2 welders from Pune to Houston, 2026-09-14 to 2026-09-18.",
        "replies": [
            _cls("mobilization"),
            _req("welder", 2, "Pune", "Houston", "2026-09-14", "2026-09-18"),
            PLAN,
            "2 welders planned for Houston, 3620 USD total. Manager approval needed.",
        ],
    },
    "shortfall": {
        "message": "Send 3 welders from Pune to Houston, 2026-09-14 to 2026-09-18.",
        "replies": [
            _cls("mobilization"),
            _req("welder", 3, "Pune", "Houston", "2026-09-14", "2026-09-18"),
            PLAN,
            "Only 2 of 3 welders are free. Escalated to operations.",
        ],
    },
    "bad_plan": {
        "message": "Send 1 welder from Pune to Houston, 2026-09-14 to 2026-09-18.",
        "replies": [
            _cls("mobilization"),
            _req("welder", 1, "Pune", "Houston", "2026-09-14", "2026-09-18"),
            "1. book_travel: just book it.\n2. search_flights: route.",  # unsafe and incomplete
            "1 welder planned for Houston. Waiting for approval.",
        ],
    },
    "extraction_retry": {
        "message": "Send 1 welder from Pune to Houston, 2026-09-14 to 2026-09-18.",
        "replies": [
            _cls("mobilization"),
            _req("welder", 1, "Pune", "Houston", "2026-09-18", "2026-09-14"),  # dates reversed: invalid
            _req("welder", 1, "Pune", "Houston", "2026-09-14", "2026-09-18"),  # corrected after feedback
            PLAN,
            "1 welder planned for Houston. Waiting for approval.",
        ],
    },
    "returning_requester": {
        # No origin city in the message. With memory, the requester's remembered home city fills the gap.
        "message": "Send 1 welder to Houston, 2026-10-05 to 2026-10-08.",
        "replies": [
            _cls("mobilization", ["origin_city"]),
            _req("welder", 1, "Pune", "Houston", "2026-10-05", "2026-10-08"),
            PLAN,
            "1 welder planned for Houston from Pune (remembered). Waiting for approval.",
        ],
    },
    "missing_dates": {
        "message": "Send 2 welders to Houston.",
        "replies": [
            _cls("mobilization", ["origin_city", "start_date", "end_date"]),
            "Please tell me the origin city and the dates.",
        ],
    },
    "status": {
        "message": "What is the status of REQ-1001?",
        "replies": [_cls("status_query"), "REQ-1001: travel is booked for 2 welders to Houston."],
    },
    "out_of_scope": {
        "message": "What's the weather in Houston?",
        "replies": [_cls("out_of_scope")],
    },
}


def fake_for(scenario: str) -> FakeBedrockRuntime:
    fake = FakeBedrockRuntime()
    for reply in SCENARIOS[scenario]["replies"]:
        fake.reply_text(reply)
    return fake

"""Run the whole capstone flow offline: submit a request, then a second person approves it.

    python -m capstone.aws.demo

For each framework it prints what the Runtime entry point would return for the two calls, the tool calls
that went through the Gateway, and what was written to AgentCore Memory. No AWS account is used.
"""

from __future__ import annotations

import base64
import json

from capstone.aws.offline import OfflineAws
from capstone.scripts import SCENARIOS


def token_headers(subject: str, group: str) -> dict[str, str]:
    """Headers like the ones Runtime forwards after it validates a JWT (this token is unsigned)."""

    def part(data: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()

    token = f"{part({'alg': 'none'})}.{part({'sub': subject, 'cognito:groups': [group]})}.unsigned"
    return {"Authorization": f"Bearer {token}"}


def run(engine: str, scenario: str = "welder_houston") -> dict:
    aws = OfflineAws().install()
    try:
        service = aws.service(engine, scenario)
        submitted = service.handle(
            {"action": "submit", "message": SCENARIOS[scenario]["message"]},
            headers=token_headers("requester-1", "coordinator"),
            session_id="session-1",
        )
        decided = service.handle(
            {"action": "approve", "request_id": submitted["request_id"], "approved": True},
            headers=token_headers("lead-1", "coordinator"),
            session_id="session-2",
        )
        calls = [r["params"]["name"].split("___")[1] for r in aws.transport.seen]
        return {
            "engine": engine,
            "submit": {
                k: submitted.get(k) for k in ("request_id", "phase", "total_usd", "awaiting_approval")
            },
            "approve": {k: decided.get(k) for k in ("phase", "booking_id", "model_calls")},
            "gateway_calls": calls,
            "memory_events_written": aws.memory.meter.events_created,
            "bookings_in_backend": len(aws.backend.bookings),
        }
    finally:
        aws.close()


def main() -> None:
    for engine in ("strands", "langgraph"):
        print(f"\n=== {engine} ===")
        print(json.dumps(run(engine), indent=2))


if __name__ == "__main__":
    main()

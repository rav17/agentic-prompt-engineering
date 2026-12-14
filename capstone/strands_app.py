"""Capstone: Strands implementation of the workforce coordination platform.

The pipeline is defined in ``capstone/pipeline.py``. This module supplies the ``call_model``
function and runs the full pipeline with Strands ``Agent`` instances.
"""

from __future__ import annotations

import json
from typing import Any

from capstone.pipeline import run_pipeline
from tools.live import load_env
from tools.mocks import FakeBedrockRuntime
from workforce.runtime import mode, strands_model


def _make_caller(fake: FakeBedrockRuntime | None, small: bool = False):
    """Return a ``call_model(system, user) -> str`` function backed by the given fake or Bedrock."""

    def call(system: str, user: str) -> str:
        from strands import Agent

        agent = Agent(
            model=strands_model(fake, small=small),
            system_prompt=system,
            callback_handler=None,
        )
        return str(agent(user)).strip()

    return call


MOBILIZATION_REQUEST = "Send 1 welder from Pune to Houston, 2026-09-14 to 2026-09-18."
STATUS_REQUEST = "What is the status of REQ-1001?"
MISSING_REQUEST = "Send 2 welders to Houston."  # dates missing


def _scripted_fake_for(request_type: str) -> FakeBedrockRuntime:
    from workforce.scripted import script

    if request_type == "mobilization":
        plan = (
            "1. check_availability: confirm welder free.\n"
            "2. search_flights: find route.\n"
            "3. search_hotels: find hotel."
        )
        answer = (
            "Welder E100 available. Flight FL-PNQ-HOU-1 at 1250 USD. "
            "Hotel HT-HOU-1 at 140/night. Awaiting your confirmation."
        )
        return script(
            ("text", '{"category":"mobilization","missing_fields":[],"reason":"complete request"}'),
            ("text", plan),
            ("text", answer),
        )
    if request_type == "status":
        return script(
            ("text", '{"category":"status_query","missing_fields":[],"reason":"status query"}'),
        )
    # missing fields
    return script(
        (
            "text",
            '{"category":"mobilization","missing_fields":["start_date","end_date"],"reason":"dates missing"}',
        ),
    )


def run(request: str = MOBILIZATION_REQUEST, *, fake: FakeBedrockRuntime | None = None) -> dict[str, Any]:
    if fake is None:
        req_type = "mobilization" if "2026" in request else ("status" if "REQ-" in request else "missing")
        fake = _scripted_fake_for(req_type)
    result = run_pipeline(request, _make_caller(fake))
    result.total_tokens = fake.total_usage["totalTokens"]
    return {**result.to_dict(), "mode": mode(fake)}


def main() -> None:
    load_env()
    for label, request in [
        ("mobilization", MOBILIZATION_REQUEST),
        ("status query", STATUS_REQUEST),
        ("missing fields", MISSING_REQUEST),
    ]:
        print(f"\n=== {label} ===")
        print(json.dumps(run(request), indent=2))


if __name__ == "__main__":
    main()

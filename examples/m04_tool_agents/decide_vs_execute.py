"""The model decides; the application executes. A bare Converse tool loop with no agent framework.

A model never runs a tool. Its reply can contain a ``toolUse`` block: a *request* that says "please call
``book_travel`` with these arguments". Your code reads that request, decides whether to honour it, runs
the function (or refuses) and sends back a ``toolResult``. This file shows that boundary in about 40
lines, using the same gateway that the Strands and LangGraph examples use.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from tools.mocks import fake_boto_client
from workforce.adapters import DESCRIPTIONS, SCHEMAS
from workforce.policy import Principal, ToolGateway
from workforce.scripted import script

BOOK = {"employee_ids": ["E100"], "flight_id": "FL-PNQ-HOU-1", "hotel_id": "HT-HOU-1", "nights": 4}


@dataclass
class Trace:
    events: list[tuple[str, str]] = field(default_factory=list)
    answer: str = ""


def tool_config(gateway: ToolGateway) -> dict[str, Any]:
    """Only the tools this principal may use are described to the model."""
    return {
        "tools": [
            {
                "toolSpec": {
                    "name": name,
                    "description": DESCRIPTIONS[name],
                    "inputSchema": {"json": SCHEMAS[name].model_json_schema()},
                }
            }
            for name in sorted(gateway.allowed_tools())
        ]
    }


def run_loop(client: Any, gateway: ToolGateway, user_text: str, max_turns: int = 5) -> Trace:
    trace = Trace()
    messages: list[dict[str, Any]] = [{"role": "user", "content": [{"text": user_text}]}]
    for _ in range(max_turns):
        reply = client.converse(
            modelId="demo",
            messages=messages,
            system=[{"text": "You book travel."}],
            toolConfig=tool_config(gateway),
        )
        message = reply["output"]["message"]
        messages.append(message)
        requests = [b["toolUse"] for b in message["content"] if "toolUse" in b]
        if not requests:  # no request means the model is done talking
            trace.answer = "".join(b.get("text", "") for b in message["content"])
            return trace
        results = []
        for request in requests:
            trace.events.append(("model asked", f"{request['name']}({json.dumps(request['input'])})"))
            outcome = gateway.call(request["name"], request["input"])  # <- the application decides here
            trace.events.append(("application", outcome.code))
            results.append(
                {
                    "toolResult": {
                        "toolUseId": request["toolUseId"],
                        "content": [{"text": outcome.to_text()}],
                        "status": "success" if outcome.ok else "error",
                    }
                }
            )
        messages.append({"role": "user", "content": results})
    trace.answer = "(stopped: turn limit)"
    return trace


def run(role: str = "viewer") -> Trace:
    fake = script(
        ("tool", "book_travel", BOOK), ("text", "I could not book that. A human must approve it first.")
    )
    gateway = ToolGateway(Principal("demo-user", role))
    return run_loop(fake_boto_client(fake), gateway, "Book E100 to Houston for 4 nights.")


def main() -> None:
    for role in ("viewer", "coordinator"):
        trace = run(role)
        print(f"--- role: {role}")
        for who, what in trace.events:
            print(f"{who:>12}: {what}")
        print(f"      answer: {trace.answer}")


if __name__ == "__main__":
    main()

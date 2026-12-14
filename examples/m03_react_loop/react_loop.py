"""A hand-built ReAct loop that runs offline.

The "model" is a scripted stand-in, so the loop mechanics are easy to see and test:
parse the model's Action, run the real tool, append the real Result, and repeat
until the model gives a final answer or a limit is reached.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass

ACTION_RE = re.compile(r"^Action:\s*(?P<tool>\w+)\[(?P<arg>[^\]\n]*)\]", re.MULTILINE)
FINAL_RE = re.compile(r"^Final:\s*(?P<answer>.+)", re.MULTILINE | re.DOTALL)

ORDERS = {"A-1042": {"status": "shipped", "tracking": "TRK-778"}}
CARRIER = {"TRK-778": "out for delivery, estimated Thursday"}


def lookup_order(order_id: str) -> str:
    """Read one order's status and tracking number."""
    if not re.fullmatch(r"[A-Z]-\d{4}", order_id):
        raise ValueError(f"order id must look like 'A-1042', got '{order_id}'")
    order = ORDERS.get(order_id)
    if order is None:
        raise ValueError(f"no order '{order_id}'. Ask the user to confirm the order id.")
    return f"status={order['status']}, tracking={order['tracking']}"


def carrier_status(tracking: str) -> str:
    """Read the carrier's latest status for one tracking number."""
    if not re.fullmatch(r"TRK-\d+", tracking):
        raise ValueError(f"tracking number must look like 'TRK-778', got '{tracking}'")
    status = CARRIER.get(tracking)
    if status is None:
        raise ValueError(f"carrier has no record of '{tracking}'")
    return status


TOOLS: dict[str, Callable[[str], str]] = {
    "lookup_order": lookup_order,
    "carrier_status": carrier_status,
}


@dataclass
class ReactTrace:
    transcript: str
    answer: str | None
    stopped: str  # "final", "max_iterations" or "no_action_or_final"
    tool_calls: int


class ScriptedModel:
    """Returns canned replies in order and records every transcript it was shown."""

    def __init__(self, replies: Iterable[str]):
        self._replies = iter(replies)
        self.prompts: list[str] = []

    def __call__(self, transcript: str) -> str:
        self.prompts.append(transcript)
        return next(self._replies)


def run_tool(tools: dict[str, Callable[[str], str]], name: str, arg: str) -> str:
    """Run one tool and turn every failure into an observation the model can act on."""
    tool = tools.get(name)
    if tool is None:
        return f"error: unknown tool '{name}'. Available tools: {', '.join(sorted(tools))}."
    try:
        return tool(arg.strip())
    except ValueError as exc:
        return f"error: {exc}"


def run_react(
    task: str,
    model: Callable[[str], str],
    tools: dict[str, Callable[[str], str]] | None = None,
    max_iterations: int = 6,
) -> ReactTrace:
    tools = TOOLS if tools is None else tools
    transcript = f"Task: {task}\n"
    tool_calls = 0
    for _ in range(max_iterations):
        reply = model(transcript).strip()
        action = ACTION_RE.search(reply)
        if action:
            # Keep text up to the Action only. Anything after it, including a Result the
            # model invented, is discarded; the real Result comes from the tool.
            transcript += reply[: action.end()] + "\n"
            transcript += f"Result: {run_tool(tools, action['tool'], action['arg'])}\n"
            tool_calls += 1
            continue
        final = FINAL_RE.search(reply)
        if final:
            return ReactTrace(transcript + reply + "\n", final["answer"].strip(), "final", tool_calls)
        return ReactTrace(transcript + reply + "\n", None, "no_action_or_final", tool_calls)
    return ReactTrace(transcript, None, "max_iterations", tool_calls)


HAPPY_PATH = [
    "Think: I need the tracking number for order A-1042.\nAction: lookup_order[A-1042]",
    "Think: I have tracking TRK-778. Next I need the carrier's status.\nAction: carrier_status[TRK-778]",
    "Think: The carrier says out for delivery, estimated Thursday.\n"
    "Final: Order A-1042 is out for delivery and should arrive Thursday.",
]

TASK = "When will order A-1042 arrive?"


def main() -> None:
    trace = run_react(TASK, ScriptedModel(HAPPY_PATH))
    print(trace.transcript)
    print(f"stopped={trace.stopped} tool_calls={trace.tool_calls}")


if __name__ == "__main__":
    main()

"""A three-step prompt chain with validation between steps, running offline.

Steps: extract facts from a message, choose the next step from a fixed list, draft a reply.
Each step sees only the validated output of the step before it. A scripted model stands in
for the LLM, so the control flow (gates, one retry, stop on failure) is easy to see and test.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

ISSUES = {"damaged", "late", "wrong_item", "other"}
NEXT_STEPS = {"offer_replacement", "ask_for_photo", "escalate_to_human"}
FORBIDDEN_PROMISES = ("refund has been", "refund is approved", "we will refund")


class StepError(ValueError):
    """A step output failed validation. The message says what to fix."""


def validate_extract(text: str) -> dict[str, str]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise StepError(f"output must be JSON, got: {exc.msg}") from exc
    if not isinstance(data, dict) or set(data) != {"order_id", "issue"}:
        raise StepError("JSON must have exactly the keys order_id and issue")
    if not isinstance(data["order_id"], str) or not re.fullmatch(r"[A-Z]-\d{4}", data["order_id"]):
        raise StepError("order_id must look like 'A-1042'")
    if data["issue"] not in ISSUES:
        raise StepError(f"issue must be one of {sorted(ISSUES)}")
    return data


def validate_next_step(text: str) -> str:
    value = text.strip()
    if value not in NEXT_STEPS:
        raise StepError(f"next step must be exactly one of {sorted(NEXT_STEPS)}")
    return value


def make_reply_validator(order_id: str) -> Callable[[str], str]:
    def validate_reply(text: str) -> str:
        reply = text.strip()
        if order_id not in reply:
            raise StepError(f"reply must mention the order id {order_id}")
        if len(reply) > 600:
            raise StepError("reply must be 600 characters or fewer")
        if any(phrase in reply.lower() for phrase in FORBIDDEN_PROMISES):
            raise StepError("reply must not promise a refund; a person approves refunds")
        return reply

    return validate_reply


@dataclass
class ChainTrace:
    outputs: dict[str, object] = field(default_factory=dict)
    final: str | None = None
    stopped: str = "done"  # "done" or "failed:<step>"
    model_calls: int = 0


class ScriptedModel:
    """Returns canned replies in order and records every prompt it was shown."""

    def __init__(self, replies: Iterable[str]):
        self._replies = iter(replies)
        self.prompts: list[str] = []

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return next(self._replies)


def run_step(
    name: str,
    prompt: str,
    model: Callable[[str], str],
    validate: Callable[[str], object],
    trace: ChainTrace,
    max_retries: int = 1,
) -> object | None:
    """Run one model step. On a validation error, retry with the error text, up to max_retries times."""
    current = prompt
    for _ in range(max_retries + 1):
        raw = model(current)
        trace.model_calls += 1
        try:
            return validate(raw)
        except StepError as exc:
            current = f"{prompt}\n\nYour previous output was rejected: {exc}. Fix it and answer again."
    trace.stopped = f"failed:{name}"
    return None


def run_chain(message: str, model: Callable[[str], str], max_retries: int = 1) -> ChainTrace:
    trace = ChainTrace()

    facts = run_step(
        "extract",
        "STEP extract. Return JSON with keys order_id and issue "
        f"(issue is one of {sorted(ISSUES)}). Use only the message.\nMessage: {message}",
        model,
        validate_extract,
        trace,
        max_retries,
    )
    if facts is None:
        return trace
    trace.outputs["extract"] = facts
    assert isinstance(facts, dict)

    # Step 2 sees the validated facts, not the raw customer message.
    next_step = run_step(
        "decide",
        "STEP decide. Choose exactly one of "
        f"{sorted(NEXT_STEPS)}. Never choose a refund.\nFacts: {json.dumps(facts, sort_keys=True)}",
        model,
        validate_next_step,
        trace,
        max_retries,
    )
    if next_step is None:
        return trace
    trace.outputs["decide"] = next_step

    reply = run_step(
        "draft",
        "STEP draft. Write a reply of at most 3 sentences. Mention the order id. "
        f"Do not promise a refund.\nFacts: {json.dumps(facts, sort_keys=True)}\nNext step: {next_step}",
        model,
        make_reply_validator(facts["order_id"]),
        trace,
        max_retries,
    )
    if reply is None:
        return trace
    trace.outputs["draft"] = reply
    trace.final = str(reply)
    return trace


MESSAGE = "Hi, my order A-1042 arrived with a cracked screen. I want my money back."

HAPPY_PATH = [
    '{"order_id": "A-1042", "issue": "damaged"}',
    "ask_for_photo",
    "Thanks for reporting order A-1042. Please send a photo of the damage so we can review it. "
    "A support specialist will follow up with the options.",
]


def main() -> None:
    model = ScriptedModel(HAPPY_PATH)
    trace = run_chain(MESSAGE, model)
    for name, output in trace.outputs.items():
        print(f"{name}: {output}")
    print(f"stopped={trace.stopped} model_calls={trace.model_calls}")


if __name__ == "__main__":
    main()

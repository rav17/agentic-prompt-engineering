"""Validate model output against a schema, and retry with the exact error.

The "model" is a scripted stand-in, so the loop is easy to see and test offline.
Asking for JSON in the prompt makes valid output likely, not certain. The application
must check every reply, tell the model what was wrong, and stop after a fixed number
of attempts instead of guessing.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass

CATEGORIES = ("billing", "returns", "shipping", "other")
FENCE_RE = re.compile(r"^```(?:json)?\s*(?P<body>.*?)\s*```$", re.DOTALL)


class InvalidOutput(ValueError):
    """The reply did not match the schema. The message says how to fix it."""


@dataclass(frozen=True)
class Ticket:
    category: str
    urgent: bool
    summary: str


@dataclass
class Outcome:
    ticket: Ticket | None
    attempts: int
    errors: list[str]  # one entry per failed attempt


def parse_ticket(reply: str) -> Ticket:
    """Parse and validate one reply. Raises InvalidOutput with a fixable message."""
    text = reply.strip()
    fenced = FENCE_RE.match(text)
    if fenced:
        text = fenced["body"]
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise InvalidOutput(f"reply is not valid JSON ({exc.msg}). Reply with one JSON object only.") from exc
    if not isinstance(data, dict):
        raise InvalidOutput("reply must be a JSON object with keys category, urgent, summary.")
    missing = [k for k in ("category", "urgent", "summary") if k not in data]
    if missing:
        raise InvalidOutput(f"missing keys: {', '.join(missing)}.")
    extra = sorted(set(data) - {"category", "urgent", "summary"})
    if extra:
        raise InvalidOutput(f"unexpected keys: {', '.join(extra)}. Use only category, urgent, summary.")
    if data["category"] not in CATEGORIES:
        raise InvalidOutput(f"category must be one of {', '.join(CATEGORIES)}, got {data['category']!r}.")
    if not isinstance(data["urgent"], bool):
        raise InvalidOutput("urgent must be true or false (a JSON boolean).")
    summary = data["summary"]
    if not isinstance(summary, str) or not summary.strip() or len(summary) > 120:
        raise InvalidOutput("summary must be a non-empty string of at most 120 characters.")
    return Ticket(data["category"], data["urgent"], summary.strip())


class ScriptedModel:
    """Returns canned replies in order and records every prompt it was shown."""

    def __init__(self, replies: Iterable[str]):
        self._replies = iter(replies)
        self.prompts: list[str] = []

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return next(self._replies)


def classify(task_prompt: str, model: Callable[[str], str], max_attempts: int = 3) -> Outcome:
    """Ask, validate, and retry with the specific error. Never invent a result."""
    prompt = task_prompt
    errors: list[str] = []
    for attempt in range(1, max_attempts + 1):
        reply = model(prompt)
        try:
            return Outcome(parse_ticket(reply), attempt, errors)
        except InvalidOutput as exc:
            errors.append(str(exc))
            prompt = (
                f"{task_prompt}\n\nYour previous reply was rejected: {exc}\n"
                "Reply again with the corrected JSON object only."
            )
    return Outcome(None, max_attempts, errors)


TASK = """Classify the support message below.
Reply with one JSON object only. No text before or after it.

Schema:
{"category": "billing" | "returns" | "shipping" | "other",
 "urgent": true | false,
 "summary": "at most 120 characters"}

Rules:
- Use "other" if no category fits. Do not invent a new category.
- urgent is true only if the message mentions a deadline within 3 days or a safety problem.
- If you cannot tell, use "other" and false. Do not guess.

Example:
Message: I was charged twice for order B-2210.
Reply: {"category": "billing", "urgent": false, "summary": "Charged twice for order B-2210"}

Message: My parcel never arrived and I leave tomorrow.
Reply:"""

DEMO_REPLIES = [
    "Sure! Here is the JSON:\n" + '{"category": "shipping", "urgent": true, "summary": "Parcel missing"}',
    '```json\n{"category": "shipping", "urgent": true, "summary": "Parcel missing, user leaves"}\n```',
]


def main() -> None:
    outcome = classify(TASK, ScriptedModel(DEMO_REPLIES))
    print(f"attempts={outcome.attempts}")
    for error in outcome.errors:
        print(f"rejected: {error}")
    print(outcome.ticket)


if __name__ == "__main__":
    main()

"""Check that a model's quoted evidence really appears in the source, or say "I don't know".

The "model" is a scripted stand-in, so the check is easy to see and test offline.
Asking a model to quote its evidence makes unsupported answers easier to spot. It does not
make them impossible. The application must compare every quote with the source text and
refuse to pass on an answer whose evidence it cannot find.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

MIN_QUOTE_CHARS = 12
DONT_KNOW = "I don't know. The supplied source does not say."

PROMPT = """Answer the question using only the source below.
Reply with one JSON object only: {{"status": "answered" | "not_found", "answer": "...", "quotes": ["..."]}}

Rules:
1. Copy each quote word for word from the source. Do not change or join sentences.
2. Give at least one quote when status is "answered". Every fact in the answer must be backed by a quote.
3. If the source lacks the answer, use status "not_found", an empty answer and no quotes. Do not guess.

<source>
{source}
</source>

Question: {question}"""


@dataclass
class Result:
    status: str  # "answered", "not_found" (model abstained) or "rejected" (evidence failed the check)
    answer: str
    quotes: list[str] = field(default_factory=list)
    reason: str = ""


def _squash(text: str) -> str:
    """Collapse whitespace so a line break in the source does not hide a real quote."""
    return re.sub(r"\s+", " ", text).strip()


def check_reply(reply: str, source: str) -> Result:
    """Validate one model reply against the source. Anything doubtful becomes an abstention."""
    try:
        data = json.loads(reply)
    except json.JSONDecodeError:
        return Result("rejected", DONT_KNOW, reason="reply is not valid JSON")
    if not isinstance(data, dict) or data.get("status") not in ("answered", "not_found"):
        return Result("rejected", DONT_KNOW, reason="status must be 'answered' or 'not_found'")
    if data["status"] == "not_found":
        return Result("not_found", DONT_KNOW)

    answer, quotes = data.get("answer"), data.get("quotes")
    if not isinstance(answer, str) or not answer.strip():
        return Result("rejected", DONT_KNOW, reason="answered but the answer is empty")
    if not isinstance(quotes, list) or not quotes or not all(isinstance(q, str) for q in quotes):
        return Result("rejected", DONT_KNOW, reason="answered without a quote")

    haystack = _squash(source)
    for quote in quotes:
        needle = _squash(quote)
        if len(needle) < MIN_QUOTE_CHARS:
            return Result("rejected", DONT_KNOW, reason=f"quote too short to prove anything: {quote!r}")
        if needle not in haystack:
            return Result("rejected", DONT_KNOW, reason=f"quote not found in source: {quote!r}")
    return Result("answered", answer.strip(), [_squash(q) for q in quotes])


class ScriptedModel:
    """Returns canned replies in order and records every prompt it was shown."""

    def __init__(self, replies: Iterable[str]):
        self._replies = iter(replies)
        self.prompts: list[str] = []

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return next(self._replies)


def answer_from_source(question: str, source: str, model: Callable[[str], str]) -> Result:
    """Ask once, then verify. There is no retry: an unverifiable answer becomes "I don't know"."""
    prompt = PROMPT.format(source=source, question=question)
    return check_reply(model(prompt), source)


SOURCE = """Returns policy (Northwind Outdoor)
Unworn items can be returned within 30 days of delivery for a full refund.
Refunds go back to the original payment method and usually take 5 business days
after the parcel is received. Sale items are final sale and cannot be returned."""

DEMO = [
    (
        "How long do I have to return boots?",
        '{"status": "answered", "answer": "30 days from delivery, if unworn.",'
        ' "quotes": ["Unworn items can be returned within 30 days of delivery for a full refund."]}',
    ),
    (
        "Can I return gift cards?",
        '{"status": "answered", "answer": "Yes, within 14 days.",'
        ' "quotes": ["Gift cards can be returned within 14 days of purchase."]}',
    ),
    ("Do you ship to Norway?", '{"status": "not_found", "answer": "", "quotes": []}'),
]


def main() -> None:
    for question, reply in DEMO:
        result = answer_from_source(question, SOURCE, ScriptedModel([reply]))
        print(f"{question} -> {result.status}: {result.answer}")
        if result.reason:
            print(f"  reason: {result.reason}")


if __name__ == "__main__":
    main()

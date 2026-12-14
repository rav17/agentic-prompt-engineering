"""Compact an agent's history and keep the facts later steps need, offline.

``compact`` replaces old messages with a summary once the history passes a token trigger. A summarizer
(a model call in production, a scripted function here) writes the summary. Because a summarizer can drop
facts, the caller passes a list of ``Pin`` objects. After summarizing, the code checks each pin and
restores any that the summary lost. That check is code, so it does not depend on the model remembering.

The scenario is the support session from ``examples.m05_context_budget``. Counts are **approx.**
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from examples.m05_context_budget.context_budget import CONVERSATION, build_spec, user_message_count
from tools.token_budget import Ledger, ledger_from_spec
from tools.tokens import approx_tokens, messages_tokens

Message = dict[str, str]
Summarizer = Callable[[list[Message]], str]


@dataclass(frozen=True)
class Pin:
    """A fact later steps need. ``key`` is searched for in the summary. ``line`` is restored if missing."""

    key: str
    line: str


@dataclass
class Compaction:
    history: list[Message]
    pending: str
    compacted: bool
    restored: list[str] = field(default_factory=list)
    tokens_before: int = 0
    tokens_after: int = 0


SESSION_NOTES = """# Session notes: refund for customer C-2291
updated: after call 4
## Goal
Refund every delayed order that qualifies. Do not submit until the customer confirms.
## Constraints (user's words)
- "only ever refund me to the original payment method, never store credit" (call 1)
## Facts (id | value | source)
- C-2291 | customer Dana Whitfield | user, call 1
- B-7731 | laptop stand, EUR 49.90, delayed 21 days | lookup_orders
- B-7742 | USB hub, EUR 24.00, delayed 16 days | lookup_orders
- B-7755 | desk lamp, EUR 31.50, delayed 6 days | lookup_orders
- policy | delayed more than 14 days = full refund | system prompt
## Decisions
- none yet
## Next step
Answer whether B-7731 is eligible (21 days is more than 14), then ask for confirmation.
## Pointers
- full order list: lookup_orders(customer_id=C-2291, since=2026-01-01), 58 orders"""

PINS = [
    Pin("C-2291", "Customer ID: C-2291."),
    Pin(
        "original payment method",
        "Customer constraint: refund to the original payment method only. No store credit.",
    ),
    Pin("B-7731", "Order B-7731: laptop stand, EUR 49.90, delayed 21 days."),
    Pin("B-7742", "Order B-7742: USB hub, EUR 24.00, delayed 16 days."),
    Pin("B-7755", "Order B-7755: desk lamp, EUR 31.50, delayed 6 days."),
]

GOOD_SUMMARY = (
    "Customer Dana Whitfield, ID C-2291. Constraint from the customer: refund to the original payment "
    "method only, never store credit.\n"
    "lookup_orders found 58 orders since 2026-01-01. Delayed: B-7731 (laptop stand, EUR 49.90, 21 days), "
    "B-7742 (USB hub, EUR 24.00, 16 days), B-7755 (desk lamp, EUR 31.50, 6 days).\n"
    "Policy: delayed more than 14 days qualifies for a full refund. No refund has been submitted."
)

LOSSY_SUMMARY = "The customer asked about a late order. 58 orders were found and some are delayed."


def scripted_summarizer(older: list[Message]) -> str:
    """Stands in for a model call that follows a good summary instruction."""
    return GOOD_SUMMARY


def lossy_summarizer(older: list[Message]) -> str:
    """Stands in for a model call that drops the IDs and the customer's constraint."""
    return LOSSY_SUMMARY


def notes_summarizer(older: list[Message]) -> str:
    """Uses the structured notes as the carried-over state instead of a prose summary."""
    return SESSION_NOTES


def _split_tail(history: list[Message], keep_last: int, max_keep_tokens: int) -> int:
    """Index where the verbatim tail starts. The tail starts on a user message and holds no huge message."""
    start = len(history)
    while start > 0 and len(history) - start < keep_last:
        if approx_tokens(history[start - 1]["content"]) > max_keep_tokens:
            break
        start -= 1
    while start < len(history) and history[start]["role"] != "user":
        start += 1
    return start


def compact(
    history: list[Message],
    pending: str,
    summarizer: Summarizer,
    pins: list[Pin],
    *,
    trigger_tokens: int = 2000,
    keep_last: int = 2,
    max_keep_tokens: int = 500,
) -> Compaction:
    """Summarize old messages when the history is over ``trigger_tokens``.

    The newest ``keep_last`` messages stay verbatim, except any message larger than ``max_keep_tokens``
    (such as a big tool result), which is summarized instead. The summary is folded into the first
    retained user message, or into the pending user message when nothing is retained. Roles still alternate.
    """
    before = messages_tokens(history)
    if before <= trigger_tokens:
        return Compaction(history, pending, False, [], before, before)
    split = _split_tail(history, keep_last, max_keep_tokens)
    older, tail = history[:split], history[split:]
    if not older:
        return Compaction(history, pending, False, [], before, before)

    summary = summarizer(older).strip()
    restored = [pin.line for pin in pins if pin.key.lower() not in summary.lower()]
    if restored:
        summary += "\nPinned facts restored by code:\n" + "\n".join(f"- {line}" for line in restored)
    block = f"<conversation_summary>\n{summary}\n</conversation_summary>"

    if tail:
        new_history = [{"role": "user", "content": f"{block}\n\n{tail[0]['content']}"}, *tail[1:]]
        new_pending = pending
    else:
        new_history = []
        new_pending = f"{block}\n\n{pending}"
    return Compaction(new_history, new_pending, True, restored, before, messages_tokens(new_history))


@dataclass
class CallRecord:
    call: int
    input_tokens: int
    compacted: bool
    restored: int


def _ledger(history: list[Message], pending: str, call: int) -> Ledger:
    return ledger_from_spec(build_spec(history, pending, name=f"call {call}"))


def run_session(
    summarizer: Summarizer | None,
    pins: list[Pin] | None = None,
    conversation: list[Message] = CONVERSATION,
    **options: int,
) -> list[CallRecord]:
    """Replay the scripted conversation. With a summarizer, compact before each call when needed."""
    state: list[Message] = []
    records: list[CallRecord] = []
    for call in range(1, user_message_count(conversation) + 1):
        index = 2 * (call - 1)
        pending = conversation[index]["content"]
        compacted, restored = False, 0
        if summarizer is not None:
            result = compact(state, pending, summarizer, pins or [], **options)
            state, pending, compacted, restored = (
                result.history,
                result.pending,
                result.compacted,
                len(result.restored),
            )
        records.append(CallRecord(call, _ledger(state, pending, call).input_tokens, compacted, restored))
        state = [*state, {"role": "user", "content": pending}]
        if index + 1 < len(conversation):
            state.append(conversation[index + 1])
    return records


def main() -> None:
    baseline = run_session(None)
    compacted = run_session(scripted_summarizer, PINS)
    print("call | baseline | compacted")
    for before, after in zip(baseline, compacted, strict=True):
        note = "  <- compacted" if after.compacted else ""
        print(f"{before.call:>4} | {before.input_tokens:>8} | {after.input_tokens:>9}{note}")
    print(
        "session input total (approx.):",
        sum(r.input_tokens for r in baseline),
        "->",
        sum(r.input_tokens for r in compacted),
    )


if __name__ == "__main__":
    main()

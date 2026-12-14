"""Just-in-time retrieval tools, offline: IDs and previews first, full text only on request.

``search`` returns a short index (id, title, preview, size). ``fetch`` returns one document, capped in size,
with a notice and the next offset when the text is cut. Both take the caller from the application, never from
the model, so one customer cannot read another customer's records by guessing an ID.

The scenario is the support session from ``examples.m05_context_budget``. Counts are **approx.**
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from examples.m05_context_budget.context_budget import (
    CONVERSATION,
    TOOLS,
    build_spec,
    order_records,
    user_message_count,
)
from tools.token_budget import ledger_from_spec
from tools.tokens import approx_tokens

HARD_CAP_CHARS = 1200  # the application's limit. The model may ask for less, never for more.
PREVIEW_CHARS = 70


@dataclass(frozen=True)
class Doc:
    doc_id: str
    title: str
    owner: str  # a customer id, or "public"
    text: str


POLICY_TEXT = "\n\n".join(
    [
        "Refunds for delayed orders. An order counts as delayed when the carrier has not delivered it by "
        "the promised date. The delay is measured in whole days from the promised date.",
        "Full refund. An order delayed more than 14 days qualifies for a full refund of the item price. "
        "Shipping fees are refunded in the same payment.",
        "Partial delays. An order delayed 14 days or fewer does not qualify yet. The customer can ask again "
        "when the delay passes 14 days, or keep waiting for delivery.",
        "Refund method. Refunds go to the payment method on the order unless the customer asks for another "
        "method that we offer. A customer's written instruction about the method is kept on the case.",
        "Confirmation. Before submitting a refund, state each order id and amount and ask the customer to "
        "confirm. Do not submit a refund that the customer has not confirmed.",
        "Multiple orders. Each order is refunded on its own. One confirmation number covers the batch.",
        "Lost parcels. If the carrier marks a parcel lost, the order qualifies at once, whatever the delay.",
        "Damaged items. Damaged items follow the returns policy, not this one. Ask for a photo first.",
        "Escalation. Refunds above the agent limit go to a human reviewer. The agent must say so and stop.",
        "Records. Keep the order id, amount, method and confirmation number on the case for audit.",
    ]
)


def _preview(line: str) -> str:
    """Status, delay and price from an order line."""
    fields = [f.strip() for f in line.split("|")]
    return f"{fields[5]}, {fields[6]}, {fields[4]}"


def build_docs() -> dict[str, Doc]:
    docs = {
        order_id: Doc(order_id, f"Order {order_id} ({line.split('|')[2].strip()})", "C-2291", line)
        for order_id, line in order_records().items()
    }
    docs["B-9001"] = Doc(
        "B-9001",
        "Order B-9001 (garden hose)",
        "C-5000",
        "B-9001 | 2026-02-02 | garden hose | qty 1 | EUR 18.00 | delayed | delay_days=30 | TRK-9001 | "
        "ship_to Elm Road 9, Leeds",
    )
    docs["POL-REFUND"] = Doc("POL-REFUND", "Refund policy for delayed orders", "public", POLICY_TEXT)
    return docs


DOCS = build_docs()


def _readable(doc: Doc, caller: str) -> bool:
    return doc.owner in (caller, "public")


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9-]+", text.lower()))


def search(query: str, caller: str, limit: int = 5, docs: dict[str, Doc] | None = None) -> str:
    """Return up to ``limit`` matches as ``id | title | preview | size``. No full text."""
    docs = DOCS if docs is None else docs
    limit = max(1, min(limit, 10))
    wanted = _words(query)
    scored = []
    for doc in docs.values():
        if not _readable(doc, caller):
            continue
        score = len(wanted & _words(doc.title + " " + doc.text))
        if score:
            scored.append((score, doc))
    if not scored:
        return f"error: no matches for '{query}'. Try fewer or different words."
    scored.sort(key=lambda item: (-item[0], item[1].doc_id))
    shown = scored[:limit]
    lines = [f"{len(scored)} matches, showing {len(shown)}. Call fetch(doc_id) for the full text."]
    for _, doc in shown:
        preview = _preview(doc.text) if doc.doc_id.startswith("B-") else doc.text[:PREVIEW_CHARS] + "..."
        lines.append(f"{doc.doc_id} | {doc.title} | {preview} | ~{approx_tokens(doc.text)} tokens")
    return "\n".join(lines)


def fetch(
    doc_id: str,
    caller: str,
    offset: int = 0,
    max_chars: int = HARD_CAP_CHARS,
    docs: dict[str, Doc] | None = None,
) -> str:
    """Return one capped slice of one document. The application's cap wins over the model's request."""
    docs = DOCS if docs is None else docs
    doc = docs.get(doc_id)
    if doc is None or not _readable(doc, caller):
        # Same message for "missing" and "not yours", so the reply does not reveal that an id exists.
        return f"error: no document '{doc_id}' available. Use search to find valid ids."
    if offset < 0 or offset >= len(doc.text):
        return f"error: offset {offset} is outside this document (length {len(doc.text)} characters)."
    size = max(1, min(max_chars, HARD_CAP_CHARS))
    end = min(offset + size, len(doc.text))
    header = f'<document id="{doc.doc_id}" chars="{offset}-{end} of {len(doc.text)}">'
    body = f"{header}\n{doc.text[offset:end]}\n</document>"
    if end < len(doc.text):
        left = len(doc.text) - end
        body += f"\n[truncated: {left} more characters. Call fetch('{doc_id}', offset={end}) to read on.]"
    return body


JIT_TOOLS: list[dict[str, Any]] = [
    {
        "name": "search",
        "description": "Find orders and policy documents. Returns ids, titles, short previews, sizes.",
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "Short search phrase."}},
                "required": ["query"],
            }
        },
    },
    {
        "name": "fetch",
        "description": "Read one document by id. Long documents are cut. The reply says how to read on.",
        "inputSchema": {
            "json": {
                "type": "object",
                "properties": {
                    "doc_id": {"type": "string", "description": "An id returned by search."},
                    "offset": {"type": "integer", "description": "Start character. Default 0."},
                },
                "required": ["doc_id"],
            }
        },
    },
    TOOLS[2],  # submit_refund is unchanged
]


def jit_conversation(caller: str = "C-2291") -> list[dict[str, str]]:
    """The same session, but u3 is a search index instead of the full 58-order tool result."""
    conversation = [dict(m) for m in CONVERSATION]
    conversation[3] = {"role": "assistant", "content": "Calling search(query='delayed')."}
    conversation[4] = {"role": "user", "content": "Tool result (search):\n" + search("delayed", caller)}
    conversation[5] = {
        "role": "assistant",
        "content": "Three orders are delayed. The laptop stand is order B-7731, delayed 21 days, EUR 49.90. "
        "The others are B-7742 (USB hub, 16 days) and B-7755 (desk lamp, 6 days).",
    }
    return conversation


def per_call_inputs_jit(conversation: list[dict[str, str]] | None = None) -> list[int]:
    conversation = jit_conversation() if conversation is None else conversation
    inputs = []
    for call in range(1, user_message_count(conversation) + 1):
        index = 2 * (call - 1)
        spec = build_spec(
            conversation[:index], conversation[index]["content"], name=f"call {call}", tools=JIT_TOOLS
        )
        inputs.append(ledger_from_spec(spec).input_tokens)
    return inputs


def main() -> None:
    print(search("delayed", "C-2291"))
    print()
    print(fetch("B-7731", "C-2291"))
    print()
    print(fetch("POL-REFUND", "C-2291", max_chars=5000))
    print()
    print(fetch("B-9001", "C-2291"))
    print()
    print("input tokens per call, with search + fetch (approx.):", per_call_inputs_jit())


if __name__ == "__main__":
    main()

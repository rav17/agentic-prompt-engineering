"""A confirmation gate for consequential tool calls.

The model can ask for any tool, but a consequential tool only runs when the application passes an
approval token. The token is created by the application after a person approves, it is bound to the
exact tool and arguments that were shown to that person, and it works once. The model never sees the
token, and a token supplied inside the model's arguments is rejected.

No model, no network. A scripted sequence of tool requests stands in for the model.
"""

from __future__ import annotations

import json
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field

ORDERS = {
    "A-1042": {"status": "shipped"},
    "B-2210": {"status": "processing"},
}

CONSEQUENTIAL = {"cancel_order"}


def lookup_order(order_id: str) -> str:
    """Read-only. Safe to run without confirmation."""
    order = ORDERS.get(order_id)
    if order is None:
        return f"error: no order '{order_id}'. Order ids look like 'A-1042'."
    return f"{order_id}: status={order['status']}"


def cancel_order(order_id: str) -> str:
    """Consequential. Changes shared state, so it needs a human decision."""
    order = ORDERS.get(order_id)
    if order is None:
        return f"error: no order '{order_id}'. Order ids look like 'A-1042'."
    if order["status"] == "cancelled":
        return f"{order_id} was already cancelled."
    order["status"] = "cancelled"
    return f"{order_id} cancelled."


TOOLS: dict[str, Callable[..., str]] = {"lookup_order": lookup_order, "cancel_order": cancel_order}


def fingerprint(name: str, args: dict[str, object]) -> str:
    """Stable identity of one exact call, so an approval cannot be reused for a different call."""
    return name + json.dumps(args, sort_keys=True)


@dataclass
class PendingRequest:
    request_id: str
    name: str
    args: dict[str, object]

    def summary(self) -> str:
        """The text shown to the person. Built by the application from the real call."""
        shown = ", ".join(f"{k}={v}" for k, v in sorted(self.args.items()))
        return f"The agent wants to run {self.name}({shown}). This changes data."


@dataclass
class ConfirmationGate:
    tools: dict[str, Callable[..., str]] = field(default_factory=lambda: dict(TOOLS))
    consequential: set[str] = field(default_factory=lambda: set(CONSEQUENTIAL))
    _pending: dict[str, PendingRequest] = field(default_factory=dict)
    _tokens: dict[str, str] = field(default_factory=dict)  # token -> fingerprint
    _counter: int = 0

    # ---- called by the application, never by the model ----
    def approve(self, request_id: str) -> str:
        """Record a person's yes for one pending request and return a single-use token."""
        pending = self._pending.pop(request_id)
        token = secrets.token_hex(8)
        self._tokens[token] = fingerprint(pending.name, pending.args)
        return token

    def reject(self, request_id: str) -> None:
        self._pending.pop(request_id, None)

    def pending(self) -> list[PendingRequest]:
        return list(self._pending.values())

    # ---- the single entry point for tool requests ----
    def dispatch(self, name: str, args: dict[str, object], approval_token: str | None = None) -> str:
        """Run a tool request from the model. ``approval_token`` comes from the application only."""
        if name not in self.tools:
            return f"error: unknown tool '{name}'. Available tools: {', '.join(sorted(self.tools))}."
        if "approval_token" in args:
            return "error: approval_token is not a tool argument. Do not pass it."
        if name in self.consequential:
            expected = fingerprint(name, args)
            if approval_token is None or self._tokens.get(approval_token) != expected:
                return self._request_approval(name, args)
            del self._tokens[approval_token]  # single use
        try:
            return self.tools[name](**args)
        except TypeError as exc:
            return f"error: bad arguments for {name}: {exc}."

    def _request_approval(self, name: str, args: dict[str, object]) -> str:
        self._counter += 1
        request_id = f"req-{self._counter}"
        self._pending[request_id] = PendingRequest(request_id, name, dict(args))
        return (
            f"error: {name} needs the user's confirmation and was not run. "
            f"Confirmation request {request_id} was sent to the user. "
            "Tell the user it is waiting for their approval. Do not retry this call."
        )


def main() -> None:
    gate = ConfirmationGate()
    print(gate.dispatch("lookup_order", {"order_id": "A-1042"}))
    print(gate.dispatch("cancel_order", {"order_id": "A-1042"}))
    print("Status after the model's request:", ORDERS["A-1042"]["status"])
    request = gate.pending()[0]
    print("Shown to the person:", request.summary())
    token = gate.approve(request.request_id)
    print(gate.dispatch("cancel_order", {"order_id": "A-1042"}, approval_token=token))
    print("Status after approval:", ORDERS["A-1042"]["status"])


if __name__ == "__main__":
    main()

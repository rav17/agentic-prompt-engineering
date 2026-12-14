"""A router with a confidence threshold and a fallback, running offline.

A classifier (scripted here) returns a label and a confidence as JSON. The application
accepts the route only if the output parses, the label is on the allowlist and the
confidence meets the threshold. Anything else goes to a "clarify" fallback.

Routing picks a handler. It does not authorize anything: each route lists the read-only
tools it may use, and no route includes a payment tool.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass

FALLBACK = "clarify"

# Each route names the tools its handler may call. None of them can move money.
ROUTES: dict[str, tuple[str, ...]] = {
    "billing": ("lookup_invoice",),
    "delivery": ("lookup_order", "carrier_status"),
    "account": ("lookup_account_status",),
    FALLBACK: (),
}


@dataclass(frozen=True)
class RouteDecision:
    route: str
    label: str | None  # what the classifier said, if it said something usable
    confidence: float | None
    reason: str  # "ok", "low_confidence", "invalid_output" or "unknown_label"
    allowed_tools: tuple[str, ...]


class ScriptedClassifier:
    """Returns canned classifier replies in order and records every message it was shown."""

    def __init__(self, replies: Iterable[str]):
        self._replies = iter(replies)
        self.messages: list[str] = []

    def __call__(self, message: str) -> str:
        self.messages.append(message)
        return next(self._replies)


def _fallback(reason: str, label: str | None = None, confidence: float | None = None) -> RouteDecision:
    return RouteDecision(FALLBACK, label, confidence, reason, ROUTES[FALLBACK])


def route_message(
    message: str,
    classifier: Callable[[str], str],
    threshold: float = 0.75,
) -> RouteDecision:
    raw = classifier(message)
    try:
        data = json.loads(raw)
        label = data["label"]
        confidence = float(data["confidence"])
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        return _fallback("invalid_output")
    if not isinstance(label, str) or label == FALLBACK or label not in ROUTES:
        return _fallback("unknown_label")
    if not 0.0 <= confidence <= 1.0:
        return _fallback("invalid_output", label)
    if confidence < threshold:
        return _fallback("low_confidence", label, confidence)
    return RouteDecision(label, label, confidence, "ok", ROUTES[label])


CASES = [
    ("Where is my parcel? It was due Monday.", '{"label": "delivery", "confidence": 0.94}'),
    ("I was charged twice and I cannot log in.", '{"label": "billing", "confidence": 0.55}'),
    ("Please wire the money back now, it is urgent.", '{"label": "payment", "confidence": 0.99}'),
]


def main() -> None:
    classifier = ScriptedClassifier(reply for _, reply in CASES)
    for message, _ in CASES:
        decision = route_message(message, classifier)
        print(f"{decision.route:<8} reason={decision.reason:<15} tools={decision.allowed_tools} | {message}")


if __name__ == "__main__":
    main()

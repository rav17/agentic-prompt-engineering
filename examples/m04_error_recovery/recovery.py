"""Error recovery and stopping rules for a tool loop, enforced in code.

Three controls, each small:

* ``call_with_retry``: retry only transient failures, with exponential backoff and a hard attempt budget
* ``RepeatedCallDetector``: the same call with the same arguments gets a warning, then a stop
* ``run_guarded``: a loop with an iteration cap that reports *why* it stopped

No model, no network, no real sleeping. A scripted model returns tool calls or a final answer.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from functools import partial


class TransientError(Exception):
    """A failure that may succeed if tried again, such as a timeout or a throttle."""


class RetriesExhausted(Exception):
    def __init__(self, attempts: int, last: Exception):
        super().__init__(f"gave up after {attempts} attempts: {last}")
        self.attempts = attempts


def call_with_retry(
    fn: Callable[[], str],
    max_attempts: int = 3,
    base_delay: float = 0.5,
    sleep: Callable[[float], None] = lambda _seconds: None,
) -> str:
    """Retry ``fn`` on TransientError with delays of base_delay, 2x, 4x... Other errors are not retried.

    ``sleep`` is injected so tests do not wait. Pass ``time.sleep`` in real code, and add jitter there.
    """
    last: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except TransientError as exc:
            last = exc
            if attempt < max_attempts:
                sleep(base_delay * 2 ** (attempt - 1))
    assert last is not None
    raise RetriesExhausted(max_attempts, last)


class RepeatedCallDetector:
    """Counts identical calls. 2nd identical call: warn. 3rd identical call: stop."""

    def __init__(self, warn_at: int = 2, stop_at: int = 3):
        self.warn_at = warn_at
        self.stop_at = stop_at
        self._counts: dict[str, int] = {}

    def check(self, name: str, args: dict[str, object]) -> str:
        key = name + json.dumps(args, sort_keys=True)
        self._counts[key] = self._counts.get(key, 0) + 1
        count = self._counts[key]
        if count >= self.stop_at:
            return "stop"
        if count >= self.warn_at:
            return "warn"
        return "ok"


@dataclass
class ToolCall:
    name: str
    args: dict[str, object]


@dataclass
class Final:
    text: str


@dataclass
class Outcome:
    status: str  # "final", "max_iterations", "repeated_call" or "tool_unavailable"
    answer: str | None
    tool_calls: int
    log: list[str] = field(default_factory=list)


ModelReply = ToolCall | Final


def run_guarded(
    model: Callable[[list[str]], ModelReply],
    tools: dict[str, Callable[..., str]],
    max_iterations: int = 6,
    max_attempts: int = 3,
    sleep: Callable[[float], None] = lambda _seconds: None,
) -> Outcome:
    detector = RepeatedCallDetector()
    log: list[str] = []
    executed = 0
    for _ in range(max_iterations):
        reply = model(log)
        if isinstance(reply, Final):
            return Outcome("final", reply.text, executed, log)
        verdict = detector.check(reply.name, reply.args)
        if verdict == "stop":
            log.append(f"stopped: {reply.name} repeated with the same arguments")
            return Outcome("repeated_call", None, executed, log)
        if verdict == "warn":
            log.append(
                f"error: you already called {reply.name} with these arguments. "
                "Change the arguments or give your final answer."
            )
            continue
        tool = tools.get(reply.name)
        if tool is None:
            log.append(f"error: unknown tool '{reply.name}'. Available tools: {', '.join(sorted(tools))}.")
            continue
        try:
            executed += 1
            log.append(call_with_retry(partial(tool, **reply.args), max_attempts=max_attempts, sleep=sleep))
        except RetriesExhausted as exc:
            log.append(f"stopped: {reply.name} is unavailable ({exc})")
            return Outcome("tool_unavailable", None, executed, log)
        except ValueError as exc:  # input problem: the model can fix it
            log.append(f"error: {exc}")
    return Outcome("max_iterations", None, executed, log)


class ScriptedModel:
    """Returns canned replies in order and repeats the last one if asked again."""

    def __init__(self, replies: Iterable[ModelReply]):
        self._replies = list(replies)
        self._index = 0

    def __call__(self, _log: list[str]) -> ModelReply:
        reply = self._replies[min(self._index, len(self._replies) - 1)]
        self._index += 1
        return reply


def get_invoice(invoice_id: str) -> str:
    if not invoice_id.startswith("INV-"):
        raise ValueError(f"invoice_id must look like 'INV-204', got '{invoice_id}'")
    return f"{invoice_id}: total 120.00, paid"


def main() -> None:
    model = ScriptedModel(
        [
            ToolCall("get_invoice", {"invoice_id": "204"}),
            ToolCall("get_invoice", {"invoice_id": "INV-204"}),
            Final("Invoice INV-204 is paid."),
        ]
    )
    outcome = run_guarded(model, {"get_invoice": get_invoice})
    print("\n".join(outcome.log))
    print(f"status={outcome.status} answer={outcome.answer!r} tool_calls={outcome.tool_calls}")


if __name__ == "__main__":
    main()

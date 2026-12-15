"""A hard spending limit for live Bedrock runs, enforced inside the AWS SDK.

``LiveMeter.install(session)`` registers botocore event handlers on a boto3 session:

* **before every** ``bedrock-runtime`` call: refuse it if the call count or the estimated spend has reached
  the limit (``BudgetExceeded``). Streaming calls are refused too, because their usage arrives inside the
  event stream where this meter cannot read it. Use ``streaming=False`` (Strands) or ``invoke`` (LangChain).
* **after** ``Converse``: record the model ID and the ``usage`` block the service returned, and price it with
  ``tools.cost_model`` (the repository price snapshot).

Every client created from that session is covered, whichever framework creates it. Costs are estimates from
the snapshot, not your bill; models without a snapshot price (embeddings) are counted but priced at zero.
"""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from typing import Any

from tools.cost_model import bedrock_cost
from tools.live import is_live, region

# Services whose calls are billed per call but have no price in the snapshot: they count toward the call
# limit (and stop at it), and are recorded at 0 USD. Knowledge Base Retrieve, AgentCore Memory/Evaluations.
COUNTED_SERVICES = ("bedrock-agent-runtime", "bedrock-agentcore")


class BudgetExceeded(RuntimeError):
    """Raised before a call that would break the call or spend limit."""


@dataclass
class LiveMeter:
    cap_usd: float = 1.00
    max_calls: int = 200
    calls: list[dict[str, Any]] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @property
    def spent_usd(self) -> float:
        return sum(c["cost_usd"] for c in self.calls)

    def usage_for(self, model_id: str | None = None) -> dict[str, int]:
        keys = ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheWriteInputTokens")
        rows = [c for c in self.calls if model_id is None or c["model"] == model_id]
        return {k: sum(c["usage"].get(k, 0) for c in rows) for k in keys}

    def check(self, operation: str) -> None:
        with self._lock:
            if operation == "ConverseStream" or operation == "InvokeModelWithResponseStream":
                raise BudgetExceeded(f"{operation} is not metered; use a non-streaming call")
            if len(self.calls) >= self.max_calls:
                raise BudgetExceeded(f"call limit reached ({self.max_calls})")
            if self.spent_usd >= self.cap_usd:
                raise BudgetExceeded(f"spend limit reached ({self.spent_usd:.4f} of {self.cap_usd:.2f} USD)")

    def record(self, operation: str, model_id: str, usage: dict[str, Any]) -> None:
        try:
            cost = bedrock_cost(model_id, usage)["total"] if usage else 0.0
        except KeyError:  # no price in the snapshot (for example an embedding model)
            cost = 0.0
        with self._lock:
            self.calls.append(
                {"operation": operation, "model": model_id, "usage": dict(usage), "cost_usd": cost}
            )

    def install(self, session: Any) -> Any:
        """Attach the limit and the recorder to every bedrock-runtime client made from ``session``."""
        events = (
            session.events if hasattr(session, "events") else session._session.get_component("event_emitter")
        )

        def after_converse(parsed: dict[str, Any], model: Any, **kwargs: Any) -> None:
            if "Error" in parsed:
                return
            self.record(
                model.name, kwargs.get("context", {}).get("pel_model_id", "unknown"), parsed.get("usage", {})
            )

        def guard(params: dict[str, Any], model: Any, context: dict[str, Any], **_: Any) -> None:
            # The first event of every API call: raising here stops it before any request is built or sent.
            self.check(model.name)
            context["pel_model_id"] = params.get("modelId", "unknown")

        def after_invoke(parsed: dict[str, Any], model: Any, **kwargs: Any) -> None:
            if "Error" not in parsed:
                self.record(model.name, kwargs.get("context", {}).get("pel_model_id", "unknown"), {})

        events.register("before-parameter-build.bedrock-runtime", guard)
        events.register("after-call.bedrock-runtime.Converse", after_converse)
        events.register("after-call.bedrock-runtime.InvokeModel", after_invoke)

        for service in COUNTED_SERVICES:

            def counted_guard(
                params: dict[str, Any], model: Any, context: dict[str, Any], _s=service, **_: Any
            ):
                self.check(model.name)
                context["pel_model_id"] = _s

            def counted_after(parsed: dict[str, Any], model: Any, _s=service, **kwargs: Any) -> None:
                if "Error" not in parsed:
                    self.record(model.name, _s, {})

            events.register(f"before-parameter-build.{service}", counted_guard)
            events.register(f"after-call.{service}", counted_after)
        return session

    def summary(self) -> dict[str, Any]:
        by_model: dict[str, dict[str, Any]] = {}
        for c in self.calls:
            row = by_model.setdefault(c["model"], {"calls": 0, "cost_usd": 0.0})
            row["calls"] += 1
            row["cost_usd"] += c["cost_usd"]
        for model, row in by_model.items():
            row.update(self.usage_for(model))
            row["cost_usd"] = round(row["cost_usd"], 6)
        return {
            "calls": len(self.calls),
            "spent_usd": round(self.spent_usd, 6),
            "cap_usd": self.cap_usd,
            "by_model": by_model,
        }


# --- One metered session per process --------------------------------------------------------------------
# Every live client in the repository comes from ``live_session()``, so one limit covers the whole run,
# whichever example, framework or tool makes the call.

_LIVE: dict[str, Any] = {}


def live_meter() -> LiveMeter:
    """The process-wide meter (``PEL_LIVE_CAP_USD``, default 1.00; ``PEL_LIVE_MAX_CALLS``, default 200)."""
    if "meter" not in _LIVE:
        _LIVE["meter"] = LiveMeter(
            cap_usd=float(os.environ.get("PEL_LIVE_CAP_USD", "1.00")),
            max_calls=int(os.environ.get("PEL_LIVE_MAX_CALLS", "200")),
        )
    return _LIVE["meter"]


def live_session() -> Any:
    """The metered boto3 session for every live client. Refuses to exist unless ``PEL_LIVE=1``."""
    if not is_live():
        raise RuntimeError("live AWS calls need PEL_LIVE=1 (see .env.example)")
    if "session" not in _LIVE:
        import boto3

        session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE") or None, region_name=region())
        _LIVE["session"] = live_meter().install(session)
    return _LIVE["session"]


def bedrock_runtime() -> Any:
    """A metered ``bedrock-runtime`` client. Refuses to build one unless ``PEL_LIVE=1``.

    Every call counts against ``PEL_LIVE_CAP_USD`` and ``PEL_LIVE_MAX_CALLS``; streaming calls are refused
    because their usage cannot be metered.
    """
    return live_session().client("bedrock-runtime")


def reset_live_state() -> None:
    """Forget the meter and session (tests, or a new run in the same process)."""
    _LIVE.clear()

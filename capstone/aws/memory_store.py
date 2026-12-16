"""Capstone state in AgentCore Memory: requester profile facts and pending approvals.

AgentCore Memory has two layers: short-term **events** (a log you write and read back at once) and
long-term **records** that strategies extract from events later. The capstone needs two things that must be
exact and immediate, so it uses events and asks the service to skip extraction:

* ``AgentCoreProfileStore``: allow-listed facts about a requester (``origin_city``), so a returning
  requester does not repeat them. Written only when a fact changes, because each event is billed in a
  minimum size (see ``docs/07-aws/agentcore-memory/02-event-economics-and-safety.md``).
* ``AgentCorePendingStore``: the state of a booking that waits for a human, for the Strands version.
  (The LangGraph version keeps the same state in ``AgentCoreMemorySaver`` checkpoints instead.)

Facts that should be *learned* from conversation, such as preferences, belong in long-term strategies and
are read into the prompt as data. See ``examples/m05_agentcore_memory``.

Event ordering is not relied on: every value carries a nanosecond timestamp and the newest one wins.
IDs must match the service patterns, so ``actor_id`` comes from authentication and is checked here.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import time
from typing import Any

_ACTOR = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9-_/]*(?::[a-zA-Z0-9-_/]+)*[a-zA-Z0-9-_/]*")
_SESSION = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9-_]*")
_MAX_PAGES = 5


class AgentCoreKV:
    """A tiny key-value layer over ``create_event`` and ``list_events`` (one session per key)."""

    def __init__(self, client: Any, memory_id: str) -> None:
        self.client = client
        self.memory_id = memory_id

    @staticmethod
    def _check(actor_id: str, session_id: str) -> None:
        if not (_ACTOR.fullmatch(actor_id) and len(actor_id) <= 255):
            raise ValueError("actor_id has characters AgentCore Memory does not accept")
        if not (_SESSION.fullmatch(session_id) and len(session_id) <= 100):
            raise ValueError("session_id has characters AgentCore Memory does not accept")

    def put(self, actor_id: str, session_id: str, value: dict[str, Any]) -> None:
        self._check(actor_id, session_id)
        stored = {"t": time.time_ns(), "value": value}
        self.client.create_event(
            memoryId=self.memory_id,
            actorId=actor_id,
            sessionId=session_id,
            eventTimestamp=dt.datetime.now(dt.UTC),
            payload=[{"conversational": {"content": {"text": json.dumps(stored)}, "role": "OTHER"}}],
            extractionMode="SKIP",  # state, not conversation: keep it out of long-term extraction
        )

    def get(self, actor_id: str, session_id: str) -> dict[str, Any] | None:
        """The newest value written for this key, or ``None``."""
        self._check(actor_id, session_id)
        newest: dict[str, Any] | None = None
        token: str | None = None
        for _ in range(_MAX_PAGES):
            request: dict[str, Any] = {
                "memoryId": self.memory_id,
                "actorId": actor_id,
                "sessionId": session_id,
                "includePayloads": True,
                "maxResults": 100,
            }
            if token:
                request["nextToken"] = token
            page = self.client.list_events(**request)
            for event in page.get("events", []):
                for item in event.get("payload", []):
                    text = item.get("conversational", {}).get("content", {}).get("text")
                    try:
                        stored = json.loads(text) if text else None
                    except json.JSONDecodeError:
                        continue
                    if isinstance(stored, dict) and (newest is None or stored["t"] > newest["t"]):
                        newest = stored
            token = page.get("nextToken")
            if not token:
                break
        return None if newest is None else newest["value"]


class AgentCoreProfileStore:
    """``pipeline.ProfileStore`` backed by AgentCore Memory events."""

    def __init__(self, kv: AgentCoreKV) -> None:
        self.kv = kv

    @staticmethod
    def _actor(tenant: str, user_id: str) -> str:
        return f"{tenant}:{user_id}"

    def get(self, tenant: str, user_id: str) -> dict[str, Any]:
        return dict(self.kv.get(self._actor(tenant, user_id), "profile") or {})

    def put(self, tenant: str, user_id: str, facts: dict[str, Any]) -> None:
        if facts == self.get(tenant, user_id):
            return  # nothing changed: do not pay for another event
        self.kv.put(self._actor(tenant, user_id), "profile", dict(facts))


class AgentCorePendingStore:
    """Bookings that wait for a human decision. One session per request, shared by every approver."""

    def __init__(self, kv: AgentCoreKV, tenant: str = "meridian") -> None:
        self.kv = kv
        self.actor = f"{tenant}:approvals"

    def save(self, request_id: str, state: dict[str, Any]) -> None:
        kept = {k: v for k, v in state.items() if k != "message"}  # data minimisation: no raw user text
        self.kv.put(self.actor, request_id, {"resolved": False, "state": kept})

    def load(self, request_id: str) -> dict[str, Any] | None:
        stored = self.kv.get(self.actor, request_id)
        if not stored or stored.get("resolved"):
            return None
        return dict(stored["state"])

    def resolve(self, request_id: str) -> None:
        self.kv.put(self.actor, request_id, {"resolved": True})

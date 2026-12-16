"""FakeAgentCoreMemory: offline AgentCore Memory data plane with a billing meter.

It implements the boto3 ``bedrock-agentcore`` calls that the Strands and LangGraph integrations use:
``create_event``, ``list_events``, ``get_event``, ``delete_event`` and ``retrieve_memory_records``.
``add_record`` seeds long-term records, which in the real service are extracted asynchronously by
strategies.

The meter follows the AgentCore pricing page (verified 2026-12-12):

* Short-term ingestion and reads: each event is billed as at least 12 KB and at most 64 KB.
* Short-term storage: actual size.
* Long-term: per stored record and per retrieval request.

KB and GB are decimal, matching the pricing page's worked example (100,000 x 12 KB = 1.2 GB).
Relevance scores here come from word overlap, not embeddings. Treat them as illustrative.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import re
import uuid
from dataclasses import dataclass, field
from typing import Any

from botocore.exceptions import ClientError

# The billing rule lives with the pricing logic; re-exported here for existing imports.
from tools.cost_model import (  # noqa: F401
    KB,
    MAX_BILLED_EVENT_BYTES,
    MIN_BILLED_EVENT_BYTES,
    billed_event_bytes,
)

MAX_MESSAGES_PER_EVENT = 100


@dataclass
class MemoryMeter:
    events_created: int = 0
    ingest_bytes_actual: int = 0
    ingest_bytes_billed: int = 0
    events_read: int = 0
    read_bytes_billed: int = 0
    ltm_records: int = 0
    ltm_retrieval_requests: int = 0

    def as_dict(self) -> dict[str, int]:
        return dict(self.__dict__)


@dataclass
class FakeAgentCoreMemory:
    memory_id: str = "mem-offline"
    meter: MemoryMeter = field(default_factory=MemoryMeter)
    _events: list[dict[str, Any]] = field(default_factory=list)
    _records: list[dict[str, Any]] = field(default_factory=list)

    def install(self, client: Any) -> Any:
        """Replace the network methods of a real boto3 ``bedrock-agentcore`` client with this fake."""
        for name in ("create_event", "list_events", "get_event", "delete_event", "retrieve_memory_records"):
            setattr(client, name, getattr(self, name))
        return client

    def create_event(
        self,
        *,
        memoryId: str,  # noqa: N803
        actorId: str,  # noqa: N803
        sessionId: str,  # noqa: N803
        payload: list[dict[str, Any]],
        eventTimestamp: Any = None,  # noqa: N803
        metadata: dict[str, Any] | None = None,
        branch: dict[str, Any] | None = None,
        clientToken: str | None = None,  # noqa: N803
        extractionMode: str | None = None,  # noqa: N803
    ) -> dict[str, Any]:
        if len(payload) > MAX_MESSAGES_PER_EVENT:
            raise ClientError(
                {"Error": {"Code": "ValidationException", "Message": "payload exceeds 100 items"}},
                "CreateEvent",
            )
        size = len(json.dumps(payload, default=str).encode())
        event = {
            "memoryId": memoryId,
            "actorId": actorId,
            "sessionId": sessionId,
            "eventId": f"evt-{uuid.uuid4().hex[:16]}",
            "eventTimestamp": eventTimestamp or dt.datetime.now(dt.UTC),
            "payload": payload,
            "metadata": metadata or {},
            "_seq": len(self._events),
            "_size": size,
        }
        if branch:
            event["branch"] = branch
        if extractionMode:
            event["_extraction_mode"] = extractionMode  # "SKIP": kept as an event, never extracted
        self._events.append(event)
        self.meter.events_created += 1
        self.meter.ingest_bytes_actual += size
        self.meter.ingest_bytes_billed += billed_event_bytes(size)
        return {"event": _public(event)}

    def list_events(
        self,
        *,
        memoryId: str,  # noqa: N803
        actorId: str,  # noqa: N803
        sessionId: str,  # noqa: N803
        maxResults: int = 100,  # noqa: N803
        includePayloads: bool = True,  # noqa: N803
        nextToken: str | None = None,  # noqa: N803
        filter: dict[str, Any] | None = None,  # noqa: A002
    ) -> dict[str, Any]:
        matches = [
            e
            for e in self._events
            if e["memoryId"] == memoryId and e["actorId"] == actorId and e["sessionId"] == sessionId
        ]
        for expr in (filter or {}).get("eventMetadata", []):
            matches = [e for e in matches if _metadata_match(e["metadata"], expr)]
        matches.sort(key=lambda e: (_ts(e["eventTimestamp"]), e["_seq"]), reverse=True)  # newest first
        start = int(nextToken or 0)
        page = matches[start : start + maxResults]
        if includePayloads:
            self._meter_reads(page)
        out: dict[str, Any] = {"events": [_public(e, includePayloads) for e in page]}
        if start + maxResults < len(matches):
            out["nextToken"] = str(start + maxResults)
        return out

    def get_event(self, *, memoryId: str, actorId: str, sessionId: str, eventId: str) -> dict[str, Any]:  # noqa: N803
        for e in self._events:
            if e["eventId"] == eventId and e["sessionId"] == sessionId and e["actorId"] == actorId:
                self._meter_reads([e])
                return {"event": _public(e)}
        raise ClientError({"Error": {"Code": "ResourceNotFoundException", "Message": eventId}}, "GetEvent")

    def delete_event(self, *, memoryId: str, actorId: str, sessionId: str, eventId: str, **_: Any) -> dict:  # noqa: N803
        self._events = [e for e in self._events if e["eventId"] != eventId]
        return {"eventId": eventId}

    def add_record(self, namespace: str, text: str, strategy_id: str = "offline-strategy") -> str:
        """Seed a long-term memory record (in AWS, strategies extract these asynchronously)."""
        record_id = f"mem-rec-{uuid.uuid4().hex[:12]}"
        self._records.append(
            {
                "memoryRecordId": record_id,
                "content": {"text": text},
                "namespaces": [namespace],
                "memoryStrategyId": strategy_id,
                "createdAt": dt.datetime.now(dt.UTC),
            }
        )
        self.meter.ltm_records += 1
        return record_id

    def retrieve_memory_records(
        self,
        *,
        memoryId: str,  # noqa: N803
        searchCriteria: dict[str, Any],  # noqa: N803
        namespace: str | None = None,
        namespacePath: str | None = None,  # noqa: N803
        maxResults: int | None = None,  # noqa: N803
        nextToken: str | None = None,  # noqa: N803
    ) -> dict[str, Any]:
        self.meter.ltm_retrieval_requests += 1
        query = searchCriteria.get("searchQuery", "")
        top_k = int(searchCriteria.get("topK", 10))
        strategy = searchCriteria.get("memoryStrategyId")

        def in_scope(rec: dict[str, Any]) -> bool:
            ns_ok = any(
                (namespace is not None and ns == namespace)
                or (namespacePath is not None and ns.startswith(namespacePath))
                for ns in rec["namespaces"]
            )
            return ns_ok and (strategy is None or rec["memoryStrategyId"] == strategy)

        scored = [
            {**r, "score": _similarity(query, r["content"]["text"])} for r in self._records if in_scope(r)
        ]
        scored.sort(key=lambda r: r["score"], reverse=True)
        return {"memoryRecordSummaries": scored[:top_k]}

    def _meter_reads(self, events: list[dict[str, Any]]) -> None:
        for e in events:
            self.meter.events_read += 1
            self.meter.read_bytes_billed += billed_event_bytes(e["_size"])


def _public(event: dict[str, Any], include_payload: bool = True) -> dict[str, Any]:
    out = {k: v for k, v in event.items() if not k.startswith("_")}
    if not include_payload:
        out.pop("payload", None)
    return out


def _ts(value: Any) -> float:
    if isinstance(value, dt.datetime):
        return value.timestamp()
    return float(value or 0)


def _metadata_match(metadata: dict[str, Any], expr: dict[str, Any]) -> bool:
    key = expr["left"]["metadataKey"]
    op = expr["operator"]
    if op == "EXISTS":
        return key in metadata
    if op == "NOT_EXISTS":
        return key not in metadata
    return metadata.get(key) == expr.get("right", {}).get("metadataValue")


_WORD = re.compile(r"[a-z0-9]+")


def _similarity(a: str, b: str) -> float:
    """Cosine similarity over word sets, in [0, 1]. A stand-in for embedding similarity."""
    wa, wb = set(_WORD.findall(a.lower())), set(_WORD.findall(b.lower()))
    if not wa or not wb:
        return 0.0
    return round(len(wa & wb) / math.sqrt(len(wa) * len(wb)), 4)

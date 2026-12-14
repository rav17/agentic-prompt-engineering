"""Application-level response caching: exact and semantic, with the safety rules built in.

Prompt caching (``examples/m07_bedrock_prompt_caching``) makes a model call cheaper. A *response* cache
skips the model call entirely by reusing an earlier answer. That is a bigger saving and a bigger risk: a
wrong reuse serves the wrong answer to a real user. The rules here follow
``docs/06-small-prompts-and-cost/b-reuse.md`` (technique 8):

* **Scope.** A cached answer is only reused inside the same scope: model ID, prompt version, tenant and
  data version. Similarity never crosses a scope boundary, so tenant B never sees tenant A's answer.
* **Cacheability.** Live data (request status), actions (bookings) and user-specific answers are never
  cached. :func:`cacheable` decides with code, not with the model.
* **Exact first.** A normalized exact match costs nothing to check. Only on an exact miss is the request
  embedded and compared with earlier ones.
* **Semantic guard rails.** A similarity threshold, a time-to-live, and a numeric guard: if the numbers in
  two questions differ ("above 3000" vs "below 3000"), they are treated as different questions however
  similar the wording is.

``HashingEmbedder`` is an offline stand-in that compares character trigrams. It measures *wording*, not
meaning, so it shows the mechanics and the false-hit risk without a model. ``BedrockEmbedder`` calls Amazon
Titan Text Embeddings V2 when ``PEL_LIVE=1``. Tune the threshold on a labelled set for the embedder you use.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

_WORDS = re.compile(r"[a-z0-9]+")
_NUMBERS = re.compile(r"\d+(?:\.\d+)?")


def normalize(text: str) -> str:
    """Lower case, punctuation removed, single spaces. "Do bookings...?" and "do bookings..." become equal."""
    return " ".join(_WORDS.findall(text.lower()))


def numbers_in(text: str) -> tuple[str, ...]:
    return tuple(sorted(_NUMBERS.findall(text)))


@dataclass(frozen=True)
class Scope:
    """Everything that changes the right answer apart from the question itself."""

    model_id: str
    prompt_version: str
    tenant: str
    data_version: str = "v1"  # bump when the policy documents change, to invalidate old answers

    def key(self) -> str:
        return json.dumps([self.model_id, self.prompt_version, self.tenant, self.data_version])


# --- cacheability -------------------------------------------------------------------------------------
_REQ_ID = re.compile(r"\bREQ-\d{4}\b")
_ACTION_WORDS = ("book ", "cancel", "approve", "escalate", "send ")
_PERSONAL_WORDS = (" my ", " me ", " i ")


def cacheable(question: str) -> tuple[bool, str]:
    """Whether an answer to ``question`` may be stored and reused, with the reason."""
    padded = f" {normalize(question)} "
    if _REQ_ID.search(question):
        return False, "live data: request status changes"
    if any(padded.startswith(f" {w}") for w in _ACTION_WORDS):
        return False, "action: never replay a side effect"
    if any(w in padded for w in _PERSONAL_WORDS):
        return False, "user-specific: the answer depends on who asks"
    return True, "shared policy question"


# --- embedders ----------------------------------------------------------------------------------------
class Embedder(Protocol):
    def embed(self, text: str) -> list[float]: ...


class HashingEmbedder:
    """Offline: character-trigram counts hashed into ``dimensions`` buckets, L2-normalized.

    Deterministic and free. It scores wording overlap, not meaning: two questions with different meanings
    but similar words score high, which is exactly the false-hit risk this example demonstrates.
    """

    def __init__(self, dimensions: int = 256):
        self.dimensions = dimensions
        self.calls = 0

    def embed(self, text: str) -> list[float]:
        self.calls += 1
        padded = f"  {normalize(text)}  "
        vector = [0.0] * self.dimensions
        for i in range(len(padded) - 2):
            bucket = int.from_bytes(hashlib.sha256(padded[i : i + 3].encode()).digest()[:4], "big")
            vector[bucket % self.dimensions] += 1.0
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]


class BedrockEmbedder:
    """Amazon Titan Text Embeddings V2 through ``InvokeModel``. The client is injected (Stubber in tests)."""

    MODEL_ID = "amazon.titan-embed-text-v2:0"

    def __init__(self, client: Any, dimensions: int = 256, model_id: str = MODEL_ID):
        if dimensions not in (256, 512, 1024):
            raise ValueError("Titan Text Embeddings V2 supports 256, 512 or 1024 dimensions")
        self.client, self.dimensions, self.model_id = client, dimensions, model_id
        self.calls = 0
        self.input_tokens = 0

    def embed(self, text: str) -> list[float]:
        self.calls += 1
        body = json.dumps({"inputText": text, "dimensions": self.dimensions, "normalize": True})
        response = self.client.invoke_model(
            modelId=self.model_id, body=body, contentType="application/json", accept="application/json"
        )
        payload = json.loads(response["body"].read())
        self.input_tokens += payload.get("inputTextTokenCount", 0)
        return payload["embedding"]


def cosine(a: list[float], b: list[float]) -> float:
    """Cosine similarity. Both embedders return normalized vectors, so this is a dot product."""
    return sum(x * y for x, y in zip(a, b, strict=True))


# --- the caches ---------------------------------------------------------------------------------------
@dataclass
class _Entry:
    question: str
    answer: str
    numbers: tuple[str, ...]
    vector: list[float] | None
    expires_at: float


@dataclass
class CacheStats:
    requests: int = 0
    not_cacheable: int = 0
    exact_hits: int = 0
    semantic_hits: int = 0
    misses: int = 0
    model_calls: int = 0
    embedding_calls: int = 0
    rejected_by_number_guard: int = 0
    served: list[dict[str, Any]] = field(default_factory=list)


class ResponseCache:
    """Exact match, then (optionally) semantic match, inside one scope. Stores only cacheable answers."""

    def __init__(
        self,
        *,
        embedder: Embedder | None = None,
        threshold: float = 0.92,
        ttl_seconds: float = 3600.0,
        number_guard: bool = True,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.embedder = embedder  # None: exact caching only
        self.threshold = threshold
        self.ttl_seconds = ttl_seconds
        self.number_guard = number_guard
        self.clock = clock
        self._exact: dict[tuple[str, str], _Entry] = {}
        self._by_scope: dict[str, list[_Entry]] = {}
        self.stats = CacheStats()

    def answer(self, question: str, scope: Scope, call_model: Callable[[str], str]) -> str:
        """Return a cached answer when it is safe to; otherwise call the model and maybe store the result."""
        self.stats.requests += 1
        ok, reason = cacheable(question)
        if not ok:
            self.stats.not_cacheable += 1
            return self._from_model(question, call_model, source=f"model (not cached: {reason})")

        now = self.clock()
        exact_key = (scope.key(), normalize(question))
        entry = self._exact.get(exact_key)
        if entry and entry.expires_at > now:
            self.stats.exact_hits += 1
            self._record(question, "exact", entry, 1.0)
            return entry.answer

        vector = None
        if self.embedder is not None:
            vector = self.embedder.embed(question)
            self.stats.embedding_calls += 1
            best, best_score = self._nearest(scope, vector, now)
            if best is not None and best_score >= self.threshold:
                if self.number_guard and best.numbers != numbers_in(question):
                    self.stats.rejected_by_number_guard += 1
                else:
                    self.stats.semantic_hits += 1
                    self._record(question, "semantic", best, best_score)
                    return best.answer

        self.stats.misses += 1
        answer = self._from_model(question, call_model, source="model")
        stored = _Entry(question, answer, numbers_in(question), vector, now + self.ttl_seconds)
        self._exact[exact_key] = stored
        self._by_scope.setdefault(scope.key(), []).append(stored)
        return answer

    def _nearest(self, scope: Scope, vector: list[float], now: float) -> tuple[_Entry | None, float]:
        best, best_score = None, -1.0
        for entry in self._by_scope.get(scope.key(), []):
            if entry.vector is None or entry.expires_at <= now:
                continue
            score = cosine(vector, entry.vector)
            if score > best_score:
                best, best_score = entry, score
        return best, best_score

    def _from_model(self, question: str, call_model: Callable[[str], str], source: str) -> str:
        self.stats.model_calls += 1
        answer = call_model(question)
        self.stats.served.append({"question": question, "source": source})
        return answer

    def _record(self, question: str, kind: str, entry: _Entry, score: float) -> None:
        self.stats.served.append(
            {
                "question": question,
                "source": f"{kind} hit",
                "matched": entry.question,
                "similarity": round(score, 3),
            }
        )

"""RAG prompt-building practices that sit around the search call.

* :func:`rewrite_request` / :func:`parse_rewrite`: turn a follow-up ("and for Tokyo?") into a standalone
  search query with one small model call, and fall back to the original if the reply is unusable.
* :func:`passage_header`: the source, title, section and date shown above each passage.
* :func:`drop_superseded`: keep only the newest version of each document, so old rules never reach the prompt.
* :func:`order_for_prompt`: put the strongest passages at the start and end of the evidence block.
* :func:`recall_at_k` / :func:`mean_reciprocal_rank`: measure retrieval on labelled questions, separately
  from answer quality.

Nothing here calls AWS. The rewrite step returns a Converse request; you send it with your own client.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from typing import Any

from examples.m07_agentic_rag.kb import MAX_QUERY_CHARS, Evidence

# --- 1. Query rewriting for follow-up questions -----------------------------------------------------------

REWRITE_RULES = """Rewrite the user's latest message as one standalone search query for a policy search.
Use the conversation only to resolve references such as "it", "there" or "that hotel".
Keep names, IDs, cities and numbers exactly as written. Do not answer the question.
Reply with the query only, on one line."""

_FOLLOW_UP = re.compile(
    r"^(and|or|but|what about|how about|also)\b|\b(it|that|those|there|them|this one)\b", re.I
)


def needs_rewrite(question: str, history: Sequence[dict[str, Any]]) -> bool:
    """A cheap check: only rewrite when there is history and the question leans on it."""
    return bool(history) and (len(question.split()) <= 4 or bool(_FOLLOW_UP.search(question)))


def rewrite_request(
    question: str, history: Sequence[dict[str, Any]], *, max_turns: int = 2
) -> dict[str, Any]:
    """A small Converse request: the last few text turns as a transcript, then the question."""
    lines = []
    for message in list(history)[-2 * max_turns :]:
        text = " ".join(b["text"] for b in message.get("content", []) if set(b) == {"text"})
        if text and message.get("role") in ("user", "assistant"):
            lines.append(f"{message['role']}: {text}")
    transcript = "\n".join(lines) or "(none)"
    prompt = f"<conversation>\n{transcript}\n</conversation>\n<latest>\n{question}\n</latest>"
    return {
        "system": [{"text": REWRITE_RULES}],
        "messages": [{"role": "user", "content": [{"text": prompt}]}],
        "inferenceConfig": {"maxTokens": 60, "temperature": 0.0},
    }


def parse_rewrite(reply: str, original: str) -> str:
    """The rewritten query, or the original if the reply is empty, multi-line or much longer than expected."""
    text = reply.strip().strip('"').strip()
    if not text or "\n" in text or len(text) > MAX_QUERY_CHARS or len(text) > 4 * max(len(original), 40):
        return original
    return text


# --- 2. Passage headers ------------------------------------------------------------------------------------

HEADER_FIELDS = ("title", "section", "updated")


def passage_header(index: int, evidence: Evidence) -> str:
    """``[1] ref=... | title=... | section=... | updated=...`` with only the fields that are present."""
    parts = [f"[{index}] ref={evidence.ref}"]
    for name in HEADER_FIELDS:
        value = evidence.metadata.get(name)
        if value not in (None, ""):
            parts.append(f"{name}={value}")
    return " | ".join(parts)


# --- 3. Freshness: drop superseded versions ----------------------------------------------------------------


def drop_superseded(
    evidence: Iterable[Evidence], *, key: str = "doc_id", date: str = "updated"
) -> tuple[list[Evidence], list[Evidence]]:
    """Keep the newest version of each document (same ``doc_id``, latest ``updated``).

    Chunks without a ``doc_id`` are kept. Dates must sort as text (ISO ``YYYY-MM-DD``).
    Returns ``(kept, dropped)`` so you can log what was removed.
    """
    items = list(evidence)
    newest: dict[str, str] = {}
    for item in items:
        doc, when = item.metadata.get(key), str(item.metadata.get(date, ""))
        if doc is not None and when > newest.get(doc, ""):
            newest[doc] = when
    kept, dropped = [], []
    for item in items:
        doc = item.metadata.get(key)
        stale = doc is not None and str(item.metadata.get(date, "")) < newest[doc]
        (dropped if stale else kept).append(item)
    return kept, dropped


# --- 4. Ordering -------------------------------------------------------------------------------------------


def order_for_prompt(evidence: Sequence[Evidence]) -> list[Evidence]:
    """Strongest passages at both ends: ranks 1, 3, 5, ... then ..., 6, 4, 2.

    A long-context study found models use information at the start and end of the input more reliably
    than in the middle. This is a mitigation to test on your own evaluation set, not a guarantee.
    """
    ranked = sorted(evidence, key=lambda e: e.score, reverse=True)
    return ranked[0::2] + ranked[1::2][::-1]


# --- 5. Retrieval metrics ----------------------------------------------------------------------------------


def recall_at_k(ranked: dict[str, list[str]], relevant: dict[str, set[str]], k: int) -> float:
    """Share of relevant refs found in the top ``k`` results, averaged over questions."""
    scores = []
    for question, wanted in relevant.items():
        if wanted:
            found = set(ranked.get(question, [])[:k]) & wanted
            scores.append(len(found) / len(wanted))
    return sum(scores) / len(scores) if scores else 0.0


def mean_reciprocal_rank(ranked: dict[str, list[str]], relevant: dict[str, set[str]]) -> float:
    """Average of 1 / (position of the first relevant ref); 0 when none is retrieved."""
    scores = []
    for question, wanted in relevant.items():
        rank = next((i for i, ref in enumerate(ranked.get(question, []), start=1) if ref in wanted), None)
        scores.append(1 / rank if rank else 0.0)
    return sum(scores) / len(scores) if scores else 0.0

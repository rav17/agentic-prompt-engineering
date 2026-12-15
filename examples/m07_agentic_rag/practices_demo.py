"""Offline walkthrough of the RAG prompt-building practices in ``practices.py``.

Everything is scripted: the rewrite reply, the chunks and the rankings. The run shows what each practice
changes in the prompt, not model quality. Run::

    python -m examples.m07_agentic_rag.practices_demo
"""

from __future__ import annotations

import json
from pathlib import Path

from examples.m07_agentic_rag.kb import Evidence, select_evidence
from examples.m07_agentic_rag.practices import (
    drop_superseded,
    mean_reciprocal_rank,
    needs_rewrite,
    order_for_prompt,
    parse_rewrite,
    recall_at_k,
    rewrite_request,
)
from examples.m07_agentic_rag.prompt_builder import evidence_text

CASES = Path(__file__).with_name("retrieval_cases.json")

HISTORY = [
    {"role": "user", "content": [{"text": "What is the hotel limit in London?"}]},
    {"role": "assistant", "content": [{"text": "Up to 180 per night, because London is a Tier 1 city."}]},
]
FOLLOW_UP = "and in Lisbon?"
SCRIPTED_REWRITE = "hotel nightly limit Lisbon"

CHUNKS = [
    Evidence(
        "s3://policy/travel.md#hotel",
        "Hotels: up to 180 per night in Tier 1 cities, 120 elsewhere.",
        0.84,
        {"doc_id": "travel", "title": "Travel policy", "section": "Hotels", "updated": "2026-03-01"},
    ),
    Evidence(
        "s3://policy/travel-2024.md#hotel",
        "Hotels: up to 150 per night in Tier 1 cities, 100 elsewhere.",
        0.83,
        {"doc_id": "travel", "title": "Travel policy", "section": "Hotels", "updated": "2024-01-15"},
    ),
    Evidence(
        "s3://policy/cities.md",
        "Tier 1 cities: London, New York, Tokyo, Singapore. Lisbon is Tier 2.",
        0.71,
        {"doc_id": "cities", "title": "City tiers", "updated": "2026-02-10"},
    ),
    Evidence(
        "s3://policy/meals.md",
        "Meals: up to 60 per day.",
        0.40,
        {"doc_id": "meals", "title": "Meals", "updated": "2025-11-01"},
    ),
]


def load_cases() -> dict:
    data = json.loads(CASES.read_text(encoding="utf-8"))
    data["relevant"] = {q: set(refs) for q, refs in data["relevant"].items()}
    return data


def main() -> None:
    print("1. Query rewriting")
    print(f"   follow-up: {FOLLOW_UP!r}; needs a rewrite: {needs_rewrite(FOLLOW_UP, HISTORY)}")
    request = rewrite_request(FOLLOW_UP, HISTORY)
    print(f"   rewrite request: 1 small call, maxTokens={request['inferenceConfig']['maxTokens']}")
    print(f"   search query used: {parse_rewrite(SCRIPTED_REWRITE, FOLLOW_UP)!r}")
    print(f"   an unusable reply falls back to: {parse_rewrite('', FOLLOW_UP)!r}")

    print("\n2. Freshness")
    kept, dropped = drop_superseded(CHUNKS)
    print(f"   dropped older version: {[e.ref for e in dropped]}")

    print("\n3. Selection and ordering (strongest passages at the start and the end)")
    chosen = order_for_prompt(select_evidence(kept, min_score=0.3, max_tokens=200))
    print(f"   order: {[e.ref.rsplit('/', 1)[-1] for e in chosen]}")

    print("\n4. The evidence block the model receives")
    print(evidence_text(chosen, salt_factory=lambda: "demo02"))

    print("\n5. Retrieval metrics on labelled questions (scripted rankings)")
    cases = load_cases()
    for name, ranked in cases["settings"].items():
        print(
            f"   {name:30} recall@3={recall_at_k(ranked, cases['relevant'], 3):.2f}"
            f"  MRR={mean_reciprocal_rank(ranked, cases['relevant']):.2f}"
        )


if __name__ == "__main__":
    main()

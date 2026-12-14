"""Run a labelled policy-Q&A workload through no cache, an exact cache and semantic caches.

Every question carries the *topic* of its correct answer. A cached answer whose topic differs from the
question's topic is a **false hit**: the user got the wrong answer. The sweep reports, for each setting,
model calls saved and false hits served, so you can see the trade-off instead of guessing a threshold.

The model replies are scripted (``FakeBedrockRuntime``), so token and cost figures are approximate and the
answers are fixed text. Similarity scores come from the offline ``HashingEmbedder`` and will differ for a
real embedding model: re-run the sweep with your embedder before choosing a threshold.
"""

from __future__ import annotations

import json
from typing import Any

from examples.m07_response_caching.break_even import (
    break_even_hit_rate,
    expected_saving_per_request,
    prompt_cache_break_even,
)
from examples.m07_response_caching.cache import HashingEmbedder, ResponseCache, Scope, normalize
from tools.cost_model import bedrock_cost
from tools.live import model_id
from tools.mocks import FakeBedrockRuntime

SYSTEM = "Answer travel-policy questions in one sentence, using only company policy."
TENANT_A = Scope(model_id=model_id(), prompt_version="policy-qa-v3", tenant="meridian-emea")
TENANT_B = Scope(model_id=model_id(), prompt_version="policy-qa-v3", tenant="meridian-apac")

ANSWERS = {
    "approval_3000": "Yes. Any trip above 3000 USD needs written manager approval before booking.",
    "approval_2000": "Not by default. Approval is required only above 3000 USD.",
    "below_3000": "No manager approval is needed below 3000 USD; normal checks still apply.",
    "hotel_reason": "Hotel rates above 200 USD per night need a documented reason.",
    "flight_reason": "Business class needs a director exception; economy needs no reason.",
    "status": "REQ-1001 is travel_booked.",
}

# (scope, question, topic of the correct answer). Order matters: earlier answers seed the cache.
WORKLOAD: list[tuple[Scope, str, str]] = [
    (TENANT_A, "Do bookings above 3000 USD need approval?", "approval_3000"),
    (TENANT_A, "do bookings above 3000 usd need approval", "approval_3000"),  # exact after normalizing
    (TENANT_A, "Does a booking above 3000 USD need approval?", "approval_3000"),  # true paraphrase
    (TENANT_A, "Do bookings above 2000 USD need approval?", "approval_2000"),  # similar words, other number
    (TENANT_A, "Do bookings below 3000 USD need approval?", "below_3000"),  # similar words, opposite meaning
    (TENANT_A, "What hotel rate needs a documented reason?", "hotel_reason"),
    (TENANT_A, "Which hotel rates need a documented reason?", "hotel_reason"),  # true paraphrase
    (TENANT_A, "What flight class needs a documented reason?", "flight_reason"),  # similar words, other topic
    (TENANT_A, "What is the status of REQ-1001?", "status"),  # live data: never cached
    (TENANT_B, "Do bookings above 3000 USD need approval?", "approval_3000"),  # other tenant: separate scope
]
_TOPIC_OF = {normalize(q): t for _, q, t in WORKLOAD}

SETTINGS: list[tuple[str, dict[str, Any] | None]] = [
    ("no cache", None),
    ("exact only", {"embedder": False}),
    ("semantic 0.95 + number guard", {"threshold": 0.95}),
    ("semantic 0.85 + number guard", {"threshold": 0.85}),
    ("semantic 0.85, no number guard", {"threshold": 0.85, "number_guard": False}),
    ("semantic 0.80 + number guard", {"threshold": 0.80}),
    ("semantic 0.75 + number guard", {"threshold": 0.75}),
]


def _responder(request: dict[str, Any]) -> dict[str, str]:
    question = request["messages"][-1]["content"][0]["text"]
    return {"text": ANSWERS[_TOPIC_OF[normalize(question)]]}


def run_setting(options: dict[str, Any] | None, embedder_factory: Any = HashingEmbedder) -> dict[str, Any]:
    """Run the workload once. Answers always come from the scripted fake, so false hits stay detectable.

    ``embedder_factory`` lets a live run swap in a real embedding model while keeping the labelled answers.
    """
    from tools.mocks import langchain_bedrock_chat

    fake = FakeBedrockRuntime(responder=_responder)
    model = langchain_bedrock_chat(fake, model_id())  # always offline: only the embedder may be live

    def call(question: str) -> str:
        return str(model.invoke([("system", SYSTEM), ("human", question)]).text)

    cache = None
    if options is not None:
        embedder = None if options.get("embedder") is False else embedder_factory()
        cache = ResponseCache(
            embedder=embedder,
            threshold=options.get("threshold", 0.85),
            number_guard=options.get("number_guard", True),
        )
    false_hits: list[dict[str, str]] = []
    for scope, question, topic in WORKLOAD:
        answer = call(question) if cache is None else cache.answer(question, scope, call)
        if answer != ANSWERS[topic]:
            false_hits.append({"question": question, "served": answer})
    stats = cache.stats if cache else None
    return {
        "model_calls": len(fake.calls),
        "exact_hits": stats.exact_hits if stats else 0,
        "semantic_hits": stats.semantic_hits if stats else 0,
        "embedding_calls": stats.embedding_calls if stats else 0,
        "rejected_by_number_guard": stats.rejected_by_number_guard if stats else 0,
        "false_hits": false_hits,
        "cost_usd": bedrock_cost(model_id(), fake.total_usage)["total"],
    }


def sweep(embedder_factory: Any = HashingEmbedder) -> list[dict[str, Any]]:
    return [{"setting": name, **run_setting(options, embedder_factory)} for name, options in SETTINGS]


def main() -> None:
    rows = sweep()
    base = rows[0]
    print(
        f"{'Setting':<34}{'Model calls':>12}{'Exact':>7}{'Semantic':>10}{'Guarded':>9}"
        f"{'False hits':>12}{'Cost vs none':>14}"
    )
    for r in rows:
        change = round((r["cost_usd"] - base["cost_usd"]) / base["cost_usd"] * 100)
        print(
            f"{r['setting']:<34}{r['model_calls']:>12}{r['exact_hits']:>7}{r['semantic_hits']:>10}"
            f"{r['rejected_by_number_guard']:>9}{len(r['false_hits']):>12}{change:>13}%"
        )
    for r in rows:
        for miss in r["false_hits"]:
            print(f"  FALSE HIT [{r['setting']}]: {miss['question']!r} got {miss['served']!r}")

    print("\nPrompt caching break-even (uses of one prefix within the TTL):")
    for model in (model_id(), model_id(small=True)):
        print(" ", json.dumps(prompt_cache_break_even(model)))

    avoided = base["cost_usd"] / base["model_calls"]
    print("\nResponse caching: hit rate needed if one lookup costs a given share of one model call:")
    for share in (0.01, 0.05, 0.20):
        print(
            f"  lookup = {share:.0%} of a call -> "
            f"break-even hit rate {break_even_hit_rate(share * avoided, avoided):.0%}"
        )
    risky = expected_saving_per_request(
        hit_rate=0.4,
        false_hit_rate=0.02,
        avoided_cost_per_hit=avoided,
        lookup_cost=0.05 * avoided,
        false_hit_cost=500 * avoided,
    )
    print(
        "  40% hits, 2% false hits, a false hit costing 500 model calls: "
        f"net per request {risky / avoided:+.2f} calls"
    )
    print(
        "\nOffline: scripted answers, approximate tokens, trigram similarity. "
        "Re-tune with your real embedder."
    )


if __name__ == "__main__":
    main()

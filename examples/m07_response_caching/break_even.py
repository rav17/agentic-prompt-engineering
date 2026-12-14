"""When does caching pay? Break-even arithmetic from the repository's price snapshot.

Two different caches, two different questions:

* **Prompt caching** (Bedrock): a cache write costs more than normal input, a cache read costs much less.
  How many uses of the same prefix, within the time-to-live, before caching is cheaper than not caching?
* **Response caching** (your application): every request pays for a lookup (an embedding call and a vector
  search for semantic caching). A hit avoids a whole model call. What hit rate makes the lookups pay, and
  how much does a false hit cost the business?

Rates come from ``tools/pricing.yaml`` via ``tools.cost_model.model_rates``. Embedding prices are not in the
snapshot, so the response-cache functions take the lookup cost as an input instead of inventing a price.
"""

from __future__ import annotations

import math
from typing import Any

from tools.cost_model import model_rates


def prompt_cache_break_even(model_id: str) -> dict[str, Any]:
    """Smallest number of uses of one cached prefix that costs less than sending it uncached each time.

    Uncached, n uses cost ``n x input``. Cached, they cost ``write + (n - 1) x read``. Caching is cheaper
    when ``n > (write - read) / (input - read)``. Cache minimum sizes and the TTL still apply: a prefix
    below the model's minimum is never cached, and uses after the TTL expires pay the write again.
    """
    rates = model_rates(model_id)
    if "cache_read" not in rates:
        return {"model": rates["model_key"], "supported": False}
    write, read, normal = rates.get("cache_write", 0.0), rates["cache_read"], rates["input"]
    threshold = (write - read) / (normal - read)
    uses = max(1, math.floor(threshold) + 1)
    return {
        "model": rates["model_key"],
        "supported": True,
        "write_vs_input": round(write / normal, 3),
        "read_vs_input": round(read / normal, 3),
        "uses_to_break_even": uses,
    }


def break_even_hit_rate(lookup_cost: float, avoided_cost_per_hit: float) -> float:
    """Hit rate at which response-cache lookups pay for themselves (ignoring false hits)."""
    if avoided_cost_per_hit <= 0:
        raise ValueError("a hit must avoid some cost")
    return lookup_cost / avoided_cost_per_hit


def expected_saving_per_request(
    *,
    hit_rate: float,
    false_hit_rate: float,
    avoided_cost_per_hit: float,
    lookup_cost: float,
    false_hit_cost: float,
) -> float:
    """Net saving per request. Negative means the cache loses money once wrong answers are counted.

    ``false_hit_cost`` is the business cost of serving a wrong cached answer (a support ticket, a wrong
    booking decision). It is usually far larger than a model call, which is why thresholds must be strict.
    """
    return hit_rate * avoided_cost_per_hit - lookup_cost - false_hit_rate * false_hit_cost

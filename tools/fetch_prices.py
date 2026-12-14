"""Build ``tools/pricing.yaml`` from the AWS Price List bulk API.

The Price List is public JSON (no AWS credentials needed). This script keeps only the rates the library uses:
a few Bedrock models (input, output, cache read, cache write) and AgentCore Runtime, Memory and Gateway.
Every lesson reads prices from the generated YAML, so prose never hard-codes a price.

Usage::

    python -m tools.fetch_prices                       # download us-east-1, cache in .pricecache/
    python -m tools.fetch_prices --offline-dir DIR     # read <Offer>.json or <Offer>-<region>.json from DIR
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import urllib.request
from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml

BASE_URL = "https://pricing.us-east-1.amazonaws.com"
FOUNDATION_MODELS = "AmazonBedrockFoundationModels"
BEDROCK = "AmazonBedrock"
AGENTCORE = "AmazonBedrockAgentCore"
OFFERS = (FOUNDATION_MODELS, BEDROCK, AGENTCORE)
DEFAULT_OUT = Path(__file__).with_name("pricing.yaml")
CACHE_DIR = Path(__file__).resolve().parent.parent / ".pricecache"
PRICING_PAGES = {
    "bedrock": "https://aws.amazon.com/bedrock/pricing/",
    "agentcore": "https://aws.amazon.com/bedrock/agentcore/pricing/",
}

# key -> how to find the model in the Price List. Keys are substrings of Bedrock model IDs.
MODELS: dict[str, dict[str, str]] = {
    "claude-sonnet-5-5": {
        "name": "Claude Sonnet 5.5",
        "offer": FOUNDATION_MODELS,
        "servicename": "Claude Sonnet 5.5 (Amazon Bedrock Edition)",
    },
    "claude-haiku-5-5": {
        "name": "Claude Haiku 5.5",
        "offer": FOUNDATION_MODELS,
        "servicename": "Claude Haiku 5.5 (Amazon Bedrock Edition)",
    },
    "claude-opus-5-5": {
        "name": "Claude Opus 5.5",
        "offer": FOUNDATION_MODELS,
        "servicename": "Claude Opus 5.5 (Amazon Bedrock Edition)",
    },
    "nova-micro": {"name": "Amazon Nova Micro", "offer": BEDROCK, "code": "NovaMicro"},
    "nova-lite": {"name": "Amazon Nova Lite", "offer": BEDROCK, "code": "NovaLite"},
    "nova-pro": {"name": "Amazon Nova Pro", "offer": BEDROCK, "code": "NovaPro"},
    "nova-2-lite": {"name": "Amazon Nova 2 Lite", "offer": BEDROCK, "code": "Nova2.0Lite"},
}

# Anthropic-on-Bedrock usage types, e.g. USE1-MP:USE1_cache_write_tokens_1h_long_ctx_global_standard-Units
_FM_RE = re.compile(
    r"_(?P<kind>input|output|cache_read|cache_write)_tokens(?P<h1>_1h)?(?P<long>_long_ctx)?"
    r"(?P<glob>_global)?_standard-Units$"
)
# Nova usage types, e.g. USE1-Nova2.0Lite-cache-read-input-token-count-cross-region-global
_NOVA_KINDS = {
    "input-tokens": "input",
    "output-tokens": "output",
    "cache-read-input-token-count": "cache_read",
    "cache-write-input-token-count": "cache_write",
}
_NOVA_RE = re.compile(
    r"^[A-Z0-9]+-(?P<code>Nova[\w.]+?)-(?P<kind>"
    + "|".join(_NOVA_KINDS)
    + r")(?P<glob>-cross-region-global)?$"
)

# AgentCore usage types without the region prefix ("USE1-").
AGENTCORE_RATES: dict[str, dict[str, Any]] = {
    "runtime": {
        "consumption_v2_arm": {
            "vcpu_hour": "Runtime:Consumption-based:vCPU-v2",
            "gb_hour": "Runtime:Consumption-based:Memory-v2",
        },
        "consumption_v2_x86": {
            "vcpu_hour": "Runtime:Consumption-based:vCPU-v2-x86",
            "gb_hour": "Runtime:Consumption-based:Memory-v2-x86",
        },
        "committed_baseline_v2_arm": {
            "vcpu_hour": "Runtime:Committed-baseline:vCPU-v2",
            "gb_hour": "Runtime:Committed-baseline:Memory-v2",
        },
        "committed_baseline_v2_x86": {
            "vcpu_hour": "Runtime:Committed-baseline:vCPU-v2-x86",
            "gb_hour": "Runtime:Committed-baseline:Memory-v2-x86",
        },
    },
    "memory": {
        "stm_ingest_per_gb": "Memory:Consumption-based:STM-Ingest",
        "stm_read_per_gb": "Memory:Consumption-based:STM-Read",
        "stm_storage_per_gb_month": "Memory:Consumption-based:STM-Storage",
        "ltm_storage_builtin_per_record_month": (
            "Memory:Consumption-based:Long-Term-Memory-Storage:Built-in-memory"
        ),
        "ltm_storage_override_per_record_month": (
            "Memory:Consumption-based:Long-Term-Memory-Storage:Custom-memory"
        ),
        "ltm_retrieval_per_request": "Memory:Consumption-based:Long-Term-Memory-Retrieval",
    },
    "gateway": {
        "api_invocation": "Gateway:Consumption-based:API-Invocations",
        "search_api_invocation": "Gateway:Consumption-based:Search-API",
        "tool_index_month": "Gateway:Consumption-based:Tool-Indexing",
    },
}


def offer_url(offer: str, region: str) -> str:
    return f"{BASE_URL}/offers/v1.0/aws/{offer}/current/{region}/index.json"


def load_offer(
    offer: str, region: str, offline_dir: Path | None = None, refresh: bool = False
) -> dict[str, Any]:
    """Read one regional offer file from ``offline_dir``, the local cache, or the Price List API."""
    if offline_dir is not None:
        for name in (f"{offer}-{region}.json", f"{offer}.json"):
            path = offline_dir / name
            if path.exists():
                return json.loads(path.read_text(encoding="utf-8"))
        raise FileNotFoundError(f"{offer}: no {offer}-{region}.json or {offer}.json in {offline_dir}")
    cached = CACHE_DIR / f"{offer}-{region}.json"
    if cached.exists() and not refresh:
        return json.loads(cached.read_text(encoding="utf-8"))
    with urllib.request.urlopen(offer_url(offer, region), timeout=120) as resp:  # noqa: S310 - fixed https URL
        data = resp.read()
    CACHE_DIR.mkdir(exist_ok=True)
    cached.write_bytes(data)
    return json.loads(data)


def _on_demand(offer: dict[str, Any], region: str):
    """Yield (attributes, unit, usd) for every on-demand price dimension in ``region``."""
    terms = offer.get("terms", {}).get("OnDemand", {})
    for sku, product in offer.get("products", {}).items():
        attrs = product.get("attributes", {})
        if attrs.get("regionCode") != region:
            continue
        for term in terms.get(sku, {}).values():
            for dim in term.get("priceDimensions", {}).values():
                yield attrs, dim.get("unit", ""), Decimal(dim["pricePerUnit"]["USD"])


def _per_million(unit: str, usd: Decimal) -> float:
    scale = {"1M tokens": 1, "1K tokens": 1000}.get(unit)
    if scale is None:
        raise ValueError(f"unexpected token unit {unit!r}")
    return float(usd * scale)


def _tier_name(glob: bool, long_ctx: bool) -> str:
    return ("global" if glob else "standard") + ("_long_ctx" if long_ctx else "")


def extract_models(offers: dict[str, dict[str, Any]], region: str) -> dict[str, Any]:
    models: dict[str, Any] = {}
    for key, spec in MODELS.items():
        tiers: dict[str, dict[str, float]] = {}
        for attrs, unit, usd in _on_demand(offers[spec["offer"]], region):
            usage = attrs.get("usagetype", "")
            if spec["offer"] == FOUNDATION_MODELS:
                if attrs.get("servicename") != spec["servicename"]:
                    continue
                m = _FM_RE.search(usage)
                if not m:
                    continue
                field = m["kind"] + ("_1h" if m["h1"] else "")
                tier = _tier_name(bool(m["glob"]), bool(m["long"]))
            else:
                m = _NOVA_RE.match(usage)
                if not m or m["code"] != spec["code"]:
                    continue
                field = _NOVA_KINDS[m["kind"]]
                tier = _tier_name(bool(m["glob"]), False)
            tiers.setdefault(tier, {})[field] = _per_million(unit, usd)
        if not tiers:
            raise LookupError(f"no on-demand token prices found for {key} in {region}")
        models[key] = {"name": spec["name"], **{t: dict(sorted(v.items())) for t, v in sorted(tiers.items())}}
    return models


def extract_agentcore(offer: dict[str, Any], region: str) -> dict[str, Any]:
    by_usage = {
        attrs.get("usagetype", "").split("-", 1)[-1]: float(usd)
        for attrs, _, usd in _on_demand(offer, region)
    }

    def resolve(node: Any) -> Any:
        if isinstance(node, dict):
            return {k: resolve(v) for k, v in node.items()}
        if node not in by_usage:
            raise LookupError(f"AgentCore usage type {node!r} not found in {region}")
        return by_usage[node]

    return resolve(AGENTCORE_RATES)


def build_pricing(offers: dict[str, dict[str, Any]], region: str, retrieved_on: str) -> dict[str, Any]:
    return {
        "currency": "USD",
        "region": region,
        "retrieved_on": retrieved_on,
        "sources": {
            offer: {
                "source_url": offer_url(offer, region),
                "publication_date": offers[offer].get("publicationDate"),
            }
            for offer in OFFERS
        },
        "pricing_pages": PRICING_PAGES,
        "notes": [
            "Generated by tools/fetch_prices.py. Do not edit by hand; re-run the script instead.",
            "Model prices are USD per 1M tokens. 'global' = global cross-Region inference profile (global.*);"
            " 'standard' = in-Region or geographic profile. *_long_ctx tiers apply to long-context requests.",
            "Runtime prices are per vCPU-hour and per GB-hour."
            " consumption_v2_arm is the default (Runtime v2, arm64).",
            "Memory: STM ingest/read per GB (each event billed between 12 KB and 64 KB),"
            " storage per GB-month; LTM per stored record per month and per"
            " retrieve-memory-records request. 'override' = built-in with override strategies"
            " (model usage billed separately in your account).",
        ],
        "models": extract_models(offers, region),
        "agentcore": extract_agentcore(offers[AGENTCORE], region),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument(
        "--offline-dir", type=Path, help="read offer JSON files from this folder instead of the API"
    )
    parser.add_argument("--refresh", action="store_true", help="ignore .pricecache/ and download again")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--retrieved-on", default=dt.date.today().isoformat())
    args = parser.parse_args(argv)

    offers = {o: load_offer(o, args.region, args.offline_dir, args.refresh) for o in OFFERS}
    pricing = build_pricing(offers, args.region, args.retrieved_on)
    args.out.write_text(
        "# Generated by tools/fetch_prices.py from the AWS Price List bulk API. Do not edit by hand.\n"
        + yaml.safe_dump(pricing, sort_keys=False, width=120),
        encoding="utf-8",
    )
    print(f"wrote {args.out} ({len(pricing['models'])} models, region {args.region})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

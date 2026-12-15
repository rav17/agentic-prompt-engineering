"""Turn token counts and AgentCore usage into dollars, using ``tools/pricing.yaml``.

Every function returns a dict of line items plus ``total`` so lessons can show the formula and the result.
Numbers are estimates for teaching, not a bill. Regenerate ``pricing.yaml`` with ``tools/fetch_prices.py``.

CLI examples::

    python -m tools.cost_model bedrock --model global.anthropic.claude-sonnet-5-5 --input 1200 --output 300
    python -m tools.cost_model memory --events 100000 --avg-event-bytes 3000 --event-reads 100000 \
        --ltm-records 10000 --ltm-retrievals 20000
    python -m tools.cost_model runtime --cpu-seconds 60 --vcpu 1 --memory 300x1,150x2,150x2.5
    python -m tools.cost_model gateway --help
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable, Mapping
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

DEFAULT_PRICING = Path(__file__).with_name("pricing.yaml")
GB = 1_000_000_000  # decimal GB, as in the AgentCore pricing page's worked example
MILLION = 1_000_000
KB = 1000  # decimal, as in the pricing page's worked example (100,000 x 12 KB = 1.2 GB)
MIN_BILLED_EVENT_BYTES = 12 * KB
MAX_BILLED_EVENT_BYTES = 64 * KB


def billed_event_bytes(size: int) -> int:
    """Billable size of one short-term AgentCore Memory event: clamp(size, 12 KB, 64 KB)."""
    return min(max(size, MIN_BILLED_EVENT_BYTES), MAX_BILLED_EVENT_BYTES)


_USAGE_ALIASES = {
    "input": ("input", "inputTokens", "input_tokens"),
    "output": ("output", "outputTokens", "output_tokens"),
    "cache_read": ("cache_read", "cacheReadInputTokens", "cache_read_input_tokens"),
    "cache_write": ("cache_write", "cacheWriteInputTokens", "cache_creation_input_tokens"),
    "cache_write_1h": ("cache_write_1h",),
}


@lru_cache(maxsize=4)
def _load(path: str) -> dict[str, Any]:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def load_pricing(path: str | Path | None = None) -> dict[str, Any]:
    return _load(str(path or DEFAULT_PRICING))


def model_rates(
    model_id: str, pricing: Mapping[str, Any] | None = None, long_context: bool = False
) -> dict[str, Any]:
    """Find per-1M-token rates for a Bedrock model ID such as ``global.anthropic.claude-sonnet-5-5``.

    The longest ``models`` key contained in the ID wins. ``global.*`` IDs use the ``global`` tier when the
    Price List has one; everything else uses ``standard``.
    """
    pricing = pricing or load_pricing()
    matches = [k for k in pricing["models"] if k in model_id]
    if not matches:
        raise KeyError(f"no prices for {model_id!r}; known: {', '.join(pricing['models'])}")
    key = max(matches, key=len)
    entry = pricing["models"][key]
    tier = "global" if model_id.startswith("global.") and "global" in entry else "standard"
    if long_context:
        tier += "_long_ctx"
    if tier not in entry:
        raise KeyError(f"{key} has no {tier!r} tier in pricing.yaml")
    return {"model_key": key, "tier": tier, **entry[tier]}


def normalize_usage(usage: Mapping[str, Any]) -> dict[str, int]:
    """Accept Converse (``inputTokens``), LangChain (``input_tokens``) or short (``input``) names."""
    out = {}
    for field, names in _USAGE_ALIASES.items():
        out[field] = int(next((usage[n] for n in names if usage.get(n) is not None), 0))
    return out


def bedrock_cost(
    model_id: str,
    usage: Mapping[str, Any],
    *,
    pricing: Mapping[str, Any] | None = None,
    long_context: bool = False,
) -> dict[str, Any]:
    """Cost of one or more model calls. ``usage`` is a Converse ``usage`` dict or a summed equivalent.

    In Converse responses ``inputTokens`` excludes cached tokens, so the three input buckets do not overlap.
    """
    rates = model_rates(model_id, pricing, long_context)
    u = normalize_usage(usage)
    items = {}
    for field in ("input", "output", "cache_read", "cache_write", "cache_write_1h"):
        if u[field]:
            if field not in rates:
                raise KeyError(f"{rates['model_key']} has no {field} price")
            items[field] = u[field] * rates[field] / MILLION
    return {
        "model_key": rates["model_key"],
        "tier": rates["tier"],
        "tokens": u,
        "items": items,
        "total": sum(items.values()),
    }


def sum_usage(usages: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    total = dict.fromkeys(_USAGE_ALIASES, 0)
    for usage in usages:
        for k, v in normalize_usage(usage).items():
            total[k] += v
    return total


def memory_stm_cost(
    event_sizes: Iterable[int] = (),
    *,
    events: int = 0,
    avg_event_bytes: int = 0,
    event_reads: int | None = None,
    storage_months: float = 1.0,
    pricing: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Short-term memory: ingestion and reads billed per GB with a 12 KB min / 64 KB max per event,
    storage billed per GB-month on the actual size.

    Pass exact ``event_sizes`` (bytes) or ``events`` x ``avg_event_bytes``. ``event_reads`` is how many events
    are read back (ListEvents/GetEvent); it defaults to one read per event.
    """
    rates = (pricing or load_pricing())["agentcore"]["memory"]
    sizes = list(event_sizes) or [avg_event_bytes] * events
    billed = sum(billed_event_bytes(s) for s in sizes)
    actual = sum(sizes)
    reads = len(sizes) if event_reads is None else event_reads
    billed_per_event = billed / len(sizes) if sizes else 0
    read_bytes = reads * billed_per_event
    items = {
        "stm_ingest": billed / GB * rates["stm_ingest_per_gb"],
        "stm_read": read_bytes / GB * rates["stm_read_per_gb"],
        "stm_storage": actual / GB * storage_months * rates["stm_storage_per_gb_month"],
    }
    return {
        "events": len(sizes),
        "billed_gb": billed / GB,
        "actual_gb": actual / GB,
        "read_gb": read_bytes / GB,
        "items": items,
        "total": sum(items.values()),
    }


def memory_ltm_cost(
    records_stored: float,
    retrievals: int,
    *,
    strategy: str = "builtin",
    pricing: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Long-term memory: records stored for a month and RetrieveMemoryRecords requests.

    ``strategy`` is ``builtin`` or ``override`` (built-in with override; its model calls are billed
    separately).
    """
    rates = (pricing or load_pricing())["agentcore"]["memory"]
    items = {
        "ltm_storage": records_stored * rates[f"ltm_storage_{strategy}_per_record_month"],
        "ltm_retrieval": retrievals * rates["ltm_retrieval_per_request"],
    }
    return {"items": items, "total": sum(items.values())}


def runtime_cost(
    cpu_seconds: float,
    vcpu: float,
    memory_profile: Iterable[tuple[float, float]],
    *,
    plan: str = "consumption_v2_arm",
    pricing: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """AgentCore Runtime cost for one session.

    ``cpu_seconds`` counts only active processing (CPU is not billed during I/O wait). ``memory_profile`` is
    a list of ``(seconds, GB)`` segments covering the time memory is held.
    """
    rates = (pricing or load_pricing())["agentcore"]["runtime"][plan]
    gb_seconds = sum(s * gb for s, gb in memory_profile)
    items = {
        "cpu": cpu_seconds * vcpu * rates["vcpu_hour"] / 3600,
        "memory": gb_seconds * rates["gb_hour"] / 3600,
    }
    return {
        "plan": plan,
        "vcpu_seconds": cpu_seconds * vcpu,
        "gb_seconds": gb_seconds,
        "items": items,
        "total": sum(items.values()),
    }


def gateway_cost(
    invocations: int = 0,
    search_calls: int = 0,
    tools_indexed: int = 0,
    *,
    months: float = 1.0,
    pricing: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    rates = (pricing or load_pricing())["agentcore"]["gateway"]
    items = {
        "api_invocations": invocations * rates["api_invocation"],
        "search_api": search_calls * rates["search_api_invocation"],
        "tool_indexing": tools_indexed * months * rates["tool_index_month"],
    }
    return {"items": items, "total": sum(items.values())}


def _parse_profile(text: str) -> list[tuple[float, float]]:
    """Parse ``300x1,150x2`` into [(300, 1.0), (150, 2.0)] (seconds x GB)."""
    out = []
    for part in filter(None, (p.strip() for p in text.split(","))):
        seconds, gb = part.lower().split("x")
        out.append((float(seconds), float(gb)))
    return out


def format_cost(result: Mapping[str, Any], title: str = "") -> str:
    lines = [f"| {title or 'Item'} | USD |", "|---|---:|"]
    lines += [f"| {k} | {v:.6f} |" for k, v in result["items"].items()]
    lines.append(f"| **total** | **{result['total']:.6f}** |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Estimate Bedrock and AgentCore costs from pricing.yaml")
    parser.add_argument("--pricing", type=Path, default=DEFAULT_PRICING)
    parser.add_argument("--json", action="store_true", help="print JSON instead of a Markdown table")
    sub = parser.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("bedrock", help="model tokens")
    b.add_argument("--model", required=True)
    for name in ("input", "output", "cache-read", "cache-write", "cache-write-1h"):
        b.add_argument(f"--{name}", type=int, default=0)
    b.add_argument("--calls", type=int, default=1, help="multiply by this many calls")
    b.add_argument("--long-context", action="store_true")

    m = sub.add_parser("memory", help="AgentCore Memory")
    m.add_argument("--events", type=int, default=0)
    m.add_argument("--avg-event-bytes", type=int, default=0)
    m.add_argument("--event-reads", type=int)
    m.add_argument("--storage-months", type=float, default=1.0)
    m.add_argument("--ltm-records", type=float, default=0)
    m.add_argument("--ltm-retrievals", type=int, default=0)
    m.add_argument("--strategy", choices=("builtin", "override"), default="builtin")

    r = sub.add_parser("runtime", help="AgentCore Runtime, one session")
    r.add_argument("--cpu-seconds", type=float, required=True, help="active (non-I/O-wait) seconds")
    r.add_argument("--vcpu", type=float, default=1.0)
    r.add_argument("--memory", required=True, help="seconds x GB segments, e.g. 300x1,150x2")
    r.add_argument("--plan", default="consumption_v2_arm")
    r.add_argument("--sessions", type=int, default=1)

    g = sub.add_parser("gateway", help="AgentCore Gateway usage")
    g.add_argument("--invocations", type=int, default=0, help="number of Gateway API invocations")
    g.add_argument("--search-calls", type=int, default=0, help="number of semantic search API calls")
    g.add_argument("--tools-indexed", type=int, default=0, help="number of indexed tools")
    g.add_argument("--months", type=float, default=1.0, help="months to charge indexed tools")

    args = parser.parse_args(argv)
    pricing = load_pricing(args.pricing)
    if args.cmd == "bedrock":
        usage = {
            "input": args.input,
            "output": args.output,
            "cache_read": args.cache_read,
            "cache_write": args.cache_write,
            "cache_write_1h": args.cache_write_1h,
        }
        usage = {k: v * args.calls for k, v in usage.items()}
        result = bedrock_cost(args.model, usage, pricing=pricing, long_context=args.long_context)
        title = f"{result['model_key']} ({result['tier']}) x {args.calls} call(s)"
    elif args.cmd == "memory":
        stm = memory_stm_cost(
            events=args.events,
            avg_event_bytes=args.avg_event_bytes,
            event_reads=args.event_reads,
            storage_months=args.storage_months,
            pricing=pricing,
        )
        ltm = memory_ltm_cost(args.ltm_records, args.ltm_retrievals, strategy=args.strategy, pricing=pricing)
        items = {**stm["items"], **ltm["items"]}
        result = {"items": items, "total": sum(items.values())}
        title = "AgentCore Memory (monthly)"
    elif args.cmd == "runtime":
        result = runtime_cost(
            args.cpu_seconds, args.vcpu, _parse_profile(args.memory), plan=args.plan, pricing=pricing
        )
        if args.sessions != 1:
            result["items"] = {k: v * args.sessions for k, v in result["items"].items()}
            result["total"] *= args.sessions
        title = f"AgentCore Runtime {args.plan} x {args.sessions} session(s)"
    else:
        result = gateway_cost(
            args.invocations,
            args.search_calls,
            args.tools_indexed,
            months=args.months,
            pricing=pricing,
        )
        title = f"AgentCore Gateway ({args.months:g} month(s) of tool indexing)"
    print(json.dumps(result, indent=2) if args.json else format_cost(result, title))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

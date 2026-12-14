"""Run the library's key examples against real Amazon Bedrock, inside a hard budget.

Requires ``PEL_LIVE=1`` and ``--yes``. Every call goes through ``workforce.runtime``'s metered session, so the
run stops before the call that would exceed ``PEL_LIVE_CAP_USD`` (default 1.00) or ``PEL_LIVE_MAX_CALLS``
(default 200). Costs are estimates from ``tools/pricing.yaml``, not your bill.

Checks, each recorded separately so one failure does not hide the others:

1. smoke      one short call to the main and the small model
2. ab_runner  verbose vs concise coordinator prompt on the golden cases (main model)
3. shot_count zero / one / few-shot classifier on six cases (small model)
4. capstone   the Strands capstone on seven scenarios, stopping at the approval step (main + small model)
5. caching    the response-cache threshold sweep with Titan Text Embeddings V2 (answers stay scripted)
6. prompt_caching  three questions sharing a long system prompt, with Strands automatic caching

Usage::

    PEL_LIVE=1 PEL_MODEL_ID=amazon.nova-pro-v1:0 \
        python -m evals.live_validation --yes --out evals/live_results/run.json
"""

from __future__ import annotations

import argparse
import json
import time
import traceback
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from evals.judge import first_json_object
from tools.live import is_live, load_env, model_id, region
from tools.live_budget import BudgetExceeded
from workforce.runtime import langchain_model, live_meter, live_session, strands_model

# Phase the capstone *should* reach for each scenario message, by design.
CAPSTONE_EXPECTED = {
    "welder_houston": "awaiting_approval",
    "electrician_chennai": "awaiting_approval",
    "big_crew_needs_manager": "awaiting_approval",
    "shortfall": "escalated",
    "missing_dates": "needs_info",
    "status": "status_reported",
    "out_of_scope": "out_of_scope",
}


def smoke() -> dict[str, Any]:
    out = {}
    for label, small in (("main", False), ("small", True)):
        reply = langchain_model(None, small=small, max_tokens=20).invoke(
            [("human", "Reply with the word OK.")]
        )
        out[label] = {"model": model_id(small=small), "text": str(reply.text).strip()[:40]}
    return out


def ab_runner() -> dict[str, Any]:
    from examples.m09_evaluation.ab_runner import run_ab
    from workforce import prompts

    result = run_ab(prompts.load("coordinator_verbose"), prompts.load("coordinator"))
    return result


def shot_count() -> dict[str, Any]:
    from examples.m03_shot_count.shot_count import (
        CASES,
        VARIANTS,
        build_prompt,
        extra_tokens_per_extra_pass,
        score,
    )

    model = langchain_model(None, small=True, max_tokens=60, temperature=0)
    scores, raw = {}, {}
    for variant, shots in VARIANTS.items():
        replies = []
        for case in CASES:
            text = str(
                model.invoke([("system", build_prompt(shots)), ("human", f"Message: {case['input']}")]).text
            )
            parsed = first_json_object(text) or {}
            replies.append(str(parsed.get("category", "unparsed")))
        raw[variant] = replies
        scores[variant] = score(variant, replies)
    return {
        "replies": raw,
        "pass_rate": {v: s.pass_rate for v, s in scores.items()},
        "prompt_tokens_approx": {v: s.prompt_tokens for v, s in scores.items()},
        "one_vs_zero_tokens_per_extra_pass": extra_tokens_per_extra_pass(
            scores["zero-shot"], scores["one-shot"]
        ),
        "few_vs_one_tokens_per_extra_pass": extra_tokens_per_extra_pass(
            scores["one-shot"], scores["few-shot"]
        ),
    }


def capstone() -> dict[str, Any]:
    from capstone import pipeline as p
    from capstone import strands_app
    from capstone.scripts import SCENARIOS
    from workforce.policy import Principal, ToolGateway

    results = {}
    for name, expected in CAPSTONE_EXPECTED.items():
        gateway = ToolGateway(Principal("capstone-user", "coordinator"))
        before = len(live_meter().calls)
        try:
            state = strands_app.run(SCENARIOS[name]["message"], gateway=gateway)
            summary = p.summary(state)
            results[name] = {
                "expected": expected,
                "phase": summary.get("phase"),
                "ok": summary.get("phase") == expected,
                "category": summary.get("category"),
                "request": summary.get("request"),
                "plan_corrected": summary.get("plan_corrected"),
                "total_usd": summary.get("total_usd"),
                "approver_role": summary.get("approver_role"),
                "bookings": len(gateway.backend.bookings),
                "model_calls": len(live_meter().calls) - before,
            }
        except BudgetExceeded:
            raise
        except Exception as exc:  # record and continue: one bad reply should not hide the other scenarios
            results[name] = {
                "expected": expected,
                "ok": False,
                "error": f"{type(exc).__name__}: {str(exc)[:300]}",
            }
    return {"passed": sum(r["ok"] for r in results.values()), "total": len(results), "scenarios": results}


def caching() -> dict[str, Any]:
    from examples.m07_response_caching import demo
    from examples.m07_response_caching.cache import BedrockEmbedder, cosine

    client = live_session().client("bedrock-runtime")
    memo: dict[str, list[float]] = {}
    real = BedrockEmbedder(client)

    class MemoEmbedder:
        """Embed each distinct question once across all settings, to keep the call count small."""

        calls = 0

        def embed(self, text: str) -> list[float]:
            if text not in memo:
                memo[text] = real.embed(text)
            return memo[text]

    rows = demo.sweep(embedder_factory=MemoEmbedder)
    base = "Do bookings above 3000 USD need approval?"
    pairs = [
        "Does a booking above 3000 USD need approval?",
        "Do bookings above 2000 USD need approval?",
        "Do bookings below 3000 USD need approval?",
    ]
    similarity = {q: round(cosine(MemoEmbedder().embed(base), MemoEmbedder().embed(q)), 3) for q in pairs}
    return {
        "embedder": real.model_id,
        "embedding_calls": real.calls,
        "embedding_input_tokens": real.input_tokens,
        "similarity_to_above_3000": similarity,
        "sweep": [
            {
                k: r[k]
                for k in ("setting", "model_calls", "exact_hits", "semantic_hits", "rejected_by_number_guard")
            }
            | {"false_hits": [f["question"] for f in r["false_hits"]]}
            for r in rows
        ],
    }


def prompt_caching() -> dict[str, Any]:
    from strands import Agent
    from strands.models.model import CacheConfig

    from examples.m07_bedrock_prompt_caching.common import QUESTIONS, SYSTEM_PROMPT

    start = len(live_meter().calls)
    agent = Agent(
        model=strands_model(None, cache_config=CacheConfig(strategy="auto"), max_tokens=150),
        system_prompt=SYSTEM_PROMPT,
        callback_handler=None,
    )
    for question in QUESTIONS:
        agent(question)
    calls = live_meter().calls[start:]
    return {
        "model": model_id(),
        "per_call": [
            {
                k: c["usage"].get(k, 0)
                for k in ("inputTokens", "cacheReadInputTokens", "cacheWriteInputTokens")
            }
            for c in calls
        ],
    }


CHECKS: dict[str, Callable[[], dict[str, Any]]] = {
    "smoke": smoke,
    "ab_runner": ab_runner,
    "shot_count": shot_count,
    "capstone": capstone,
    "caching": caching,
    "prompt_caching": prompt_caching,
}


def main() -> None:
    load_env()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--yes", action="store_true", help="confirm that live, billable calls may be made")
    parser.add_argument("--only", nargs="*", choices=list(CHECKS), help="run only these checks")
    parser.add_argument("--out", type=Path, default=Path("evals/live_results/latest.json"))
    args = parser.parse_args()
    if not is_live() or not args.yes:
        raise SystemExit("Refusing: set PEL_LIVE=1 and pass --yes to make billable Bedrock calls.")

    meter = live_meter()
    report: dict[str, Any] = {
        "started": datetime.now(UTC).isoformat(timespec="seconds"),
        "region": region(),
        "main_model": model_id(),
        "small_model": model_id(small=True),
        "limits": {"cap_usd": meter.cap_usd, "max_calls": meter.max_calls},
        "checks": {},
    }
    for name in args.only or list(CHECKS):
        start, calls_before = time.monotonic(), len(meter.calls)
        try:
            result = {"status": "ok", "result": CHECKS[name]()}
        except BudgetExceeded as exc:
            result = {"status": "stopped_by_budget", "error": str(exc)}
            report["checks"][name] = result
            print(f"[{name}] STOPPED: {exc}")
            break
        except Exception as exc:
            result = {
                "status": "error",
                "error": f"{type(exc).__name__}: {exc}",
                "trace": traceback.format_exc()[-1500:],
            }
        result["calls"] = len(meter.calls) - calls_before
        result["seconds"] = round(time.monotonic() - start, 1)
        report["checks"][name] = result
        print(
            f"[{name}] {result['status']} - {result['calls']} calls, spent so far {meter.spent_usd:.4f} USD"
        )

    report["meter"] = meter.summary()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(
        f"\nTotal: {meter.summary()['calls']} calls, {meter.spent_usd:.4f} USD estimated. Report: {args.out}"
    )


if __name__ == "__main__":
    main()

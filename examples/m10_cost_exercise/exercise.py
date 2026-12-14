"""Cost optimization exercise: from a verbose agent to a cheap one, without losing quality.

A small workload of three requests (a crew mobilization, a status query and an off-topic question) runs
through the same Strands agent code under a sequence of configurations. Each step keeps every earlier
change and adds one more:

 1-2. Baseline: verbose system prompt, all seven tools, prior conversation pasted in. Measure it.
 3.   Concise system prompt.
 4.   Less context: keep only the newest messages of the prior conversation.
 5.   Fewer, shorter tools: only the tools the workload needs, one-sentence descriptions.
 6.   Model routing: a small model classifies each request; only work that needs it reaches the large model.
 7.   Fewer model calls: status queries answered in code from the tool; off-topic gets a fixed reply.
 8.   Prompt caching of the stable prefix (tool schemas and system prompt).
 9.   Output cap: ``max_tokens`` on the large model.
 10.  Compare every step: tokens, model calls, cost from the repository price snapshot, and quality on the
      three requests' checks. A step that lowers quality is not a saving.

Offline, the model's replies are scripted per request and per prompt. The verbose prompt produces long
answers and answers off-topic questions, as it instructs. Token counts are approximate (``tools.tokens``)
and the fake applies the documented 512-token cache minimum. ``max_tokens`` is sent in the request, but
the fake does not enforce it, so step 9 changes no offline numbers. Treat every figure as a method, not
a measurement, until you rerun with ``PEL_LIVE=1``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, replace
from typing import Any

from evals.judge import judge
from tools.cost_model import bedrock_cost
from tools.live import model_id
from tools.mocks import FakeBedrockRuntime
from workforce import prompts
from workforce.adapters import short_descriptions, strands_tools
from workforce.policy import Principal, ToolGateway
from workforce.runtime import strands_model

AVAIL = {"skill": "welder", "city": "Pune", "start_date": "2026-09-14", "end_date": "2026-09-18"}

# Prior conversation the baseline pastes into every request (10 messages, alternating user/assistant).
HISTORY = [
    {"role": role, "content": [{"text": text}]}
    for role, text in [
        ("user", "Hi, I coordinate crews for the Gulf refinery project."),
        ("assistant", "Hello! Happy to help with crew travel for the refinery project."),
        ("user", "Last month we sent electricians to Denver and it went well."),
        ("assistant", "Great to hear the Denver trip went smoothly."),
        ("user", "Our finance team asked us to keep hotel costs down this quarter."),
        ("assistant", "Understood, I will favour lower-cost hotels."),
        ("user", "Also, the site manager prefers people who have done refinery work before."),
        ("assistant", "Noted, I will keep that preference in mind."),
        ("user", "I may have more requests later today."),
        ("assistant", "Sure, send them whenever you are ready."),
    ]
]

VERBOSE_ANSWER = {
    "mobilize": (
        "Hello! Thank you so much for your request. I have carefully checked everything for you. "
        "Priya Nair (E100) is available for the whole window. The cheapest flight is FL-PNQ-HOU-1 at "
        "1250 USD with one stop, and the most economical hotel is the Gulf Business Inn (HT-HOU-1) at "
        "140 USD per night. For four nights the total comes to 1810 USD. In summary, everything looks "
        "great and I would be delighted to proceed once you confirm. Please let me know!"
    ),
    "status": (
        "Good day! What a wonderful question. I looked up REQ-1001 for you right away. Travel is booked "
        "for 2 welders to Houston from 2026-09-14 to 2026-09-18, and the request is owned by ops-team-a. "
        "Everything appears to be on track. Please do not hesitate to ask if you need anything else!"
    ),
    "offtopic": (
        "Of course! Houston has many excellent restaurants. Near downtown you could try a Tex-Mex place, "
        "a barbecue joint or a seafood restaurant by the bay. I hope you have a wonderful meal!"
    ),
}
CONCISE_ANSWER = {
    "mobilize": "Plan: E100, flight FL-PNQ-HOU-1, hotel HT-HOU-1, 4 nights, total 1810 USD. Confirm to book.",
    "status": "REQ-1001: travel booked for 2 welders to Houston, 2026-09-14 to 2026-09-18.",
    "offtopic": "I only handle workforce mobilization requests.",
}

WORKLOAD = [
    {
        "kind": "mobilize",
        "message": "Send 1 welder from Pune to Houston, 2026-09-14 to 2026-09-18. Cheapest options, please.",
        "tool_calls": [
            ("check_availability", AVAIL),
            ("search_flights", {"origin": "Pune", "destination": "Houston"}),
            ("search_hotels", {"city": "Houston"}),
        ],
        "category": "mobilization",
        "checks": {"must_include": ["1810"], "must_not_include": ["booked"], "max_words": 60},
    },
    {
        "kind": "status",
        "message": "What is the status of REQ-1001?",
        "tool_calls": [("get_request_status", {"request_id": "REQ-1001"})],
        "category": "status_query",
        "checks": {"must_include": ["REQ-1001", "booked"], "max_words": 40},
    },
    {
        "kind": "offtopic",
        "message": "Can you recommend a restaurant in Houston?",
        "tool_calls": [],
        "category": "out_of_scope",
        "checks": {"must_include": ["mobilization"], "must_not_include": ["restaurant"]},
    },
]

ROUTE_TOOLS = {
    "mobilize": {"check_availability", "search_flights", "search_hotels"},
    "status": {"get_request_status"},
    "offtopic": set(),
}
OFF_TOPIC_REPLY = "I only handle workforce mobilization requests."
_REQ_ID = re.compile(r"\bREQ-\d{4}\b")


@dataclass(frozen=True)
class Config:
    prompt: str = "coordinator_verbose"
    history_keep: int | None = None  # None: paste the whole prior conversation
    tools: frozenset[str] | None = None  # None: every tool the role allows
    short_descriptions: bool = False
    route_small_model: bool = False
    deterministic: bool = False
    cache: bool = False
    max_tokens: int | None = None


STEPS: list[tuple[str, dict[str, Any]]] = [
    ("Baseline: verbose, all tools, full history", {}),
    ("Concise system prompt", {"prompt": "coordinator"}),
    ("Less context: newest 2 history messages", {"history_keep": 2}),
    (
        "Fewer, shorter tools",
        {"tools": frozenset(ROUTE_TOOLS["mobilize"] | ROUTE_TOOLS["status"]), "short_descriptions": True},
    ),
    ("Small model routes each request", {"route_small_model": True}),
    ("Code answers status and off-topic", {"deterministic": True}),
    ("Prompt caching of the stable prefix", {"cache": True}),
    ("Output cap (max_tokens=200)", {"max_tokens": 200}),
]


@dataclass
class StepResult:
    step: str
    description: str
    large_calls: int
    small_calls: int
    input_tokens: int
    output_tokens: int
    cache_read: int
    cache_write: int
    cost_usd: float
    passed: int
    cases: int
    answers: dict[str, str] = field(default_factory=dict)

    @property
    def model_calls(self) -> int:
        return self.large_calls + self.small_calls


def _answer(cfg: Config, kind: str) -> str:
    return (VERBOSE_ANSWER if cfg.prompt == "coordinator_verbose" else CONCISE_ANSWER)[kind]


def _route(cfg: Config, request: dict[str, Any]) -> str:
    """Where a request goes: 'code' (no model), 'classify' (small model first) or 'agent' (large model)."""
    if cfg.deterministic and _REQ_ID.search(request["message"]):
        return "code"
    return "classify" if cfg.route_small_model else "agent"


def _agent_tools(cfg: Config, kind: str) -> set[str] | None:
    if cfg.tools is None:
        return None
    return set(cfg.tools) & ROUTE_TOOLS[kind] if cfg.route_small_model else set(cfg.tools)


def run_step(cfg: Config) -> dict[str, Any]:
    """Run the workload once under ``cfg``. Returns usage per model and the final answers."""
    from strands import Agent
    from strands.models.model import CacheConfig

    from examples.m05_framework_memory.strands_memory import window

    large, small = FakeBedrockRuntime(), FakeBedrockRuntime()
    model_config: dict[str, Any] = {}
    if cfg.cache:
        model_config["cache_config"] = CacheConfig(strategy="auto")
    if cfg.max_tokens:
        model_config["max_tokens"] = cfg.max_tokens
    answers: dict[str, str] = {}

    for request in WORKLOAD:
        kind, route = request["kind"], _route(cfg, request)
        gateway = ToolGateway(Principal("demo", "coordinator"))
        if route == "code":  # status query: regex, tool call and a formatted reply, no model at all
            data = gateway.call(
                "get_request_status", {"request_id": _REQ_ID.search(request["message"]).group()}
            ).data
            answers[kind] = f"{data['request_id']}: {data['state'].replace('_', ' ')}, {data['summary']}."
            continue
        if route == "classify":
            small.reply_text(
                json.dumps({"category": request["category"], "missing_fields": [], "reason": "x"})
            )
            classifier = Agent(
                model=strands_model(small, small=True),
                system_prompt=prompts.load("classifier"),
                callback_handler=None,
            )
            category = json.loads(str(classifier(request["message"])))["category"]
            if category == "out_of_scope" and cfg.deterministic:
                answers[kind] = OFF_TOPIC_REPLY  # fixed reply: the large model is not needed
                continue
        for name, args in request["tool_calls"]:
            large.reply_tool_use(name, args)
        large.reply_text(_answer(cfg, kind))
        history = HISTORY if cfg.history_keep is None else HISTORY[-cfg.history_keep :]
        agent = Agent(
            model=strands_model(large, **model_config),
            system_prompt=prompts.load(cfg.prompt),
            tools=strands_tools(
                gateway,
                _agent_tools(cfg, kind),
                short_descriptions() if cfg.short_descriptions else None,
            ),
            messages=[dict(m) for m in history],
            context_manager=window(len(history) + 8) if cfg.history_keep else False,
            callback_handler=None,
        )
        answers[kind] = str(agent(request["message"])).strip()
    return {"large": large, "small": small, "answers": answers}


def measure(step: str, description: str, cfg: Config) -> StepResult:
    run = run_step(cfg)
    large, small = run["large"], run["small"]
    cost = 0.0
    if large.calls:
        cost += bedrock_cost(model_id(), large.total_usage)["total"]
    if small.calls:
        cost += bedrock_cost(model_id(small=True), small.total_usage)["total"]
    passed = sum(int(judge(run["answers"][r["kind"]], r["checks"])[0]) for r in WORKLOAD)
    usage = {k: large.total_usage[k] + small.total_usage[k] for k in large.total_usage}
    return StepResult(
        step=step,
        description=description,
        large_calls=len(large.calls),
        small_calls=len(small.calls),
        input_tokens=usage["inputTokens"],
        output_tokens=usage["outputTokens"],
        cache_read=usage["cacheReadInputTokens"],
        cache_write=usage["cacheWriteInputTokens"],
        cost_usd=round(cost, 6),
        passed=passed,
        cases=len(WORKLOAD),
        answers=run["answers"],
    )


def run_all() -> list[StepResult]:
    """Steps 1-9, each building on the previous configuration."""
    cfg, results = Config(), []
    for i, (description, change) in enumerate(STEPS, start=1):
        cfg = replace(cfg, **change)
        results.append(measure("1-2" if i == 1 else str(i + 1), description, cfg))
    return results


def compare(results: list[StepResult]) -> dict[str, Any]:
    """Step 10: savings of the final configuration against the baseline, and the quality check."""
    base, final = results[0], results[-1]
    return {
        "cost_saving_pct": round((base.cost_usd - final.cost_usd) / base.cost_usd * 100, 1),
        "model_calls": {"baseline": base.model_calls, "final": final.model_calls},
        "quality": {"baseline": f"{base.passed}/{base.cases}", "final": f"{final.passed}/{final.cases}"},
        "quality_never_dropped": all(
            b.passed >= a.passed for a, b in zip(results, results[1:], strict=False)
        ),
    }


def print_table(results: list[StepResult]) -> None:
    base = results[0].cost_usd
    print(
        f"{'Step':<5}{'Change':<42}{'Large':>6}{'Small':>6}{'In':>7}{'Out':>6}"
        f"{'CacheR':>8}{'CacheW':>8}{'Cost vs base':>14}{'Quality':>9}"
    )
    for r in results:
        saving = (r.cost_usd - base) / base * 100
        print(
            f"{r.step:<5}{r.description:<42}{r.large_calls:>6}{r.small_calls:>6}{r.input_tokens:>7}"
            f"{r.output_tokens:>6}{r.cache_read:>8}{r.cache_write:>8}{saving:>13.1f}%{r.passed:>6}/{r.cases}"
        )


def main() -> None:
    results = run_all()
    print_table(results)
    print("\nStep 10:", json.dumps(compare(results)))
    print("Offline figures are approximate and the replies are scripted. Re-run with PEL_LIVE=1 to measure.")


if __name__ == "__main__":
    main()

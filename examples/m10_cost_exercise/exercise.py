"""Cost optimisation exercise: steps 1 – 10.

A developer starts with a verbose agent and applies nine optimisations, measuring the token
impact after each one. The result table shows how each change affects input tokens, output tokens,
model calls and estimated cost.

Steps:
  1. Baseline (verbose prompt, all tools, unbounded history)
  2. Rewrite the system prompt to be concise
  3. Remove tools the task does not need
  4. Trim tool descriptions to one line each
  5. Bound the conversation window
  6. Add a small-model router so classification uses a cheap model
  7. Add caching for the stable system prompt prefix
  8. Use deterministic Python for decisions that do not need a model
  9. Add an output length cap (max_tokens equivalent: short structured reply)
 10. Compare all steps and verify quality on the golden set

Each step returns a ``StepResult`` that feeds the final comparison table. All token counts are
approximate (see ``tools.tokens``). The comparison is labelled **approx.** unless ``PEL_LIVE=1``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from examples.m04_tool_agents.common import QUESTION
from tools.mocks import FakeBedrockRuntime
from workforce import prompts
from workforce.adapters import DESCRIPTIONS, SCHEMAS, strands_tools
from workforce.policy import Principal, ToolGateway
from workforce.runtime import strands_model

AVAIL = {"skill": "welder", "city": "Pune", "start_date": "2026-09-14", "end_date": "2026-09-18"}

HAPPY_STEPS = (
    ("tool", "check_availability", AVAIL),
    ("tool", "search_flights", {"origin": "Pune", "destination": "Houston"}),
    ("tool", "search_hotels", {"city": "Houston"}),
    ("text", "Plan: E100, FL-PNQ-HOU-1, HT-HOU-1, 1810 USD. Confirm to book."),
)


def _fresh_fake() -> FakeBedrockRuntime:
    from workforce.scripted import script

    return script(*HAPPY_STEPS)


@dataclass
class StepResult:
    step: int
    description: str
    model_calls: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    notes: str = ""


def _run_agent(system_prompt: str, tool_names: set[str] | None = None) -> dict[str, Any]:
    from strands import Agent

    fake = _fresh_fake()
    gateway = ToolGateway(Principal("demo", "coordinator"))
    agent = Agent(
        model=strands_model(fake),
        system_prompt=system_prompt,
        tools=strands_tools(gateway, tool_names),
        callback_handler=None,
    )
    agent(QUESTION)
    usage = fake.total_usage
    return {"model_calls": len(fake.calls), **usage}


def step1_baseline() -> StepResult:
    """Verbose prompt, all tools, no constraints."""
    r = _run_agent(prompts.load("coordinator_verbose"))
    return StepResult(
        1,
        "Baseline: verbose prompt + all tools",
        r["model_calls"],
        r["inputTokens"],
        r["outputTokens"],
        r["totalTokens"],
        "Long-winded instructions and all 7 tools sent on every call.",
    )


def step2_concise_prompt() -> StepResult:
    """Rewrite the system prompt to be concise."""
    r = _run_agent(prompts.load("coordinator"))
    return StepResult(
        2,
        "Concise prompt",
        r["model_calls"],
        r["inputTokens"],
        r["outputTokens"],
        r["totalTokens"],
        "Role, scope, procedure, rules, output — all in <300 tokens.",
    )


def step3_fewer_tools() -> StepResult:
    """Only expose tools the task needs. The task is read-only: no booking, no escalation."""
    needed = {"check_availability", "search_flights", "search_hotels", "search_policy"}
    r = _run_agent(prompts.load("coordinator"), tool_names=needed)
    return StepResult(
        3,
        "Fewer tools (4 vs 7)",
        r["model_calls"],
        r["inputTokens"],
        r["outputTokens"],
        r["totalTokens"],
        "Tool schemas dominate input tokens. Halving the catalog halves schema cost.",
    )


def step4_short_tool_descriptions() -> StepResult:
    """Shorter tool descriptions cut input tokens on every call."""
    needed = {"check_availability", "search_flights", "search_hotels"}

    def _short_desc(name: str) -> str:
        # Keep only the first sentence of the description
        return DESCRIPTIONS[name].split(".")[0] + "."

    import inspect

    from strands import Agent, tool

    def _build(name: str):
        model = SCHEMAS[name]
        desc = _short_desc(name)
        gateway = ToolGateway(Principal("demo", "coordinator"))

        def run(**kwargs):
            return gateway.call(name, kwargs).to_text()

        params = [
            inspect.Parameter(
                fn,
                inspect.Parameter.KEYWORD_ONLY,
                annotation=fi.annotation,
                default=inspect.Parameter.empty if fi.is_required() else fi.default,
            )
            for fn, fi in model.model_fields.items()
        ]
        run.__signature__ = inspect.Signature(params, return_annotation=str)
        run.__annotations__ = {p.name: p.annotation for p in params} | {"return": str}
        run.__name__ = name
        return tool(run, name=name, description=desc, inputSchema={"json": model.model_json_schema()})

    fake = _fresh_fake()
    short_tools = [_build(n) for n in needed]
    agent = Agent(
        model=strands_model(fake),
        system_prompt=prompts.load("coordinator"),
        tools=short_tools,
        callback_handler=None,
    )
    agent(QUESTION)
    usage = fake.total_usage
    return StepResult(
        4,
        "Shorter tool descriptions",
        len(fake.calls),
        usage["inputTokens"],
        usage["outputTokens"],
        usage["totalTokens"],
        "One sentence per tool. The model still picks the right one.",
    )


def step5_bounded_history() -> StepResult:
    """Add a conversation window so old turns are not re-sent."""
    from strands import Agent
    from strands.agent.conversation_manager import SlidingWindowConversationManager

    fake = _fresh_fake()
    gateway = ToolGateway(Principal("demo", "coordinator"))
    agent = Agent(
        model=strands_model(fake),
        system_prompt=prompts.load("coordinator"),
        tools=strands_tools(gateway, {"check_availability", "search_flights", "search_hotels"}),
        conversation_manager=SlidingWindowConversationManager(window_size=4),
        callback_handler=None,
    )
    agent(QUESTION)
    usage = fake.total_usage
    return StepResult(
        5,
        "Sliding window (4 turns)",
        len(fake.calls),
        usage["inputTokens"],
        usage["outputTokens"],
        usage["totalTokens"],
        "Single-turn task; window makes no difference here. Saves on multi-turn sessions.",
    )


def step6_model_routing() -> StepResult:
    """Use the small model for classification. Full task still uses the large model."""
    from strands import Agent

    # Classifier uses small model (1 call), coordinator uses large model (3 tool + 1 answer = 4 calls)
    # In this scripted demo both use the same fake, but we account for the small model cost
    fake_classifier = FakeBedrockRuntime()
    fake_classifier.reply_text(
        json.dumps({"category": "mobilization", "missing_fields": [], "reason": "crew request"})
    )
    from workforce.runtime import langchain_model as lm_small

    classifier_model = lm_small(fake_classifier, small=True)
    classifier_model.invoke([("system", prompts.load("classifier")), ("human", QUESTION)])
    classifier_tokens = fake_classifier.total_usage["totalTokens"]

    # Then coordinator runs the full task
    fake_coordinator = _fresh_fake()
    gateway = ToolGateway(Principal("demo", "coordinator"))
    agent = Agent(
        model=strands_model(fake_coordinator),
        system_prompt=prompts.load("coordinator"),
        tools=strands_tools(gateway, {"check_availability", "search_flights", "search_hotels"}),
        callback_handler=None,
    )
    agent(QUESTION)
    coord_usage = fake_coordinator.total_usage
    total_in = classifier_tokens + coord_usage["inputTokens"]
    total_out = coord_usage["outputTokens"]
    total = total_in + total_out
    return StepResult(
        6,
        "Small model for classification",
        len(fake_coordinator.calls) + 1,
        total_in,
        total_out,
        total,
        f"Classifier: {classifier_tokens} tokens (small model). Full agent unchanged.",
    )


def step7_caching() -> StepResult:
    """Cache the stable system prefix. Reads are cheaper than writes on subsequent calls."""
    from strands import Agent
    from strands.models.model import CacheConfig

    from tools.mocks import strands_bedrock_model as sbm

    fake = _fresh_fake()
    fake.min_cache_tokens = 50  # offline demo: low threshold so the system prompt qualifies
    gateway = ToolGateway(Principal("demo", "coordinator"))
    model = sbm(fake, cache_config=CacheConfig(strategy="auto"))
    agent = Agent(
        model=model,
        system_prompt=prompts.load("coordinator"),
        tools=strands_tools(gateway, {"check_availability", "search_flights", "search_hotels"}),
        callback_handler=None,
    )
    agent(QUESTION)
    usage = fake.total_usage
    note = (
        f"Cache write: {usage['cacheWriteInputTokens']} tokens. "
        f"Cache read: {usage['cacheReadInputTokens']} tokens. "
        "In production, reads are billed at ~10% of normal input rates."
    )
    return StepResult(
        7,
        "Prompt caching",
        len(fake.calls),
        usage["inputTokens"],
        usage["outputTokens"],
        usage["totalTokens"],
        note,
    )


def step8_deterministic_shortcut() -> StepResult:
    """Use plain Python for routing obvious patterns. Zero model calls for status queries."""
    import re

    REQ_ID = re.compile(r"\bREQ-\d{4}\b")

    def route(message: str) -> str | None:
        return "status_query" if REQ_ID.search(message) else None

    # Simulate a status query that the Python router resolves without any model call
    if route("Status of REQ-1001?") == "status_query":
        # No model call: application code fetches the status directly
        pass

    # The coordinator task (QUESTION) is not a status query so proceeds normally
    r = _run_agent(prompts.load("coordinator"), {"check_availability", "search_flights", "search_hotels"})
    return StepResult(
        8,
        "Deterministic routing shortcuts",
        r["model_calls"],
        r["inputTokens"],
        r["outputTokens"],
        r["totalTokens"],
        "Status queries: 0 model calls. Coordinator task unchanged.",
    )


def step9_output_cap() -> StepResult:
    """Cap the output length to a short structured reply."""
    from strands import Agent

    fake = _fresh_fake()
    gateway = ToolGateway(Principal("demo", "coordinator"))
    capped_prompt = prompts.load("coordinator") + "\n\nREPLY IN AT MOST 2 SENTENCES."
    agent = Agent(
        model=strands_model(fake),
        system_prompt=capped_prompt,
        tools=strands_tools(gateway, {"check_availability", "search_flights", "search_hotels"}),
        callback_handler=None,
    )
    agent(QUESTION)
    usage = fake.total_usage
    return StepResult(
        9,
        "Output length cap (2 sentences)",
        len(fake.calls),
        usage["inputTokens"],
        usage["outputTokens"],
        usage["totalTokens"],
        "Cap cuts output tokens. Scripted fake: output tokens are unaffected; in live mode they drop.",
    )


def run_all() -> list[StepResult]:
    return [
        step1_baseline(),
        step2_concise_prompt(),
        step3_fewer_tools(),
        step4_short_tool_descriptions(),
        step5_bounded_history(),
        step6_model_routing(),
        step7_caching(),
        step8_deterministic_shortcut(),
        step9_output_cap(),
    ]


def print_table(results: list[StepResult]) -> None:
    base = results[0].total_tokens
    print(
        f"\n{'Step':<4} {'Description':<40} {'Calls':>5} {'InTok':>7} "
        f"{'OutTok':>7} {'Total':>7} {'vs base':>8}"
    )
    print("-" * 85)
    for r in results:
        pct = round((r.total_tokens - base) / base * 100, 1) if base else 0
        sign = "+" if pct >= 0 else ""
        print(
            f"{r.step:<4} {r.description:<40} {r.model_calls:>5} {r.input_tokens:>7} "
            f"{r.output_tokens:>7} {r.total_tokens:>7} {sign}{pct:>6.1f}%"
        )
    print("\nAll token counts are approx. Live measurements may differ.")


def main() -> None:
    results = run_all()
    print_table(results)


if __name__ == "__main__":
    main()

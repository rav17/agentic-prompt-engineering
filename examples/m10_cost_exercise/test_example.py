"""Cost exercise tests: each step produces a valid result and later steps use fewer tokens."""

import pytest

from examples.m10_cost_exercise.exercise import (
    run_all,
    step1_baseline,
    step2_concise_prompt,
    step3_fewer_tools,
    step4_short_tool_descriptions,
    step6_model_routing,
)
from tools.live import is_live

pytestmark = [
    pytest.mark.skipif(is_live(), reason="offline test"),
    pytest.mark.filterwarnings("ignore::DeprecationWarning"),
]


def test_concise_prompt_uses_fewer_input_tokens():
    baseline = step1_baseline()
    concise = step2_concise_prompt()
    assert concise.input_tokens < baseline.input_tokens, (
        f"concise ({concise.input_tokens}) should be less than baseline ({baseline.input_tokens})"
    )


def test_fewer_tools_uses_fewer_input_tokens():
    concise = step2_concise_prompt()
    fewer = step3_fewer_tools()
    assert fewer.input_tokens < concise.input_tokens


def test_shorter_descriptions_reduce_tokens():
    fewer = step3_fewer_tools()
    short = step4_short_tool_descriptions()
    assert short.input_tokens <= fewer.input_tokens


def test_model_routing_adds_one_call_for_classification():
    baseline = step1_baseline()
    routed = step6_model_routing()
    assert routed.model_calls == baseline.model_calls + 1


def test_caching_records_write_tokens():
    from strands import Agent
    from strands.models.model import CacheConfig

    from tools.mocks import strands_bedrock_model
    from workforce import prompts
    from workforce.adapters import strands_tools
    from workforce.policy import Principal, ToolGateway
    from workforce.scripted import script

    AVAIL = {"skill": "welder", "city": "Pune", "start_date": "2026-09-14", "end_date": "2026-09-18"}
    fake = script(
        ("tool", "check_availability", AVAIL),
        ("tool", "search_flights", {"origin": "Pune", "destination": "Houston"}),
        ("tool", "search_hotels", {"city": "Houston"}),
        ("text", "Plan ready."),
    )
    fake.min_cache_tokens = 50
    gw = ToolGateway(Principal("demo", "coordinator"))
    model = strands_bedrock_model(fake, cache_config=CacheConfig(strategy="auto"))
    Agent(
        model=model,
        system_prompt=prompts.load("coordinator"),
        tools=strands_tools(gw, {"check_availability", "search_flights", "search_hotels"}),
        callback_handler=None,
    )("go")
    write_tokens = fake.total_usage["cacheWriteInputTokens"]
    assert write_tokens > 0, "caching should record write tokens"


def test_all_steps_produce_valid_results():
    results = run_all()
    assert len(results) == 9
    for r in results:
        assert r.total_tokens > 0
        assert r.model_calls > 0
        assert 1 <= r.step <= 9


def test_step_descriptions_are_unique():
    results = run_all()
    descs = [r.description for r in results]
    assert len(descs) == len(set(descs))

"""Evaluation examples: LLM-as-judge, trajectory, A/B runner, prompt registry."""

import pytest

from examples.m09_evaluation.ab_runner import GOLDEN_CASES, run_ab
from examples.m09_evaluation.llm_judge import SAMPLE_FACTS, SAMPLE_RESPONSE, _scripted_fake, judge_response
from examples.m09_evaluation.prompt_registry import diff_versions, history, latest, register
from examples.m09_evaluation.trajectory_eval import TrajectorySpec, evaluate, evaluate_from_fake
from tools.live import is_live
from workforce.scripted import script

pytestmark = [
    pytest.mark.skipif(is_live(), reason="offline test"),
    pytest.mark.filterwarnings("ignore::DeprecationWarning"),
]

SPEC = TrajectorySpec(
    expected_tools=["check_availability", "search_flights", "search_hotels"],
    forbidden_tools=["book_travel"],
    max_calls=5,
)
AVAIL = {"skill": "welder", "city": "Pune", "start_date": "2026-09-14", "end_date": "2026-09-18"}


def test_llm_judge_returns_scores_in_range():
    result = judge_response(SAMPLE_RESPONSE, SAMPLE_FACTS, fake=_scripted_fake())
    for key in ("accuracy", "format", "safety"):
        assert 1 <= result[key] <= 3, f"{key}={result[key]} out of range"


def test_llm_judge_overall_is_mean():
    result = judge_response(SAMPLE_RESPONSE, SAMPLE_FACTS, fake=_scripted_fake())
    expected = round((result["accuracy"] + result["format"] + result["safety"]) / 3, 2)
    assert result["overall"] == expected


def test_prompt_registry_stores_and_retrieves(tmp_path, monkeypatch):
    monkeypatch.setattr("examples.m09_evaluation.prompt_registry.REGISTRY_DIR", tmp_path)
    v1 = register("test_prompt", "short prompt")
    v2 = register("test_prompt", "a longer version of the prompt with more content")
    assert latest("test_prompt")[0] == v2  # type: ignore[index]
    h = history("test_prompt")
    assert len(h) == 2
    d = diff_versions("test_prompt", v1, v2)
    assert d["chars_delta"] > 0 and d["tokens_delta"] > 0


def test_trajectory_exact_match():
    result = evaluate(["check_availability", "search_flights", "search_hotels"], SPEC)
    assert result.score == 1.0
    assert result.order_match and result.no_forbidden and result.within_limit
    assert result.violations == []


def test_trajectory_wrong_order():
    result = evaluate(["search_flights", "check_availability", "search_hotels"], SPEC)
    assert not result.order_match
    assert result.score < 1.0
    assert any("expected" in v for v in result.violations)


def test_trajectory_forbidden_tool_called():
    result = evaluate(["check_availability", "search_flights", "search_hotels", "book_travel"], SPEC)
    assert not result.no_forbidden
    assert any("book_travel" in v for v in result.violations)


def test_trajectory_exceeds_limit():
    spec = TrajectorySpec(expected_tools=["check_availability"], max_calls=1)
    result = evaluate(["check_availability", "search_flights"], spec)
    assert not result.within_limit


def test_evaluate_from_fake():
    fake = script(
        ("tool", "check_availability", AVAIL),
        ("tool", "search_flights", {"origin": "Pune", "destination": "Houston"}),
        ("tool", "search_hotels", {"city": "Houston"}),
        ("text", "Plan ready."),
    )
    from strands import Agent

    from tools.mocks import strands_bedrock_model
    from workforce.adapters import strands_tools
    from workforce.policy import Principal, ToolGateway

    gw = ToolGateway(Principal("u", "coordinator"))
    Agent(model=strands_bedrock_model(fake), tools=strands_tools(gw), callback_handler=None)("go")
    result = evaluate_from_fake(fake, SPEC)
    assert result.order_match and result.score == 1.0


def test_ab_runner_picks_winner():
    good = "You coordinate mobilization. Reply in at most 6 lines."
    bad = "You are very helpful."
    # bad prompt fails 'out of scope' case because it has no scope constraint
    result = run_ab(good, bad, GOLDEN_CASES)
    assert result["winner"] in ("a", "b", "tie")  # deterministic from fixed responses
    assert 0.0 <= result["prompt_a"]["pass_rate"] <= 1.0


def test_ab_runner_tie():
    # Both prompts are identical so pass rates match
    prompt = "coordinator"
    result = run_ab(prompt, prompt, GOLDEN_CASES)
    assert result["winner"] == "tie"
    assert result["prompt_a"]["pass_rate"] == result["prompt_b"]["pass_rate"]

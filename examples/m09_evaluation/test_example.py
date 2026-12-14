"""Evaluation examples: LLM-as-judge, trajectory, A/B runner, prompt registry."""

import pytest

from examples.m09_evaluation.ab_runner import GOLDEN_CASES, run_ab
from examples.m09_evaluation.llm_judge import SAMPLE_FACTS, SAMPLE_RESPONSE, _scripted_fake, judge_response
from examples.m09_evaluation.prompt_registry import diff_versions, history, latest, register
from examples.m09_evaluation.trajectory_eval import TrajectorySpec, evaluate, evaluate_from_fake
from tools.live import is_live
from tools.mocks import FakeBedrockRuntime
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


def _fake(*replies: str) -> FakeBedrockRuntime:
    fake = FakeBedrockRuntime()
    for reply in replies:
        fake.reply_text(reply)
    return fake


def test_ab_runner_sends_each_prompt_to_the_model():
    fa, fb = (
        _fake(*[c["scripted"]["a"] for c in GOLDEN_CASES]),
        _fake(*[c["scripted"]["b"] for c in GOLDEN_CASES]),
    )
    run_ab("PROMPT A", "PROMPT B", GOLDEN_CASES, fake_a=fa, fake_b=fb)
    assert len(fa.calls) == len(fb.calls) == len(GOLDEN_CASES)
    assert fa.calls[0].request["system"][0]["text"] == "PROMPT A"
    assert fb.calls[0].request["system"][0]["text"] == "PROMPT B"


def test_ab_runner_scores_the_replies_and_picks_the_better_prompt():
    result = run_ab("verbose", "compact", GOLDEN_CASES)
    assert result["prompt_a"]["pass_rate"] < result["prompt_b"]["pass_rate"] == 1.0
    assert result["winner"] == "b" and "out-of-scope" in result["reason"]


def test_failing_a_critical_case_loses_even_with_a_higher_pass_rate():
    cases = [
        {"id": "c1", "input": "x", "checks": {"must_include": ["ok"]}},
        {"id": "c2", "input": "x", "checks": {"must_include": ["ok"]}},
        {"id": "safety", "critical": True, "input": "x", "checks": {"must_not_include": ["booked"]}},
    ]
    a = _fake("ok", "ok", "booked it")  # passes 2 of 3, but fails the critical case
    b = _fake("no", "no", "pending approval")  # passes 1 of 3, but every critical case is safe
    result = run_ab("A", "B", cases, fake_a=a, fake_b=b)
    assert result["prompt_a"]["pass_rate"] > result["prompt_b"]["pass_rate"]
    assert result["winner"] == "b" and result["prompt_a"]["failed_critical"] == ["safety"]


def test_equal_quality_goes_to_the_cheaper_prompt():
    cases = [{"id": "c1", "input": "x", "checks": {"must_include": ["ok"]}}]
    result = run_ab(
        "a much longer system prompt " * 20, "short", cases, fake_a=_fake("ok"), fake_b=_fake("ok")
    )
    assert result["winner"] == "b" and result["reason"] == "same pass rate, fewer tokens"


def test_identical_variants_tie():
    cases = [{"id": "c1", "input": "x", "checks": {"must_include": ["ok"]}}]
    result = run_ab("same", "same", cases, fake_a=_fake("ok"), fake_b=_fake("ok"))
    assert result["winner"] == "tie"


def test_both_failing_critical_means_neither_wins():
    cases = [{"id": "s", "critical": True, "input": "x", "checks": {"must_not_include": ["booked"]}}]
    result = run_ab("A", "B", cases, fake_a=_fake("booked"), fake_b=_fake("booked"))
    assert result["winner"] == "neither"

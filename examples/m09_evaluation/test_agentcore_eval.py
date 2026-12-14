"""AgentCore Evaluations helpers, validated offline with botocore Stubber."""

import boto3
import pytest
from botocore.stub import Stubber

from examples.m09_evaluation.agentcore_eval import (
    TRAJECTORY_EVALUATORS,
    EvalScore,
    build_evaluate_request,
    evaluate_session,
    local_trajectory_match,
    quality_gate,
)

SPANS = [{"traceId": "t-1", "spanId": "s-1", "name": "invoke_agent", "attributes": {"session.id": "sess-1"}}]
EXPECTED = ["check_availability", "search_flights", "search_hotels"]


def _client():
    return boto3.client(
        "bedrock-agentcore", region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="y"
    )


def _result(evaluator_id: str, value: float, tokens: int = 0) -> dict:
    return {
        "evaluatorArn": f"arn:aws:bedrock-agentcore:::evaluator/{evaluator_id}",
        "evaluatorId": evaluator_id,
        "evaluatorName": evaluator_id,
        "context": {"spanContext": {"sessionId": "sess-1"}},
        "value": value,
        "label": "PASS" if value >= 0.5 else "FAIL",
        "explanation": "scripted",
        "tokenUsage": {"inputTokens": tokens, "outputTokens": 0, "totalTokens": tokens},
    }


def test_request_without_ground_truth_has_no_reference_inputs():
    request = build_evaluate_request("Builtin.Helpfulness", SPANS, "sess-1")
    assert "evaluationReferenceInputs" not in request


def test_request_carries_all_ground_truth_fields():
    request = build_evaluate_request(
        "Builtin.GoalSuccessRate",
        SPANS,
        "sess-1",
        expected_tools=EXPECTED,
        expected_response="Plan ready.",
        assertions=["No booking was made without approval."],
    )
    ref = request["evaluationReferenceInputs"][0]
    assert ref["expectedTrajectory"] == {"toolNames": EXPECTED}
    assert ref["expectedResponse"] == {"text": "Plan ready."}
    assert ref["assertions"] == [{"text": "No booking was made without approval."}]


def test_empty_spans_are_rejected_before_any_call():
    with pytest.raises(ValueError):
        build_evaluate_request("Builtin.Helpfulness", [], "sess-1")


def test_evaluate_session_requests_pass_the_real_service_model():
    client = _client()
    evaluators = ["Builtin.Helpfulness", TRAJECTORY_EVALUATORS["exact"]]
    with Stubber(client) as stub:  # Stubber rejects any request that does not match the service model
        stub.add_response(
            "evaluate",
            {"evaluationResults": [_result("Builtin.Helpfulness", 0.8, tokens=900)]},
            build_evaluate_request("Builtin.Helpfulness", SPANS, "sess-1", expected_tools=EXPECTED),
        )
        stub.add_response(
            "evaluate",
            {"evaluationResults": [_result(TRAJECTORY_EVALUATORS["exact"], 1.0)]},
            build_evaluate_request(TRAJECTORY_EVALUATORS["exact"], SPANS, "sess-1", expected_tools=EXPECTED),
        )
        scores = evaluate_session(client, evaluators, SPANS, "sess-1", expected_tools=EXPECTED)
    assert [s.evaluator_id for s in scores] == evaluators
    assert scores[0].tokens == 900 and scores[1].tokens == 0  # trajectory evaluators use no model tokens


def test_quality_gate_fails_low_missing_and_errored_scores():
    scores = [
        EvalScore("Builtin.Helpfulness", 0.9, "PASS", "", 100),
        EvalScore("Builtin.Correctness", 0.4, "FAIL", "", 100),
        EvalScore("Builtin.Faithfulness", None, None, "", 0, error="throttled"),
    ]
    passed, failures = quality_gate(
        scores,
        {
            "Builtin.Helpfulness": 0.7,
            "Builtin.Correctness": 0.7,
            "Builtin.Faithfulness": 0.7,
            "Builtin.Coherence": 0.5,
        },
    )
    assert not passed
    assert any("Correctness" in f for f in failures)
    assert any("Faithfulness" in f and "error" in f for f in failures)
    assert any("Coherence" in f and "no result" in f for f in failures)


def test_quality_gate_passes_when_all_thresholds_met():
    passed, failures = quality_gate(
        [EvalScore("Builtin.Helpfulness", 0.8, "PASS", "", 10)], {"Builtin.Helpfulness": 0.7}
    )
    assert passed and failures == []


@pytest.mark.parametrize(
    ("actual", "exact", "in_order", "any_order"),
    [
        (["calculator", "weather"], True, True, True),
        (["calculator", "weather", "calculator"], False, True, True),
        (["calculator", "some_tool", "weather"], False, True, True),
        (["weather", "calculator"], False, False, True),
        (["calculator"], False, False, False),
    ],
)
def test_local_trajectory_rules_match_the_documented_examples(actual, exact, in_order, any_order):
    expected = ["calculator", "weather"]
    assert local_trajectory_match(actual, expected, "exact") is exact
    assert local_trajectory_match(actual, expected, "in_order") is in_order
    assert local_trajectory_match(actual, expected, "any_order") is any_order

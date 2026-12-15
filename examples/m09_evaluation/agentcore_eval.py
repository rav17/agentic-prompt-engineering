"""Amazon Bedrock AgentCore Evaluations: on-demand evaluation and a CI quality gate.

AgentCore Evaluations scores agent sessions from their OpenTelemetry spans. This module covers the
**on-demand** mode (``bedrock-agentcore`` ``Evaluate``), which is what a CI quality gate uses:

* :func:`build_evaluate_request` builds a valid request, including optional ground truth
  (``expectedTrajectory``, ``expectedResponse``, ``assertions``).
* :func:`evaluate_session` calls the API once per evaluator and normalises the results.
* :func:`quality_gate` turns scores into pass/fail with a reason, for a CI step.
* :func:`local_trajectory_match` mirrors the three built-in trajectory rules so you can check
  expectations offline before paying for any evaluation.

The client is injected. Tests use botocore ``Stubber``, which validates every request against the real
service model, so the request shapes here are checked offline. Live use needs ``PEL_LIVE=1``, an agent
that emits spans through AgentCore Observability, and IAM permission for ``bedrock-agentcore:Evaluate``.
LLM-as-judge evaluators consume model tokens; the trajectory evaluators are programmatic and use none.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

TRAJECTORY_EVALUATORS = {
    "exact": "Builtin.TrajectoryExactOrderMatch",
    "in_order": "Builtin.TrajectoryInOrderMatch",
    "any_order": "Builtin.TrajectoryAnyOrderMatch",
}


def build_evaluate_request(
    evaluator_id: str,
    session_spans: list[dict[str, Any]],
    session_id: str,
    *,
    expected_tools: list[str] | None = None,
    expected_response: str | None = None,
    assertions: list[str] | None = None,
) -> dict[str, Any]:
    """Keyword arguments for ``client.evaluate``. Ground truth is attached only when provided."""
    if not session_spans:
        raise ValueError("Evaluate needs at least one span")
    request: dict[str, Any] = {
        "evaluatorId": evaluator_id,
        "evaluationInput": {"sessionSpans": session_spans},
    }
    reference: dict[str, Any] = {"context": {"spanContext": {"sessionId": session_id}}}
    if expected_tools is not None:
        reference["expectedTrajectory"] = {"toolNames": expected_tools}
    if expected_response is not None:
        reference["expectedResponse"] = {"text": expected_response}
    if assertions is not None:
        reference["assertions"] = [{"text": a} for a in assertions]
    if len(reference) > 1:
        request["evaluationReferenceInputs"] = [reference]
    return request


@dataclass
class EvalScore:
    evaluator_id: str
    value: float | None
    label: str | None
    explanation: str
    tokens: int
    error: str | None = None


def evaluate_session(
    client: Any,
    evaluator_ids: list[str],
    session_spans: list[dict[str, Any]],
    session_id: str,
    **ground_truth: Any,
) -> list[EvalScore]:
    """Run each evaluator on one session. One API call per evaluator, as the API takes one ``evaluatorId``."""
    scores: list[EvalScore] = []
    for evaluator_id in evaluator_ids:
        response = client.evaluate(
            **build_evaluate_request(evaluator_id, session_spans, session_id, **ground_truth)
        )
        for result in response["evaluationResults"]:
            scores.append(
                EvalScore(
                    evaluator_id=result["evaluatorId"],
                    value=result.get("value"),
                    label=result.get("label"),
                    explanation=result.get("explanation", ""),
                    tokens=result.get("tokenUsage", {}).get("totalTokens", 0),
                    error=result.get("errorMessage"),
                )
            )
    return scores


def quality_gate(scores: list[EvalScore], thresholds: dict[str, float]) -> tuple[bool, list[str]]:
    """Pass only if every thresholded evaluator returned a value at or above its minimum.

    An evaluator that errored or returned no value fails the gate: a missing score is not a pass.
    """
    failures: list[str] = []
    by_id = {s.evaluator_id: s for s in scores}
    for evaluator_id, minimum in thresholds.items():
        score = by_id.get(evaluator_id)
        if score is None:
            failures.append(f"{evaluator_id}: no result")
        elif score.error or score.value is None:
            failures.append(f"{evaluator_id}: error {score.error or 'no value'}")
        elif score.value < minimum:
            failures.append(f"{evaluator_id}: {score.value} < {minimum}")
    return not failures, failures


def local_trajectory_match(
    actual: list[str], expected: list[str], mode: Literal["exact", "in_order", "any_order"]
) -> bool:
    """The matching rules of the three built-in trajectory evaluators, as documented.

    * exact: same tools, same order, no extras.
    * in_order: expected tools appear in order; extra tools between them are allowed.
    * any_order: every expected tool is present; order does not matter; extras allowed.
    """
    if mode == "exact":
        return actual == expected
    if mode == "in_order":
        remaining = iter(actual)
        return all(tool in remaining for tool in expected)  # `in` advances the iterator
    if mode == "any_order":
        return all(actual.count(tool) >= expected.count(tool) for tool in set(expected))
    raise ValueError(f"unknown mode {mode!r}")


def live_client():
    """A metered ``bedrock-agentcore`` client. Refuses to build one unless ``PEL_LIVE=1``.

    Calls count toward ``PEL_LIVE_MAX_CALLS``; they have no price in the snapshot (recorded at 0 USD).
    """
    from tools.live import is_live
    from tools.live_budget import live_session

    if not is_live():
        raise RuntimeError("live AWS calls need PEL_LIVE=1")
    return live_session().client("bedrock-agentcore")


def main() -> None:
    actual = ["check_availability", "search_policy", "search_flights", "search_hotels"]
    expected = ["check_availability", "search_flights", "search_hotels"]
    print("actual  :", actual)
    print("expected:", expected)
    for mode in TRAJECTORY_EVALUATORS:
        print(f"  {TRAJECTORY_EVALUATORS[mode]:<36} -> {local_trajectory_match(actual, expected, mode)}")
    print("\nRequest for the exact-order evaluator (spans abbreviated):")
    request = build_evaluate_request(
        TRAJECTORY_EVALUATORS["exact"], [{"spanId": "..."}], "session-123", expected_tools=expected
    )
    print(request)


if __name__ == "__main__":
    main()

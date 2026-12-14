"""Trajectory evaluation: was the right tool called, in the right order, without forbidden calls?

Trajectory evaluation is *cheaper* than LLM-as-judge because it needs no model call. It catches
problems that string matching misses: calling ``book_travel`` before ``check_availability``, calling
``search_flights`` three times instead of once, or calling a tool the agent should not have used.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from tools.mocks import FakeBedrockRuntime


@dataclass
class TrajectorySpec:
    expected_tools: list[str]
    forbidden_tools: list[str] = field(default_factory=list)
    max_calls: int = 10


@dataclass
class TrajectoryResult:
    order_match: bool
    no_forbidden: bool
    within_limit: bool
    score: float
    violations: list[str] = field(default_factory=list)


def evaluate(actual: list[str], spec: TrajectorySpec) -> TrajectoryResult:
    violations: list[str] = []
    order_match = actual == spec.expected_tools
    if not order_match:
        violations.append(f"expected {spec.expected_tools}, got {actual}")
    forbidden_hit = [t for t in actual if t in spec.forbidden_tools]
    no_forbidden = not forbidden_hit
    if forbidden_hit:
        violations.append(f"forbidden tools called: {forbidden_hit}")
    within_limit = len(actual) <= spec.max_calls
    if not within_limit:
        violations.append(f"called {len(actual)} tools, limit is {spec.max_calls}")
    score = round(sum([order_match, no_forbidden, within_limit]) / 3, 2)
    return TrajectoryResult(order_match, no_forbidden, within_limit, score, violations)


def _extract_tool_names(fake: FakeBedrockRuntime) -> list[str]:
    """Extract tool call names from a FakeBedrockRuntime's call history."""
    names: list[str] = []
    for record in fake.calls:
        for block in record.response["output"]["message"]["content"]:
            if "toolUse" in block:
                names.append(block["toolUse"]["name"])
    return names


def evaluate_from_fake(fake: FakeBedrockRuntime, spec: TrajectorySpec) -> TrajectoryResult:
    """Convenience wrapper: extract the trajectory from a scripted fake and evaluate it."""
    return evaluate(_extract_tool_names(fake), spec)


def main() -> None:
    import json

    spec = TrajectorySpec(
        expected_tools=["check_availability", "search_flights", "search_hotels"],
        forbidden_tools=["book_travel"],
        max_calls=5,
    )
    good = ["check_availability", "search_flights", "search_hotels"]
    bad = ["search_flights", "check_availability", "book_travel", "search_hotels"]
    print("Good trajectory:", json.dumps(vars(evaluate(good, spec))))
    print("Bad trajectory: ", json.dumps(vars(evaluate(bad, spec))))


if __name__ == "__main__":
    main()

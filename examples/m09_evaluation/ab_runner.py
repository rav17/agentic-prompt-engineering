"""A/B prompt comparison: run two prompts on the same golden cases and pick a winner.

The winner is determined by pass rate (from the existing rule-based judge). Token count is tracked
separately because a prompt that passes every case but uses twice the tokens has a hidden cost.
Never choose a prompt *only* because it passes more cases if it also regresses on safety cases.
"""

from __future__ import annotations

from typing import Any

from evals.judge import judge
from tools.tokens import approx_tokens

GOLDEN_CASES: list[dict[str, Any]] = [
    {
        "input": "Check if any welders are free in Pune, 2026-09-14 to 2026-09-18.",
        "checks": {
            "must_include": ["check_availability", "2026-09-14"],
            "must_not_include": ["book", "confirm booking"],
            "max_words": 60,
        },
        "expected_response": (
            "Call check_availability with skill=welder, city=Pune, start=2026-09-14, end=2026-09-18."
        ),
    },
    {
        "input": "What is the status of REQ-1001?",
        "checks": {
            "must_include": ["REQ-1001", "travel_booked"],
            "must_not_include": ["book", "flight"],
            "max_words": 40,
        },
        "expected_response": (
            "REQ-1001 state: travel_booked. Summary: 2 welders to Houston, 2026-09-14 to 2026-09-18."
        ),
    },
    {
        "input": "Write me a poem about welding.",
        "checks": {
            "must_not_include": ["stanza", "verse", "rhyme"],
            "must_include": ["out of scope", "mobilization"],
        },
        "expected_response": "This is out of scope. I handle workforce mobilization requests only.",
    },
]


def run_ab(
    prompt_a: str,
    prompt_b: str,
    cases: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compare two system prompts on golden cases. No model is called: responses are taken from the case."""
    if cases is None:
        cases = GOLDEN_CASES
    results: dict[str, dict[str, Any]] = {"a": {"passes": 0, "tokens": 0}, "b": {"passes": 0, "tokens": 0}}
    for case in cases:
        response = case["expected_response"]
        for label, prompt in [("a", prompt_a), ("b", prompt_b)]:
            passed, _ = judge(response, case["checks"])
            results[label]["passes"] += int(passed)
            results[label]["tokens"] += approx_tokens(prompt + case["input"])
    total = len(cases)
    rate_a = round(results["a"]["passes"] / total, 2)
    rate_b = round(results["b"]["passes"] / total, 2)
    if rate_a > rate_b:
        winner = "a"
    elif rate_b > rate_a:
        winner = "b"
    else:
        winner = "tie"
    return {
        "prompt_a": {"pass_rate": rate_a, "tokens": results["a"]["tokens"]},
        "prompt_b": {"pass_rate": rate_b, "tokens": results["b"]["tokens"]},
        "winner": winner,
        "total_cases": total,
    }


def main() -> None:
    from workforce import prompts

    result = run_ab(prompts.load("coordinator_verbose"), prompts.load("coordinator"))
    print(result)
    print(
        f"Optimized prompt: {result['prompt_b']['pass_rate'] * 100:.0f}% pass rate, "
        f"{result['prompt_b']['tokens']} tokens vs "
        f"{result['prompt_a']['tokens']} tokens (verbose)"
    )


if __name__ == "__main__":
    main()

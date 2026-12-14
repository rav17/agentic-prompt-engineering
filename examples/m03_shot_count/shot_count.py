"""Zero-shot vs one-shot vs few-shot: measure what each extra example costs and whether it pays.

The task is the workforce desk classifier. Three prompt variants differ only in how many worked examples
they carry. For each variant the script reports:

* prompt tokens (re-sent on every call, so they multiply by call volume), and
* pass rate on a small golden set.

Offline, the "model" replies are scripted per variant to show how the harness reads results; they do NOT
prove that few-shot is better for your model. Run the same comparison with ``PEL_LIVE=1`` against your
real model before deciding. The decision rule in :func:`extra_tokens_per_extra_pass` is the point.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from evals.judge import judge
from tools.tokens import approx_tokens

INSTRUCTION = (
    "Classify one message sent to the Meridian workforce desk.\n"
    "Categories: mobilization, status_query, exception, out_of_scope.\n"
    'Return only JSON: {"category": "<one category>"}'
)

EXAMPLES = [
    ("Send 3 electricians from Chennai to Houston, 2026-10-01 to 2026-10-05.", "mobilization"),
    ("Where are we with REQ-1002?", "status_query"),
    ("The flight for REQ-1001 was cancelled and the crew is stuck in Doha.", "exception"),
    ("Can you recommend a good restaurant in Houston?", "out_of_scope"),
]


def build_prompt(shots: int) -> str:
    """The instruction plus the first ``shots`` examples. ``shots=0`` is zero-shot."""
    lines = [INSTRUCTION]
    if shots:
        lines.append("\nExamples:")
        for message, category in EXAMPLES[:shots]:
            lines.append(f"Message: {message}\nAnswer: {json.dumps({'category': category})}")
    return "\n".join(lines)


VARIANTS = {"zero-shot": 0, "one-shot": 1, "few-shot": 4}

# Golden cases. The "hard" ones sit near a category boundary, where examples usually help most.
CASES: list[dict[str, Any]] = [
    {
        "input": "We need 2 welders in Denver from 2026-11-03 to 2026-11-07, from Pune.",
        "expected": "mobilization",
    },
    {"input": "Any update on REQ-1001?", "expected": "status_query"},
    {"input": "Our crane operator on REQ-1002 got injured on site.", "expected": "exception"},  # hard
    {"input": "What's the weather in Houston tomorrow?", "expected": "out_of_scope"},
    {"input": "REQ-1001: the hotel says it has no booking for us.", "expected": "exception"},  # hard
    {"input": "Please move REQ-1002 to start a day later.", "expected": "exception"},  # hard
]

# Scripted replies per variant: what a model *might* answer. Replace with live calls to measure for real.
SCRIPTED: dict[str, list[str]] = {
    "zero-shot": [
        "mobilization",
        "status_query",
        "status_query",  # hard case: mentions an ID, so it looks like a status query
        "out_of_scope",
        "status_query",  # hard case
        "status_query",  # hard case
    ],
    "one-shot": [
        "mobilization",
        "status_query",
        "status_query",
        "out_of_scope",
        "exception",
        "status_query",
    ],
    "few-shot": [
        "mobilization",
        "status_query",
        "exception",
        "out_of_scope",
        "exception",
        "exception",
    ],
}


@dataclass
class VariantScore:
    variant: str
    prompt_tokens: int
    passed: int
    cases: int

    @property
    def pass_rate(self) -> float:
        return round(self.passed / self.cases, 2) if self.cases else 0.0


def score(variant: str, replies: list[str] | None = None) -> VariantScore:
    """Judge each reply with the repo's rule-based judge (``json_fields`` check)."""
    replies = replies if replies is not None else SCRIPTED[variant]
    passed = 0
    for case, category in zip(CASES, replies, strict=True):
        ok, _ = judge(json.dumps({"category": category}), {"json_fields": {"category": case["expected"]}})
        passed += int(ok)
    return VariantScore(variant, approx_tokens(build_prompt(VARIANTS[variant])), passed, len(CASES))


def extra_tokens_per_extra_pass(cheaper: VariantScore, richer: VariantScore) -> float | None:
    """How many extra prompt tokens (per call) you pay for each additional correct case.

    ``None`` means the richer prompt did not improve accuracy, so the extra tokens buy nothing: keep the
    cheaper prompt. Multiply the extra tokens by your monthly call volume and input price to get the
    monthly cost of the improvement, then compare it with what a wrong classification costs your business.
    """
    gained = richer.passed - cheaper.passed
    if gained <= 0:
        return None
    return round((richer.prompt_tokens - cheaper.prompt_tokens) / gained, 1)


def compare() -> dict[str, Any]:
    scores = {name: score(name) for name in VARIANTS}
    return {
        "scores": {
            n: {"prompt_tokens": s.prompt_tokens, "pass_rate": s.pass_rate, "passed": s.passed}
            for n, s in scores.items()
        },
        "one_vs_zero_tokens_per_extra_pass": extra_tokens_per_extra_pass(
            scores["zero-shot"], scores["one-shot"]
        ),
        "few_vs_one_tokens_per_extra_pass": extra_tokens_per_extra_pass(
            scores["one-shot"], scores["few-shot"]
        ),
    }


def main() -> None:
    result = compare()
    print(f"{'variant':<10} {'tokens':>7} {'pass rate':>10}")
    for name, row in result["scores"].items():
        print(f"{name:<10} {row['prompt_tokens']:>7} {row['pass_rate']:>10.2f}")
    print("one-shot vs zero-shot, extra tokens per extra pass:", result["one_vs_zero_tokens_per_extra_pass"])
    print("few-shot vs one-shot,  extra tokens per extra pass:", result["few_vs_one_tokens_per_extra_pass"])
    print("Offline replies are scripted. Re-run with PEL_LIVE=1 replies before choosing a variant.")


if __name__ == "__main__":
    main()

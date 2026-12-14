"""Majority vote over N sampled answers, with a tie rule, running offline.

Each sample is a full model reply that ends in a line "Answer: <value>". The application
extracts and normalizes the answer, counts votes, and decides whether the result is
trustworthy. A tie, too little agreement, or no parseable answer returns no answer so the
caller can escalate instead of guessing.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass

ANSWER_RE = re.compile(r"^Answer:\s*(?P<value>.+?)\s*$", re.MULTILINE)


def extract_answer(sample: str) -> str | None:
    """Return the normalized value on the last 'Answer:' line, or None if there is none."""
    matches = ANSWER_RE.findall(sample)
    if not matches:
        return None
    value = matches[-1].strip().rstrip(".").lower()
    try:  # "42", "42.0" and "$42" count as the same answer
        number = float(value.lstrip("$").replace(",", ""))
    except ValueError:
        return value
    return str(int(number)) if number == int(number) else str(number)


@dataclass(frozen=True)
class VoteResult:
    answer: str | None
    status: str  # "consensus", "tie", "low_agreement" or "no_valid_answer"
    votes: dict[str, int]
    samples: int
    valid: int
    agreement: float  # votes for the top answer divided by all samples (invalid ones count against it)


def majority_vote(samples: Iterable[str], min_agreement: float = 0.5) -> VoteResult:
    """Count normalized answers. Tie rule: if two or more answers share the top count, abstain."""
    replies = list(samples)
    answers = [a for a in (extract_answer(s) for s in replies) if a is not None]
    counts = Counter(answers)
    votes = dict(counts.most_common())
    if not counts:
        return VoteResult(None, "no_valid_answer", votes, len(replies), 0, 0.0)
    ranked = counts.most_common()
    top_answer, top_count = ranked[0]
    agreement = top_count / len(replies)
    if len(ranked) > 1 and ranked[1][1] == top_count:
        return VoteResult(None, "tie", votes, len(replies), len(answers), agreement)
    if agreement < min_agreement:
        return VoteResult(None, "low_agreement", votes, len(replies), len(answers), agreement)
    return VoteResult(top_answer, "consensus", votes, len(replies), len(answers), agreement)


def run_self_consistency(
    prompt: str,
    model: Callable[[str], str],
    n: int = 5,
    min_agreement: float = 0.5,
) -> VoteResult:
    """Call the model n times with the same prompt and vote. Cost is n model calls."""
    if n < 1:
        raise ValueError("n must be at least 1")
    return majority_vote([model(prompt) for _ in range(n)], min_agreement)


class ScriptedModel:
    """Returns canned samples in order. It stands in for N independent samples at temperature > 0."""

    def __init__(self, replies: Iterable[str]):
        self._replies = iter(replies)
        self.calls = 0

    def __call__(self, prompt: str) -> str:
        self.calls += 1
        return next(self._replies)


PROMPT = (
    "A team ships 3 boxes per hour for 6 hours, then 4 boxes per hour for 2 hours. "
    "How many boxes in total? Give a one-line rationale, then 'Answer: <number>'."
)

SAMPLES = [
    "3*6=18, 4*2=8, 18+8=26.\nAnswer: 26",
    "18 boxes, then 8 more.\nAnswer: 26.0",
    "I added the rates: (3+4)*8=56.\nAnswer: 56",
    "6 hours at 3 plus 2 hours at 4 is 26.\nAnswer: 26",
    "18+8 is 26.\nAnswer: 26",
]


def main() -> None:
    model = ScriptedModel(SAMPLES)
    result = run_self_consistency(PROMPT, model, n=5)
    print(f"answer={result.answer} status={result.status} votes={result.votes} calls={model.calls}")


if __name__ == "__main__":
    main()

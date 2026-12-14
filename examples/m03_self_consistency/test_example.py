import pytest

from examples.m03_self_consistency.self_consistency import (
    PROMPT,
    SAMPLES,
    ScriptedModel,
    extract_answer,
    majority_vote,
    run_self_consistency,
)


def test_majority_answer_wins_and_costs_one_call_per_sample():
    model = ScriptedModel(SAMPLES)
    result = run_self_consistency(PROMPT, model, n=5)

    assert result.answer == "26"
    assert result.status == "consensus"
    assert result.votes == {"26": 4, "56": 1}
    assert result.agreement == 0.8
    assert model.calls == 5


@pytest.mark.parametrize(
    "raw, expected", [("Answer: 26.0", "26"), ("Answer: $1,200", "1200"), ("Answer: Yes.", "yes")]
)
def test_equivalent_answers_are_normalized_before_counting(raw, expected):
    assert extract_answer(raw) == expected


def test_only_the_last_answer_line_counts():
    assert extract_answer("Answer: 5\nWait, recheck.\nAnswer: 6") == "6"


def test_a_tie_abstains_instead_of_picking_one():
    result = majority_vote(["Answer: 10", "Answer: 12", "Answer: 10", "Answer: 12"])

    assert result.answer is None
    assert result.status == "tie"


def test_low_agreement_abstains():
    result = majority_vote(
        ["Answer: a", "Answer: b", "Answer: c", "Answer: a", "Answer: d"], min_agreement=0.5
    )

    assert result.answer is None
    assert result.status == "low_agreement"
    assert result.agreement == 0.4


def test_unparseable_samples_count_against_agreement():
    result = majority_vote(["Answer: 7", "Answer: 7", "no final line", "also none", "none again"])

    assert result.valid == 2
    assert result.agreement == 0.4
    assert result.status == "low_agreement"


def test_no_valid_answer():
    result = majority_vote(["I am not sure.", "Maybe."])

    assert result.answer is None
    assert result.status == "no_valid_answer"


def test_n_must_be_positive():
    with pytest.raises(ValueError):
        run_self_consistency(PROMPT, ScriptedModel([]), n=0)

import itertools

import pytest

from examples.m01_output_validation.output_validation import (
    DEMO_REPLIES,
    TASK,
    InvalidOutput,
    ScriptedModel,
    Ticket,
    classify,
    parse_ticket,
)

GOOD = '{"category": "returns", "urgent": false, "summary": "Wants to return boots"}'


def test_valid_reply_passes_on_the_first_attempt():
    model = ScriptedModel([GOOD])
    outcome = classify(TASK, model)

    assert outcome.ticket == Ticket("returns", False, "Wants to return boots")
    assert outcome.attempts == 1
    assert outcome.errors == []
    assert len(model.prompts) == 1


def test_json_inside_a_code_fence_is_accepted():
    assert parse_ticket(f"```json\n{GOOD}\n```").category == "returns"


def test_prose_around_the_json_is_rejected_with_a_fixable_message():
    model = ScriptedModel(["Sure! Here it is: " + GOOD, GOOD])
    outcome = classify(TASK, model)

    assert outcome.attempts == 2
    assert "not valid JSON" in outcome.errors[0]
    # The retry prompt carries the specific error, so the model can correct it.
    assert "not valid JSON" in model.prompts[1]
    assert model.prompts[1].startswith(TASK)


@pytest.mark.parametrize(
    ("reply", "fragment"),
    [
        ('{"category": "refunds", "urgent": false, "summary": "x"}', "category must be one of"),
        ('{"category": "other", "urgent": "yes", "summary": "x"}', "urgent must be true or false"),
        ('{"category": "other", "urgent": false}', "missing keys: summary"),
        ('{"category": "other", "urgent": false, "summary": "x", "note": "y"}', "unexpected keys: note"),
        ('{"category": "other", "urgent": false, "summary": "' + "x" * 121 + '"}', "at most 120"),
        ("[1, 2]", "JSON object"),
    ],
)
def test_each_schema_violation_has_its_own_message(reply, fragment):
    with pytest.raises(InvalidOutput, match=fragment):
        parse_ticket(reply)


def test_gives_up_after_max_attempts_and_returns_no_ticket():
    model = ScriptedModel(itertools.cycle(["not json"]))
    outcome = classify(TASK, model, max_attempts=3)

    assert outcome.ticket is None
    assert outcome.attempts == 3
    assert len(outcome.errors) == 3
    assert len(model.prompts) == 3


def test_demo_script_recovers_on_the_second_attempt():
    outcome = classify(TASK, ScriptedModel(DEMO_REPLIES))
    assert outcome.attempts == 2
    assert outcome.ticket is not None and outcome.ticket.urgent is True

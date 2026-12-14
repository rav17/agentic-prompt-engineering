from examples.m02_template_check.template_check import (
    BAD_THEN_GOOD,
    INCIDENT_TEMPLATE,
    NOTES,
    ScriptedModel,
    check_reply,
    fill_template,
)

GOOD = BAD_THEN_GOOD[1]


def test_valid_reply_fits_on_first_attempt():
    model = ScriptedModel([GOOD])
    result = fill_template(NOTES, model)
    assert result.attempts == 1
    assert result.values is not None
    assert result.values["SEVERITY"] == "sev2"


def test_chatter_around_the_template_is_rejected():
    outcome = check_reply("Sure! Here you go.\n" + GOOD, INCIDENT_TEMPLATE)
    assert not outcome.ok
    assert "expected 3 lines, got 4" in outcome.problems[0]


def test_value_outside_the_allowed_set_is_reported_by_field():
    outcome = check_reply(GOOD.replace("sev2", "high"), INCIDENT_TEMPLATE)
    assert outcome.problems == ["SEVERITY must be one of sev1, sev2, sev3, got 'high'"]


def test_word_limit_is_enforced():
    long_impact = "IMPACT: " + " ".join(["word"] * 25)
    reply = GOOD.replace(GOOD.splitlines()[1], long_impact)
    outcome = check_reply(reply, INCIDENT_TEMPLATE)
    assert outcome.problems == ["IMPACT must be at most 20 words, got 25"]


def test_labels_must_stay_in_order():
    lines = GOOD.splitlines()
    swapped = "\n".join([lines[1], lines[0], lines[2]])
    assert not check_reply(swapped, INCIDENT_TEMPLATE).ok


def test_retry_prompt_carries_the_exact_problems():
    model = ScriptedModel(BAD_THEN_GOOD)
    result = fill_template(NOTES, model)
    assert result.attempts == 2
    assert "did not fit the template" not in model.prompts[0]
    assert "SEVERITY must be one of sev1, sev2, sev3, got 'high'" in model.prompts[1]


def test_gives_up_after_max_attempts_instead_of_looping():
    model = ScriptedModel(["nope", "still nope", "never reached"])
    result = fill_template(NOTES, model, max_attempts=2)
    assert result.values is None
    assert len(model.prompts) == 2

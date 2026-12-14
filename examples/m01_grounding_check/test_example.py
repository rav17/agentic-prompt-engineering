import json

import pytest

from examples.m01_grounding_check.grounding_check import (
    DONT_KNOW,
    SOURCE,
    ScriptedModel,
    answer_from_source,
    check_reply,
)

GOOD_QUOTE = "Unworn items can be returned within 30 days of delivery for a full refund."


def reply(status="answered", answer="30 days.", quotes=(GOOD_QUOTE,)):
    return json.dumps({"status": status, "answer": answer, "quotes": list(quotes)})


def test_supported_answer_passes_with_its_quote():
    result = check_reply(reply(), SOURCE)
    assert result.status == "answered"
    assert result.answer == "30 days."
    assert result.quotes == [GOOD_QUOTE]


def test_quote_spanning_a_line_break_in_the_source_still_matches():
    quote = "usually take 5 business days after the parcel is received."
    assert check_reply(reply(quotes=[quote]), SOURCE).status == "answered"


def test_invented_quote_is_rejected_and_becomes_dont_know():
    fake = "Gift cards can be returned within 14 days of purchase."
    result = check_reply(reply(answer="14 days.", quotes=[fake]), SOURCE)
    assert result.status == "rejected"
    assert result.answer == DONT_KNOW
    assert "not found in source" in result.reason


def test_one_bad_quote_among_good_ones_rejects_the_answer():
    result = check_reply(reply(quotes=[GOOD_QUOTE, "Shipping to Norway takes 3 days."]), SOURCE)
    assert result.status == "rejected"


def test_answer_without_a_quote_is_rejected():
    assert check_reply(reply(quotes=[]), SOURCE).reason == "answered without a quote"


def test_tiny_quote_is_rejected_even_if_it_appears_in_the_source():
    result = check_reply(reply(quotes=["30 days"]), SOURCE)
    assert result.status == "rejected"
    assert "too short" in result.reason


def test_model_abstention_is_passed_through():
    result = check_reply(reply(status="not_found", answer="", quotes=[]), SOURCE)
    assert result.status == "not_found"
    assert result.answer == DONT_KNOW


@pytest.mark.parametrize("bad", ["not json", "[]", '{"status": "maybe"}', '{"status": "answered"}'])
def test_malformed_replies_become_dont_know(bad):
    result = check_reply(bad, SOURCE)
    assert result.status == "rejected"
    assert result.answer == DONT_KNOW


def test_the_prompt_carries_the_source_the_question_and_the_abstain_rule():
    model = ScriptedModel([reply()])
    answer_from_source("How long do I have to return boots?", SOURCE, model)
    prompt = model.prompts[0]
    assert SOURCE in prompt
    assert "How long do I have to return boots?" in prompt
    assert "not_found" in prompt

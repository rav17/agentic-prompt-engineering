from examples.m00_request_anatomy.request_anatomy import (
    STEPS,
    SYSTEM,
    TOOLS,
    conversation_calls,
    section_ledger,
)
from tools.tokens import approx_tokens, blocks_tokens


def test_one_call_per_step():
    assert len(conversation_calls()) == len(STEPS) == 5


def test_every_call_resends_the_system_prompt_and_tools():
    for record in conversation_calls():
        assert record.request["system"] == [{"text": SYSTEM}]
        assert record.request["toolConfig"]["tools"] == TOOLS


def test_input_never_shrinks_as_the_conversation_grows():
    inputs = [r.input_tokens for r in conversation_calls()]
    assert inputs == sorted(inputs)
    assert len(set(inputs)) == len(inputs)


def test_a_trivial_last_message_still_costs_almost_as_much_as_the_one_before():
    *_, before_last, last = conversation_calls()
    assert last.input_tokens > before_last.input_tokens
    assert last.input_tokens / before_last.input_tokens > 0.9


def test_fixed_part_is_a_large_share_of_the_first_call():
    first = conversation_calls()[0]
    fixed = approx_tokens(SYSTEM) + blocks_tokens(TOOLS)
    assert fixed / first.input_tokens > 0.8


def test_section_ledger_adds_up_to_the_request_size():
    for record in conversation_calls():
        ledger = section_ledger(record)
        assert ledger.input_tokens == record.input_tokens


def test_messages_alternate_between_user_and_assistant():
    last = conversation_calls()[-1].request["messages"]
    roles = [m["role"] for m in last]
    assert roles[0] == "user"
    assert all(a != b for a, b in zip(roles, roles[1:], strict=False))

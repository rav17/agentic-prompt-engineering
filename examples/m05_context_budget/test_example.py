from examples.m05_context_budget.context_budget import (
    CONVERSATION,
    call_ledger,
    format_ledger,
    largest_input_section,
    per_call_inputs,
)


def test_stable_sections_repeat_on_every_call_and_history_grows():
    first, last = call_ledger(1), call_ledger(10)

    assert first.tokens["system"] == last.tokens["system"] > 0
    assert first.tokens["tools"] == last.tokens["tools"] > 0
    assert last.tokens["history"] > first.tokens["history"] == 0


def test_input_never_shrinks_without_a_technique():
    inputs = per_call_inputs()

    assert len(inputs) == 10
    assert inputs == sorted(inputs)


def test_large_tool_result_is_the_biggest_jump_and_the_largest_section():
    inputs = per_call_inputs()
    jumps = [later - earlier for earlier, later in zip(inputs, inputs[1:], strict=False)]

    assert jumps.index(max(jumps)) == 1  # the step into call 3, where the tool result arrives
    assert largest_input_section(call_ledger(3))[0] == "user"  # pending tool result
    assert largest_input_section(call_ledger(4))[0] == "history"  # the same text, now in history


def test_ledger_flags_largest_section_and_reports_headroom():
    text = format_ledger(call_ledger(4), budget=2500)

    assert "| history |" in text and "largest" in text
    assert "OVER BUDGET" in text
    assert "within budget" in format_ledger(call_ledger(1), budget=2500)


def test_ledger_sections_add_up_to_the_input_total():
    ledger = call_ledger(6)

    parts = sum(ledger.tokens[s] for s in ("system", "tools", "memory", "history", "retrieved", "user"))
    assert parts == ledger.input_tokens


def test_conversation_alternates_roles():
    roles = [m["role"] for m in CONVERSATION]

    assert roles == ["user", "assistant"] * 9 + ["user"]

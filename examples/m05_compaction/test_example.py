from examples.m05_compaction.compaction import (
    PINS,
    SESSION_NOTES,
    compact,
    lossy_summarizer,
    notes_summarizer,
    run_session,
    scripted_summarizer,
)
from examples.m05_context_budget.context_budget import CONVERSATION, TOOL_RESULT


def _all_text(history: list[dict[str, str]], pending: str) -> str:
    return "\n".join([m["content"] for m in history] + [pending]).lower()


def test_required_facts_survive_a_good_summary_without_repair():
    result = compact(CONVERSATION[:6], CONVERSATION[6]["content"], scripted_summarizer, PINS)

    assert result.compacted
    assert result.restored == []
    text = _all_text(result.history, result.pending)
    assert all(pin.key.lower() in text for pin in PINS)


def test_required_facts_are_restored_when_the_summarizer_drops_them():
    result = compact(CONVERSATION[:6], CONVERSATION[6]["content"], lossy_summarizer, PINS)

    assert len(result.restored) == len(PINS)
    text = _all_text(result.history, result.pending)
    assert "original payment method only" in text
    assert all(pin.key.lower() in text for pin in PINS)


def test_a_partly_lossy_summary_only_restores_the_missing_pins():
    def partial(_older: list[dict[str, str]]) -> str:
        return "Customer C-2291. Delayed orders: B-7731, B-7742, B-7755."

    result = compact(CONVERSATION[:6], CONVERSATION[6]["content"], partial, PINS)

    assert result.restored == [
        "Customer constraint: refund to the original payment method only. No store credit."
    ]


def test_no_compaction_below_the_trigger():
    history = CONVERSATION[:2]
    result = compact(history, CONVERSATION[2]["content"], scripted_summarizer, PINS)

    assert not result.compacted
    assert result.history == history
    assert result.tokens_before == result.tokens_after


def test_large_tool_result_is_not_kept_verbatim():
    result = compact(CONVERSATION[:6], CONVERSATION[6]["content"], scripted_summarizer, PINS)

    assert TOOL_RESULT not in _all_text(result.history, result.pending)
    assert "b-7710" not in _all_text(result.history, result.pending)  # an unpinned order line is gone
    assert result.tokens_after < result.tokens_before / 3


def test_recent_messages_stay_verbatim_and_roles_still_alternate():
    history = CONVERSATION[:10]
    result = compact(
        history, CONVERSATION[10]["content"], scripted_summarizer, PINS, trigger_tokens=10, keep_last=2
    )

    assert result.compacted
    assert [m["role"] for m in result.history] == ["user", "assistant"]
    assert result.history[0]["content"].endswith(history[8]["content"])
    assert result.history[1] == history[9]
    assert result.pending == CONVERSATION[10]["content"]


def test_summary_goes_into_the_pending_message_when_nothing_is_retained():
    result = compact(CONVERSATION[:6], CONVERSATION[6]["content"], scripted_summarizer, PINS)

    assert result.history == []
    assert result.pending.startswith("<conversation_summary>")
    assert result.pending.endswith(CONVERSATION[6]["content"])


def test_session_replay_compacts_once_and_later_calls_get_smaller():
    baseline = run_session(None)
    compacted = run_session(scripted_summarizer, PINS)

    assert [r.call for r in compacted if r.compacted] == [4]
    assert [r.input_tokens for r in compacted[:3]] == [r.input_tokens for r in baseline[:3]]
    assert all(c.input_tokens < b.input_tokens for c, b in zip(compacted[3:], baseline[3:], strict=True))
    assert sum(r.input_tokens for r in compacted) < sum(r.input_tokens for r in baseline) / 2


def test_the_store_credit_constraint_is_still_in_the_context_when_the_customer_asks_for_it():
    # Call 6 is the turn where the customer asks for store credit. The constraint came from call 1.
    records = run_session(lossy_summarizer, PINS)

    assert records[3].restored == len(PINS)  # compaction at call 4 repaired the lossy summary


def test_notes_can_replace_the_prose_summary_and_still_cover_every_pin():
    assert all(pin.key in SESSION_NOTES for pin in PINS)
    result = compact(CONVERSATION[:6], CONVERSATION[6]["content"], notes_summarizer, PINS)

    assert result.restored == []

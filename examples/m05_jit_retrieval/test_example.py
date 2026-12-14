from examples.m05_context_budget.context_budget import per_call_inputs
from examples.m05_jit_retrieval.jit_retrieval import (
    DOCS,
    HARD_CAP_CHARS,
    fetch,
    jit_conversation,
    per_call_inputs_jit,
    search,
)
from tools.tokens import approx_tokens


def test_search_returns_ids_and_short_previews_not_full_text():
    result = search("delayed", "C-2291")

    assert "B-7731 | Order B-7731 (laptop stand) | delayed, delay_days=21" in result
    assert "TRK-" not in result  # tracking and address are only in the full record
    assert "Lindenstrasse" not in result
    assert approx_tokens(result) < approx_tokens(DOCS["POL-REFUND"].text)


def test_search_with_no_match_says_how_to_recover():
    assert search("zebra", "C-2291").startswith("error: no matches for 'zebra'")


def test_fetch_returns_the_full_record_for_a_small_document():
    result = fetch("B-7731", "C-2291")

    assert "Lindenstrasse 4" in result
    assert "truncated" not in result


def test_fetch_is_capped_and_says_how_to_read_the_next_part():
    first = fetch("POL-REFUND", "C-2291", max_chars=10_000)

    assert f'chars="0-{HARD_CAP_CHARS} of {len(DOCS["POL-REFUND"].text)}"' in first
    assert f"[truncated: {len(DOCS['POL-REFUND'].text) - HARD_CAP_CHARS} more characters." in first
    assert f"offset={HARD_CAP_CHARS}" in first

    second = fetch("POL-REFUND", "C-2291", offset=HARD_CAP_CHARS)
    assert "truncated" not in second
    assert DOCS["POL-REFUND"].text[HARD_CAP_CHARS:] in second


def test_model_can_ask_for_less_than_the_cap():
    assert 'chars="0-50 of' in fetch("POL-REFUND", "C-2291", max_chars=50)


def test_bad_offset_returns_a_steering_error():
    assert fetch("B-7731", "C-2291", offset=5000).startswith("error: offset 5000 is outside")


def test_another_customers_record_looks_the_same_as_a_missing_one():
    other = fetch("B-9001", "C-2291")
    missing = fetch("B-0000", "C-2291").replace("B-0000", "B-9001")

    assert other == missing
    assert "garden hose" not in other
    assert "B-9001" not in search("hose", "C-2291")


def test_public_policy_is_readable_by_any_caller():
    assert "Refund policy" in search("refund", "C-5000")
    assert fetch("POL-REFUND", "C-5000").startswith('<document id="POL-REFUND"')


def test_jit_session_sends_far_fewer_tokens_after_the_lookup():
    full, jit = per_call_inputs(), per_call_inputs_jit()

    assert jit[0] < full[0]  # the search and fetch schemas are a little smaller than lookup_orders
    assert all(j < f for j, f in zip(jit[2:], full[2:], strict=True))
    assert sum(jit) < sum(full) / 2


def test_jit_conversation_still_contains_the_ids_later_turns_need():
    text = "\n".join(m["content"] for m in jit_conversation())

    assert all(order_id in text for order_id in ("B-7731", "B-7742", "B-7755", "C-2291"))

import pytest

from examples.m04_confirmation_gate import confirmation
from examples.m04_confirmation_gate.confirmation import ConfirmationGate


@pytest.fixture(autouse=True)
def fresh_orders():
    saved = {k: dict(v) for k, v in confirmation.ORDERS.items()}
    yield
    confirmation.ORDERS.clear()
    confirmation.ORDERS.update(saved)


def status(order_id: str) -> str:
    return confirmation.ORDERS[order_id]["status"]


def test_read_tool_runs_without_confirmation():
    gate = ConfirmationGate()

    assert gate.dispatch("lookup_order", {"order_id": "A-1042"}) == "A-1042: status=shipped"
    assert gate.pending() == []


def test_consequential_call_is_blocked_and_queued_for_a_person():
    gate = ConfirmationGate()
    result = gate.dispatch("cancel_order", {"order_id": "A-1042"})

    assert result.startswith("error: cancel_order needs the user's confirmation and was not run")
    assert status("A-1042") == "shipped"
    assert [p.name for p in gate.pending()] == ["cancel_order"]
    assert "order_id=A-1042" in gate.pending()[0].summary()


def test_model_cannot_supply_its_own_token():
    gate = ConfirmationGate()
    result = gate.dispatch("cancel_order", {"order_id": "A-1042", "approval_token": "abc123"})

    assert "not a tool argument" in result
    assert status("A-1042") == "shipped"


def test_guessed_token_does_not_unlock_the_call():
    gate = ConfirmationGate()
    result = gate.dispatch("cancel_order", {"order_id": "A-1042"}, approval_token="0000000000000000")

    assert "needs the user's confirmation" in result
    assert status("A-1042") == "shipped"


def test_approval_runs_the_call_once():
    gate = ConfirmationGate()
    gate.dispatch("cancel_order", {"order_id": "A-1042"})
    token = gate.approve(gate.pending()[0].request_id)

    assert gate.dispatch("cancel_order", {"order_id": "A-1042"}, approval_token=token) == "A-1042 cancelled."
    assert status("A-1042") == "cancelled"

    # The same token cannot be replayed.
    confirmation.ORDERS["A-1042"]["status"] = "shipped"
    replay = gate.dispatch("cancel_order", {"order_id": "A-1042"}, approval_token=token)
    assert "needs the user's confirmation" in replay
    assert status("A-1042") == "shipped"


def test_approval_for_one_order_does_not_cover_another():
    gate = ConfirmationGate()
    gate.dispatch("cancel_order", {"order_id": "A-1042"})
    token = gate.approve(gate.pending()[0].request_id)

    result = gate.dispatch("cancel_order", {"order_id": "B-2210"}, approval_token=token)

    assert "needs the user's confirmation" in result
    assert status("B-2210") == "processing"


def test_rejected_request_leaves_no_way_to_run_the_call():
    gate = ConfirmationGate()
    gate.dispatch("cancel_order", {"order_id": "A-1042"})
    gate.reject(gate.pending()[0].request_id)

    assert gate.pending() == []
    assert status("A-1042") == "shipped"


def test_unknown_tool_lists_available_tools():
    result = ConfirmationGate().dispatch("refund_order", {"order_id": "A-1042"})

    assert result == "error: unknown tool 'refund_order'. Available tools: cancel_order, lookup_order."

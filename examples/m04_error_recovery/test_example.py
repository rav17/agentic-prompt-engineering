import pytest

from examples.m04_error_recovery.recovery import (
    Final,
    RepeatedCallDetector,
    RetriesExhausted,
    ScriptedModel,
    ToolCall,
    TransientError,
    call_with_retry,
    get_invoice,
    run_guarded,
)


def flaky(failures: int):
    state = {"calls": 0}

    def fn() -> str:
        state["calls"] += 1
        if state["calls"] <= failures:
            raise TransientError("timeout")
        return "ok"

    return fn, state


def test_retry_backs_off_exponentially_then_succeeds():
    fn, state = flaky(2)
    delays: list[float] = []

    assert call_with_retry(fn, max_attempts=3, base_delay=0.5, sleep=delays.append) == "ok"
    assert delays == [0.5, 1.0]
    assert state["calls"] == 3


def test_retry_budget_is_a_hard_limit():
    fn, state = flaky(10)
    delays: list[float] = []

    with pytest.raises(RetriesExhausted) as info:
        call_with_retry(fn, max_attempts=3, sleep=delays.append)

    assert info.value.attempts == 3
    assert state["calls"] == 3
    assert len(delays) == 2  # no sleep after the last attempt


def test_non_transient_errors_are_not_retried():
    calls = {"n": 0}

    def bad_input() -> str:
        calls["n"] += 1
        raise ValueError("invoice_id must look like 'INV-204'")

    with pytest.raises(ValueError):
        call_with_retry(bad_input)
    assert calls["n"] == 1


def test_detector_allows_one_warns_on_second_and_stops_on_third():
    detector = RepeatedCallDetector()
    args = {"invoice_id": "INV-204"}

    assert [detector.check("get_invoice", args) for _ in range(3)] == ["ok", "warn", "stop"]
    assert detector.check("get_invoice", {"invoice_id": "INV-205"}) == "ok"


def test_model_recovers_from_a_steering_error_and_finishes():
    model = ScriptedModel(
        [
            ToolCall("get_invoice", {"invoice_id": "204"}),
            ToolCall("get_invoice", {"invoice_id": "INV-204"}),
            Final("Invoice INV-204 is paid."),
        ]
    )
    outcome = run_guarded(model, {"get_invoice": get_invoice})

    assert outcome.status == "final"
    assert outcome.tool_calls == 2
    assert "error: invoice_id must look like 'INV-204', got '204'" in outcome.log


def test_repeated_identical_call_gets_a_warning_then_a_stop():
    model = ScriptedModel([ToolCall("get_invoice", {"invoice_id": "INV-204"})])
    outcome = run_guarded(model, {"get_invoice": get_invoice}, max_iterations=10)

    assert outcome.status == "repeated_call"
    assert outcome.tool_calls == 1  # the repeats never reached the tool
    assert any("Change the arguments or give your final answer" in line for line in outcome.log)


def test_iteration_cap_stops_a_loop_that_keeps_changing_arguments():
    replies = [ToolCall("get_invoice", {"invoice_id": f"INV-{n}"}) for n in range(100)]
    outcome = run_guarded(ScriptedModel(replies), {"get_invoice": get_invoice}, max_iterations=4)

    assert outcome.status == "max_iterations"
    assert outcome.answer is None
    assert outcome.tool_calls == 4


def test_unavailable_tool_stops_after_the_retry_budget():
    attempts = {"n": 0}

    def down(**_args: object) -> str:
        attempts["n"] += 1
        raise TransientError("503")

    model = ScriptedModel([ToolCall("get_invoice", {"invoice_id": "INV-204"})])
    outcome = run_guarded(model, {"get_invoice": down}, max_attempts=3)

    assert outcome.status == "tool_unavailable"
    assert attempts["n"] == 3
    assert "gave up after 3 attempts" in outcome.log[-1]


def test_unknown_tool_lists_available_tools():
    model = ScriptedModel([ToolCall("pay_invoice", {}), Final("I cannot pay invoices.")])
    outcome = run_guarded(model, {"get_invoice": get_invoice})

    assert outcome.status == "final"
    assert "unknown tool 'pay_invoice'. Available tools: get_invoice." in outcome.log[0]

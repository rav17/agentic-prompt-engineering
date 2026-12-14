import itertools

from examples.m03_react_loop.react_loop import HAPPY_PATH, TASK, ScriptedModel, run_react


def test_happy_path_uses_real_tool_results_and_finishes():
    model = ScriptedModel(HAPPY_PATH)
    trace = run_react(TASK, model)

    assert trace.stopped == "final"
    assert trace.tool_calls == 2
    assert "Thursday" in (trace.answer or "")
    # The model saw the real tool result before its third reply.
    assert "Result: out for delivery" not in model.prompts[1]
    assert "Result: status=shipped, tracking=TRK-778" in model.prompts[1]
    assert "Result: out for delivery, estimated Thursday" in model.prompts[2]


def test_result_invented_by_the_model_is_discarded():
    replies = [
        "Think: I need the order.\nAction: lookup_order[A-1042]\nResult: delivered yesterday",
        "Final: Order A-1042 has shipped.",
    ]
    trace = run_react(TASK, ScriptedModel(replies))

    assert "delivered yesterday" not in trace.transcript
    assert "Result: status=shipped, tracking=TRK-778" in trace.transcript


def test_malformed_argument_returns_a_steering_error_and_the_model_recovers():
    replies = [
        "Think: Look up the order.\nAction: lookup_order[1042]",
        "Think: The id needs the letter prefix.\nAction: lookup_order[A-1042]",
        "Final: Order A-1042 has shipped.",
    ]
    trace = run_react(TASK, ScriptedModel(replies))

    assert "error: order id must look like 'A-1042', got '1042'" in trace.transcript
    assert trace.stopped == "final"
    assert trace.tool_calls == 2


def test_unknown_tool_lists_available_tools():
    replies = ["Action: delete_order[A-1042]", "Final: I cannot do that."]
    trace = run_react(TASK, ScriptedModel(replies))

    assert "unknown tool 'delete_order'" in trace.transcript
    assert "carrier_status, lookup_order" in trace.transcript


def test_loop_stops_at_max_iterations():
    model = ScriptedModel(itertools.cycle(["Action: lookup_order[A-1042]"]))
    trace = run_react(TASK, model, max_iterations=3)

    assert trace.stopped == "max_iterations"
    assert trace.answer is None
    assert trace.tool_calls == 3
    assert len(model.prompts) == 3


def test_reply_without_action_or_final_stops_cleanly():
    trace = run_react(TASK, ScriptedModel(["I think it will arrive soon."]))

    assert trace.stopped == "no_action_or_final"
    assert trace.answer is None

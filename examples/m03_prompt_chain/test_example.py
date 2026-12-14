from examples.m03_prompt_chain.prompt_chain import HAPPY_PATH, MESSAGE, ScriptedModel, run_chain


def test_happy_path_runs_three_calls_and_returns_a_reply():
    trace = run_chain(MESSAGE, ScriptedModel(HAPPY_PATH))

    assert trace.stopped == "done"
    assert trace.model_calls == 3
    assert trace.outputs["extract"] == {"order_id": "A-1042", "issue": "damaged"}
    assert trace.outputs["decide"] == "ask_for_photo"
    assert "A-1042" in (trace.final or "")


def test_later_steps_do_not_see_the_raw_message():
    model = ScriptedModel(HAPPY_PATH)
    run_chain(MESSAGE, model)

    assert "cracked screen" in model.prompts[0]
    assert "cracked screen" not in model.prompts[1]
    assert "cracked screen" not in model.prompts[2]


def test_invalid_json_is_retried_once_with_the_error_in_the_prompt():
    replies = ["The order is A-1042 and it is damaged.", *HAPPY_PATH]
    model = ScriptedModel(replies)
    trace = run_chain(MESSAGE, model)

    assert trace.stopped == "done"
    assert trace.model_calls == 4
    assert "previous output was rejected: output must be JSON" in model.prompts[1]


def test_chain_stops_when_a_step_keeps_failing():
    replies = ["not json", "still not json"]
    model = ScriptedModel(replies)
    trace = run_chain(MESSAGE, model)

    assert trace.stopped == "failed:extract"
    assert trace.final is None
    assert trace.model_calls == 2
    assert "decide" not in trace.outputs


def test_a_refund_choice_is_rejected_by_the_gate_not_executed():
    replies = [HAPPY_PATH[0], "approve_refund", "approve_refund", *HAPPY_PATH[1:]]
    trace = run_chain(MESSAGE, ScriptedModel(replies), max_retries=1)

    assert trace.stopped == "failed:decide"
    assert trace.final is None


def test_reply_that_promises_a_refund_is_rejected_then_fixed():
    bad = "Order A-1042: your refund has been issued."
    replies = [HAPPY_PATH[0], HAPPY_PATH[1], bad, HAPPY_PATH[2]]
    model = ScriptedModel(replies)
    trace = run_chain(MESSAGE, model)

    assert trace.stopped == "done"
    assert "must not promise a refund" in model.prompts[3]
    assert "refund has been" not in (trace.final or "")

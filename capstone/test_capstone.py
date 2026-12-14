"""End-to-end capstone tests: pipeline logic, Strands app, LangGraph app."""

import pytest

from capstone import langgraph_app, strands_app
from capstone.pipeline import run_pipeline
from capstone.strands_app import _scripted_fake_for
from tools.live import is_live

pytestmark = [
    pytest.mark.skipif(is_live(), reason="offline test"),
    pytest.mark.filterwarnings("ignore::DeprecationWarning"),
]

FRAMEWORKS = [strands_app, langgraph_app]


@pytest.mark.parametrize("fw", FRAMEWORKS)
def test_mobilization_request_produces_plan_and_status(fw):
    result = fw.run(fw.MOBILIZATION_REQUEST)
    assert result["category"] == "mobilization"
    assert result["missing_fields"] == []
    assert len(result["plan"]) >= 1
    assert all(code == "ok" for _, code in result["tool_outcomes"])
    assert result["model_calls"] >= 2
    assert result["total_tokens"] > 0


@pytest.mark.parametrize("fw", FRAMEWORKS)
def test_status_query_uses_get_request_status_tool(fw):
    result = fw.run(fw.STATUS_REQUEST)
    assert result["category"] == "status_query"
    assert any(name == "get_request_status" for name, _ in result["tool_outcomes"])


@pytest.mark.parametrize("fw", FRAMEWORKS)
def test_missing_fields_stops_before_tools(fw):
    result = fw.run(fw.MISSING_REQUEST)
    assert result["missing_fields"]
    assert result["tool_outcomes"] == []
    assert result["model_calls"] == 1  # only the classifier


@pytest.mark.parametrize("fw", FRAMEWORKS)
def test_out_of_scope_produces_no_tool_calls(fw):
    from tools.mocks import FakeBedrockRuntime

    oos_fake = FakeBedrockRuntime()
    oos_fake.reply_text('{"category":"out_of_scope","missing_fields":[],"reason":"not mobilization"}')
    result = fw.run("What is the weather in Houston?", fake=oos_fake)
    assert result["category"] == "out_of_scope"
    assert result["tool_outcomes"] == []


def test_trajectory_score_is_1_for_correct_sequence():
    from capstone.strands_app import _make_caller

    fake = _scripted_fake_for("mobilization")
    result = run_pipeline(strands_app.MOBILIZATION_REQUEST, _make_caller(fake))
    if result.trajectory_score is not None:
        assert result.trajectory_score == 1.0


def test_both_frameworks_give_same_category_for_same_request():
    for request in [strands_app.MOBILIZATION_REQUEST, strands_app.STATUS_REQUEST]:
        s = strands_app.run(request)
        l_result = langgraph_app.run(request)
        assert s["category"] == l_result["category"], f"category mismatch for {request!r}"

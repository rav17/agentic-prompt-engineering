import pytest

from examples.m03_patterns import langgraph_patterns, strands_patterns
from examples.m03_patterns.common import scripted_roles, step_tool_name
from tools.live import is_live

pytestmark = [
    pytest.mark.skipif(is_live(), reason="offline test"),
    pytest.mark.filterwarnings("ignore::DeprecationWarning"),
]

FRAMEWORKS = [strands_patterns, langgraph_patterns]


@pytest.mark.parametrize("fw", FRAMEWORKS)
def test_routing_skips_the_model_when_python_can_decide(fw):
    fake = scripted_roles()
    assert fw.route("Status of REQ-1001?", fake) == {"category": "status_query", "model_calls": 0}
    assert fw.route("Send 2 welders to Houston", fake) == {"category": "mobilization", "model_calls": 1}
    assert fw.route("Write me a poem", fake)["category"] == "out_of_scope"


@pytest.mark.parametrize("fw", FRAMEWORKS)
def test_reflection_revises_once_then_stops_when_approved(fw):
    result = fw.reflect(scripted_roles())
    assert "1810 USD" in result["final"]
    assert result["rounds"] == 2
    assert result["model_calls"] == 4  # write, critic (REVISE), revise, critic (APPROVE)


@pytest.mark.parametrize("fw", FRAMEWORKS)
def test_reflection_is_capped(fw):
    fake = scripted_roles()
    fake.responder_original = fake.responder

    def always_revise(request):
        reply = fake.responder_original(request)
        return {"text": "REVISE: again"} if reply["text"] == "APPROVE" else reply

    fake.responder = always_revise
    result = fw.reflect(fake, max_rounds=2)
    assert result["rounds"] == 2


@pytest.mark.parametrize("fw", FRAMEWORKS)
def test_plan_and_execute_uses_one_model_call_for_three_tool_steps(fw):
    result = fw.plan_and_execute(scripted_roles())
    assert result["plan"] == ["check_availability", "search_flights", "search_hotels"]
    assert [code for _, code in result["outcomes"]] == ["ok", "ok", "ok"]
    assert result["model_calls"] == 1


@pytest.mark.parametrize("fw", FRAMEWORKS)
def test_parallel_workers_return_independent_results(fw):
    result = fw.parallel(scripted_roles())
    assert result["picks"] == {"flight": "FL-PNQ-HOU-1", "hotel": "HT-HOU-1"}
    assert result["model_calls"] == 2


def test_plan_step_parser_rejects_garbage():
    with pytest.raises(ValueError):
        step_tool_name("do something vague")

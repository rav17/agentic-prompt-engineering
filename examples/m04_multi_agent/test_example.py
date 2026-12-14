import pytest

from examples.m04_multi_agent import langgraph_multi, single_vs_multi, strands_multi
from tools.live import is_live

pytestmark = [
    pytest.mark.skipif(is_live(), reason="offline test"),
    pytest.mark.filterwarnings("ignore::DeprecationWarning"),
]

WORKER_TOOLS = ["check_availability", "search_flights", "search_hotels"]


@pytest.mark.parametrize("fn", [strands_multi.agents_as_tools, langgraph_multi.supervisor_with_workers])
def test_supervisor_delegates_and_workers_use_only_their_own_tools(fn):
    result = fn()
    assert result["model_calls"] == 8
    assert result["tools_run_by_application"] == WORKER_TOOLS
    assert "1810 USD" in result["answer"]


def test_worker_tool_exposure_is_least_privilege():
    from examples.m04_multi_agent.scripts import supervisor_script
    from workforce.scripted import tool_names_offered

    fake = supervisor_script()
    strands_multi.agents_as_tools(fake)
    # call index 1 is the availability worker, index 4 is the travel worker
    assert tool_names_offered(fake, 1) == ["check_availability"]
    assert tool_names_offered(fake, 4) == ["search_flights", "search_hotels"]
    assert "book_travel" not in tool_names_offered(fake, 0)  # supervisor sees only specialist tools


def test_strands_graph_runs_in_the_order_the_code_defines():
    result = strands_multi.graph()
    assert result["order"] == ["availability", "travel"] and result["model_calls"] == 2


def test_strands_swarm_hands_off():
    result = strands_multi.swarm()
    assert result["handoffs"] == ["availability", "travel"]


def test_langgraph_handoff_passes_only_what_the_next_node_needs():
    out = langgraph_multi.handoff_graph().invoke({"request": "x"})
    assert out["people"] == ["E100", "E101"] and "2 people" in out["note"]


def test_langgraph_fan_out_merges_parallel_results():
    out = langgraph_multi.fan_out_graph().invoke({"skills": ["welder", "electrician", "crane-operator"]})
    assert dict(out["counts"]) == {"welder": 2, "electrician": 1, "crane-operator": 1}


def test_calls_and_tokens_move_independently():
    result = single_vs_multi.compare()
    assert result["single_all_tools"]["model_calls"] == 4
    assert result["multi_agent"]["model_calls"] == 8
    assert result["call_ratio_multi_vs_single"] == 2.0
    # Tool schemas dominate input tokens, so trimming tools beats adding agents for token cost.
    assert result["single_needed_tools"]["tokens"] < result["single_all_tools"]["tokens"]
    assert result["single_needed_tools"]["model_calls"] < result["multi_agent"]["model_calls"]

import pytest

from examples.m04_tool_agents import decide_vs_execute, langgraph_agent, strands_agent
from tools.live import is_live

pytestmark = [
    pytest.mark.skipif(is_live(), reason="offline test"),
    pytest.mark.filterwarnings("ignore::DeprecationWarning"),
]

EXPECTED = ["check_availability", "search_flights", "search_hotels"]


@pytest.mark.parametrize("module", [strands_agent, langgraph_agent])
def test_both_frameworks_run_the_same_tools_in_the_same_order(module):
    result = module.run()
    assert result["tools_requested_by_model"] == EXPECTED
    assert result["tools_run_by_application"] == EXPECTED
    assert result["model_calls"] == 4
    assert "1810 USD" in result["answer"]


@pytest.mark.parametrize("module", [strands_agent, langgraph_agent])
def test_viewer_never_sees_write_tools(module):
    from examples.m04_tool_agents.common import scripted_model
    from workforce.scripted import tool_names_offered

    fake = scripted_model()
    module.run(fake=fake, role="viewer")
    assert tool_names_offered(fake) == ["get_request_status", "search_policy"]


def test_model_request_is_not_execution():
    viewer = decide_vs_execute.run("viewer")
    assert ("application", "not_allowed") in viewer.events
    coordinator = decide_vs_execute.run("coordinator")
    assert ("application", "needs_approval") in coordinator.events
    assert coordinator.events[0][0] == "model asked"  # asked, but nothing was booked

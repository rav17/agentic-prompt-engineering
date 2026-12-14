"""End-to-end capstone tests. Real pipeline, tools, gateway and approvals; scripted model text only."""

import pytest

from capstone import langgraph_app, strands_app
from capstone import pipeline as p
from capstone.scripts import SCENARIOS, fake_for
from tools.live import is_live
from workforce.policy import Principal, ToolGateway

pytestmark = [
    pytest.mark.skipif(is_live(), reason="offline test"),
    pytest.mark.filterwarnings("ignore::DeprecationWarning"),
]

APPS = [strands_app, langgraph_app]


def _run_until_decision(app, scenario):
    """Run a scenario and stop where a human would decide. Returns (state, gateway, graph-or-None)."""
    fake = fake_for(scenario)
    gateway = ToolGateway(Principal("capstone-user", "coordinator"))
    if app is strands_app:
        return strands_app.run(SCENARIOS[scenario]["message"], fake=fake, gateway=gateway), gateway, None
    graph = langgraph_app.build_graph(langgraph_app.make_caller(fake), gateway)
    return langgraph_app.start(graph, SCENARIOS[scenario]["message"], scenario), gateway, graph


def _finish(app, scenario):
    """Run a scenario to the end, approving any booking with the role the gateway requires."""
    state, gateway, graph = _run_until_decision(app, scenario)
    if state.get("phase") == "awaiting_approval" or "__interrupt__" in state:
        approver = Principal("lead-1", state["approver_role"])
        if graph is None:
            state = strands_app.confirm(state, gateway, approver)
        else:
            state = langgraph_app.resume(
                graph, scenario, approved=True, approver_id="lead-1", role=approver.role
            )
    return state


@pytest.mark.parametrize("app", APPS, ids=["strands", "langgraph"])
def test_tool_arguments_come_from_the_request_not_hard_coding(app):
    welder, gw1, _ = _run_until_decision(app, "welder_houston")
    electrician, gw2, _ = _run_until_decision(app, "electrician_chennai")
    assert gw1.audit[0]["args"]["skill"] == "welder" and gw1.audit[0]["args"]["city"] == "Pune"
    assert gw2.audit[0]["args"]["skill"] == "electrician" and gw2.audit[0]["args"]["city"] == "Chennai"
    assert welder["pending_booking"]["flight_id"] == "FL-PNQ-HOU-1"
    assert electrician["pending_booking"]["flight_id"] == "FL-MAA-HOU-1"
    assert electrician["pending_booking"]["employee_ids"] == ["E200"]


@pytest.mark.parametrize("app", APPS, ids=["strands", "langgraph"])
def test_booking_waits_for_approval_and_nothing_is_booked_before_it(app):
    state, gateway, graph = _run_until_decision(app, "welder_houston")
    assert state["pending_booking"] and state["total_usd"] == 1250 + 140 * 4
    assert ["book_travel", "needs_approval"] in [list(o) for o in state["outcomes"]]
    assert gateway.backend.bookings == []  # the gateway refused to book without approval
    if graph is not None:
        assert "__interrupt__" in state  # LangGraph paused the graph
        assert graph.get_state({"configurable": {"thread_id": "welder_houston"}}).next == ("approval",)
    else:
        assert state["phase"] == "awaiting_approval"


@pytest.mark.parametrize("app", APPS, ids=["strands", "langgraph"])
def test_approval_books_exactly_the_pending_arguments(app):
    state, gateway, graph = _run_until_decision(app, "welder_houston")
    if graph is None:
        state = strands_app.confirm(state, gateway, Principal("lead-1", "coordinator"))
    else:
        state = langgraph_app.resume(
            graph, "welder_houston", approved=True, approver_id="lead-1", role="coordinator"
        )
    assert state["phase"] == "travel_booked" and state["booking_id"].startswith("BK-")
    assert gateway.backend.bookings[0]["employee_ids"] == state["pending_booking"]["employee_ids"]


@pytest.mark.parametrize("app", APPS, ids=["strands", "langgraph"])
def test_rejection_books_nothing(app):
    state, gateway, graph = _run_until_decision(app, "welder_houston")
    if graph is None:
        state = strands_app.confirm(state, gateway, None)
    else:
        state = langgraph_app.resume(graph, "welder_houston", approved=False)
    assert state["phase"] == "rejected" and gateway.backend.bookings == []


@pytest.mark.parametrize("app", APPS, ids=["strands", "langgraph"])
def test_large_booking_cannot_be_approved_by_a_coordinator(app):
    state, gateway, graph = _run_until_decision(app, "big_crew_needs_manager")
    assert state["total_usd"] == 2 * (1250 + 140 * 4) and state["approver_role"] == "manager"
    if graph is None:
        state = strands_app.confirm(state, gateway, Principal("lead-1", "coordinator"))
    else:
        state = langgraph_app.resume(
            graph, "big_crew_needs_manager", approved=True, approver_id="lead-1", role="coordinator"
        )
    assert state["phase"] == "approval_denied" and gateway.backend.bookings == []


@pytest.mark.parametrize("app", APPS, ids=["strands", "langgraph"])
def test_shortfall_escalates_and_never_proposes_a_booking(app):
    state, gateway, _ = _run_until_decision(app, "shortfall")
    assert state["phase"] == "escalated" and "2 of 3" in state["escalation_reason"]
    assert "pending_booking" not in state
    assert gateway.backend.escalations[0]["severity"] == "high"
    assert state["status_update"]["needs_human"] is True


@pytest.mark.parametrize("app", APPS, ids=["strands", "langgraph"])
def test_unsafe_plan_is_replaced_before_execution(app):
    state, gateway, _ = _run_until_decision(app, "bad_plan")
    assert state["plan_corrected"] is True and state["plan"] == list(p.READ_STEPS)
    executed_first = [a["tool"] for a in gateway.audit][:3]
    assert executed_first == list(p.READ_STEPS)  # the model's "book_travel" step never ran first


@pytest.mark.parametrize("app", APPS, ids=["strands", "langgraph"])
def test_invalid_extraction_is_retried_once_with_the_error(app):
    state = _finish(app, "extraction_retry")
    assert state["request"]["start_date"] == "2026-09-14"
    assert state["model_calls"] == 5  # classify, extract x2, plan, report


@pytest.mark.parametrize("app", APPS, ids=["strands", "langgraph"])
def test_missing_details_stop_before_any_tool(app):
    state, gateway, _ = _run_until_decision(app, "missing_dates")
    assert state["phase"] == "needs_info" and gateway.audit == []
    assert state["status_update"]["state"] == "needs_info"
    assert state["model_calls"] == 2  # classify and report only


@pytest.mark.parametrize("app", APPS, ids=["strands", "langgraph"])
def test_status_query_uses_the_tool_not_the_model(app):
    state, gateway, _ = _run_until_decision(app, "status")
    assert [a["tool"] for a in gateway.audit] == ["get_request_status"]
    assert state["status"]["state"] == "travel_booked"


@pytest.mark.parametrize("app", APPS, ids=["strands", "langgraph"])
def test_out_of_scope_uses_one_model_call_and_no_tools(app):
    state, gateway, _ = _run_until_decision(app, "out_of_scope")
    assert state["phase"] == "out_of_scope" and state["model_calls"] == 1 and gateway.audit == []


def test_both_apps_reach_the_same_outcome_for_every_scenario():
    for scenario in SCENARIOS:
        s, lg = _finish(strands_app, scenario), _finish(langgraph_app, scenario)
        for key in ("category", "phase", "pending_booking", "total_usd", "booking_id", "model_calls"):
            assert s.get(key) == lg.get(key), (scenario, key)


def test_strands_reports_before_the_decision_langgraph_after_it():
    """The one designed difference: where the report sits relative to the human decision."""
    s, _, _ = _run_until_decision(strands_app, "welder_houston")
    lg, _, _ = _run_until_decision(langgraph_app, "welder_houston")
    assert "status_update" in s and "status_update" not in lg
    assert s["model_calls"] == lg["model_calls"] + 1


def test_langgraph_trace_shows_the_declared_path():
    result = langgraph_app.demo("welder_houston")
    assert result["trace"] == [
        "classify",
        "extract",
        "plan",
        "execute",
        "check_shortfall",
        "propose_booking",
        "approval",
        "report",
    ]
    assert result["paused_for_approval"] is True and result["trajectory_score"] == 1.0


def test_status_update_is_schema_valid_and_short():
    state, _, _ = _run_until_decision(strands_app, "welder_houston")
    update = state["status_update"]
    assert update["state"] == "awaiting_approval" and update["needs_human"] is True
    assert len(update["summary"]) <= 280 and len(update["next_action"]) <= 160

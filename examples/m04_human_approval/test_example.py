import pytest

from examples.m04_human_approval import langgraph_hitl, strands_interrupt
from examples.m04_human_approval.common import BOOK, REJECTION, new_gateway, scripted_model
from tools.live import is_live
from workforce.policy import Principal

pytestmark = [
    pytest.mark.skipif(is_live(), reason="offline test"),
    pytest.mark.filterwarnings("ignore::DeprecationWarning"),
]

APPS = [strands_interrupt, langgraph_hitl]
LEAD = Principal("lead-1", "coordinator")


@pytest.mark.parametrize("app", APPS, ids=["strands", "langgraph"])
def test_the_framework_pauses_before_the_tool_runs(app):
    result = app.run(LEAD)
    assert result["paused"]["args"] == BOOK
    assert result["paused"]["bookings_while_paused"] == 0


@pytest.mark.parametrize("app", APPS, ids=["strands", "langgraph"])
def test_approval_resumes_and_books_once(app):
    result = app.run(LEAD)
    assert result["approved"] is True and result["bookings"] == ["BK-0001"]
    assert result["model_calls"] == 2  # one call to request the tool, one to answer after it ran


@pytest.mark.parametrize("app", APPS, ids=["strands", "langgraph"])
def test_rejection_resumes_without_booking(app):
    result = app.run(None)
    assert result["approved"] is False and result["bookings"] == []


@pytest.mark.parametrize("app", APPS, ids=["strands", "langgraph"])
def test_a_viewer_cannot_approve_so_nothing_is_booked(app):
    result = app.run(Principal("someone", "viewer"))
    assert result["approved"] is False and result["bookings"] == []


def test_strands_pause_reports_an_interrupt_stop_reason():
    assert strands_interrupt.run(LEAD)["paused"]["stop_reason"] == "interrupt"


def test_strands_resumes_in_a_new_agent_from_the_saved_session(tmp_path):
    result = strands_interrupt.run(LEAD, session_dir=str(tmp_path))
    assert result["stop_reason"] == "end_turn" and result["bookings"] == ["BK-0001"]


def test_strands_rejection_reaches_the_model_as_a_tool_error():
    fake, gateway = scripted_model(), new_gateway()
    agent = strands_interrupt.make_agent(fake, gateway)
    pending = agent("book").interrupts[0]
    agent(strands_interrupt.resume_block(pending.id, approved=False))
    tool_result = fake.calls[-1].request["messages"][-1]["content"][0]["toolResult"]
    assert tool_result["status"] == "error" and REJECTION in tool_result["content"][0]["text"]


@pytest.mark.parametrize("app", APPS, ids=["strands", "langgraph"])
def test_the_gateway_still_refuses_if_the_pause_says_yes_but_nobody_approved(app):
    """Defense in depth: a framework 'approve' without a recorded gateway approval books nothing."""
    fake, gateway = scripted_model(), new_gateway()
    if app is strands_interrupt:
        agent = strands_interrupt.make_agent(fake, gateway)
        pending = agent("book").interrupts[0]
        agent(strands_interrupt.resume_block(pending.id, approved=True))  # skip record_decision
    else:
        from langgraph.types import Command

        agent = langgraph_hitl.make_agent(fake, gateway)
        config = {"configurable": {"thread_id": "t"}}
        agent.invoke({"messages": [{"role": "user", "content": "book"}]}, config)
        agent.invoke(Command(resume={"decisions": [{"type": "approve"}]}), config)  # skip record_decision
    assert gateway.backend.bookings == []
    assert gateway.audit[-1]["code"] == "needs_approval"

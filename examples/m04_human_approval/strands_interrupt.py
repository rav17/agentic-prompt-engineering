"""Tool-level human approval with Strands interrupts.

A ``BeforeToolCallEvent`` hook calls ``event.interrupt(name, reason=...)`` before ``book_travel`` runs. The
agent stops with ``stop_reason == "interrupt"`` and ``result.interrupts`` holds the request. Your app shows it
to a person, then resumes by calling the agent with an ``interruptResponse`` block. On resume the hook runs
again and ``event.interrupt`` returns the human's response instead of pausing.

With a repository session manager (``FileSessionManager`` here; ``S3SessionManager`` in production) the
paused state is saved, so a *new* agent with the same ``session_id`` can resume it: for example a second
Lambda invocation hours later.
"""

from __future__ import annotations

from typing import Any

from examples.m04_human_approval.common import (
    REJECTION,
    REQUEST,
    new_gateway,
    record_decision,
    scripted_model,
)
from tools.mocks import FakeBedrockRuntime
from workforce.adapters import strands_tools
from workforce.policy import Principal, ToolGateway
from workforce.runtime import strands_model

GATED_TOOLS = {"book_travel"}


def approval_hook():
    from strands.hooks import BeforeToolCallEvent, HookProvider, HookRegistry

    class ApprovalHook(HookProvider):
        def register_hooks(self, registry: HookRegistry, **kwargs: Any) -> None:
            registry.add_callback(BeforeToolCallEvent, self.check)

        @staticmethod
        def check(event: BeforeToolCallEvent) -> None:
            if event.tool_use["name"] not in GATED_TOOLS:
                return
            # Pauses on the first pass; returns the human's response when the agent is resumed.
            answer = event.interrupt("approve_booking", reason={"args": event.tool_use["input"]})
            if not (isinstance(answer, dict) and answer.get("approved")):
                event.cancel_tool = REJECTION

    return ApprovalHook()


def make_agent(fake: FakeBedrockRuntime | None, gateway: ToolGateway, session_dir: str | None = None):
    from strands import Agent

    session_manager = None
    if session_dir is not None:
        from strands.session.file_session_manager import FileSessionManager

        session_manager = FileSessionManager(session_id="req-2001", storage_dir=session_dir)
    return Agent(
        model=strands_model(fake),
        tools=strands_tools(gateway),
        hooks=[approval_hook()],
        session_manager=session_manager,
        callback_handler=None,
    )


def resume_block(interrupt_id: str, approved: bool) -> list[dict[str, Any]]:
    return [{"interruptResponse": {"interruptId": interrupt_id, "response": {"approved": approved}}}]


def run(approver: Principal | None, *, session_dir: str | None = None) -> dict[str, Any]:
    """Pause, record the human decision, resume. With ``session_dir``, resume in a fresh agent instance."""
    fake, gateway = scripted_model(), new_gateway()
    agent = make_agent(fake, gateway, session_dir)
    first = agent(REQUEST)
    pending = first.interrupts[0]
    paused = {
        "stop_reason": first.stop_reason,
        "interrupt": pending.name,
        "args": pending.reason["args"],
        "bookings_while_paused": len(gateway.backend.bookings),
    }
    approved = record_decision(gateway, pending.reason["args"], approver)
    if session_dir is not None:
        agent = make_agent(fake, gateway, session_dir)  # a new process restores the paused session
    final = agent(resume_block(pending.id, approved))
    return {
        "paused": paused,
        "approved": approved,
        "stop_reason": final.stop_reason,
        "bookings": [b["booking_id"] for b in gateway.backend.bookings],
        "model_calls": len(fake.calls),
    }


def main() -> None:
    import json
    import tempfile

    print("approved:", json.dumps(run(Principal("lead-1", "coordinator"))))
    print("rejected:", json.dumps(run(None)))
    with tempfile.TemporaryDirectory() as storage:
        print(
            "resumed in a new agent:",
            json.dumps(run(Principal("lead-1", "coordinator"), session_dir=storage)),
        )


if __name__ == "__main__":
    main()

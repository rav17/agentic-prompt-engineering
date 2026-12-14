"""Tool-level human approval with LangChain ``HumanInTheLoopMiddleware``.

``create_agent(..., middleware=[HumanInTheLoopMiddleware({"book_travel": ...})], checkpointer=...)`` pauses
the graph before ``book_travel`` runs. ``invoke`` returns ``"__interrupt__"`` with the action request. Resume
with ``Command(resume={"decisions": [...]})`` on the same ``thread_id``. A checkpointer is required, because
the paused state is stored there. Use a durable one (``langgraph-checkpoint-aws``) to resume in another
process.

Only ``approve`` and ``reject`` are allowed here. The middleware also supports ``edit``, but an edited call
has different arguments, and the gateway's approval is bound to the exact arguments a person approved.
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
from workforce.adapters import langchain_tools
from workforce.policy import Principal, ToolGateway
from workforce.runtime import langchain_model


def make_agent(fake: FakeBedrockRuntime | None, gateway: ToolGateway):
    from langchain.agents import create_agent
    from langchain.agents.middleware import HumanInTheLoopMiddleware
    from langgraph.checkpoint.memory import InMemorySaver

    return create_agent(
        langchain_model(fake),
        tools=langchain_tools(gateway),
        middleware=[HumanInTheLoopMiddleware({"book_travel": {"allowed_decisions": ["approve", "reject"]}})],
        checkpointer=InMemorySaver(),
    )


def run(approver: Principal | None) -> dict[str, Any]:
    from langgraph.types import Command

    fake, gateway = scripted_model(), new_gateway()
    agent = make_agent(fake, gateway)
    config = {"configurable": {"thread_id": "req-2001"}}
    first = agent.invoke({"messages": [{"role": "user", "content": REQUEST}]}, config)
    request = first["__interrupt__"][0].value["action_requests"][0]
    paused = {
        "interrupted": True,
        "tool": request["name"],
        "args": request["args"],
        "bookings_while_paused": len(gateway.backend.bookings),
    }
    approved = record_decision(gateway, request["args"], approver)
    decision = {"type": "approve"} if approved else {"type": "reject", "message": REJECTION}
    final = agent.invoke(Command(resume={"decisions": [decision]}), config)
    return {
        "paused": paused,
        "approved": approved,
        "answer": str(final["messages"][-1].content),
        "bookings": [b["booking_id"] for b in gateway.backend.bookings],
        "model_calls": len(fake.calls),
    }


def main() -> None:
    import json

    print("approved:", json.dumps(run(Principal("lead-1", "coordinator"))))
    print("rejected:", json.dumps(run(None)))


if __name__ == "__main__":
    main()

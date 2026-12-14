"""Shared scenario for the tool-level approval examples.

The agent decides to call ``book_travel``. Each framework pauses before the tool runs, a human decides,
and the agent resumes. Two controls are layered:

1. **The framework pause** (Strands interrupt, LangChain ``HumanInTheLoopMiddleware``) stops the tool call and
   hands the exact arguments to a person.
2. **The gateway approval** (``ToolGateway.approve``) is what actually permits the booking, bound to those
   exact arguments and to the approver's role.

The pause is a workflow feature. The gateway is the security control: if the pause were misconfigured or
skipped, the gateway would still refuse an unapproved booking. The tests check both.
"""

from __future__ import annotations

from tools.mocks import FakeBedrockRuntime
from workforce.policy import Principal, ToolGateway

BOOK = {"employee_ids": ["E100"], "flight_id": "FL-PNQ-HOU-1", "hotel_id": "HT-HOU-1", "nights": 4}
REQUEST = "Book the planned trip for E100: FL-PNQ-HOU-1, HT-HOU-1, 4 nights."
REJECTION = "Rejected by a human approver. Do not retry this booking."


def scripted_model(final_text: str = "Done.") -> FakeBedrockRuntime:
    """The model asks to book, then answers once it sees the tool result."""
    return FakeBedrockRuntime().reply_tool_use("book_travel", BOOK).reply_text(final_text)


def new_gateway() -> ToolGateway:
    return ToolGateway(Principal("coordinator-1", "coordinator"))


def record_decision(gateway: ToolGateway, args: dict, approver: Principal | None) -> bool:
    """The application's side of the decision. Returns True only if the gateway accepted the approval."""
    if approver is None:
        return False
    try:
        gateway.approve("book_travel", args, approver)
    except PermissionError:
        return False
    return True

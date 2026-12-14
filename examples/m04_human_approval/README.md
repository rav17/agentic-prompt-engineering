# Human approval at the tool call: Strands interrupts and LangChain middleware

The agent decides to call `book_travel`. Both frameworks can stop **before the tool runs**, hand the exact arguments to a person, and resume with the decision.

| | Strands (`strands_interrupt.py`) | LangChain / LangGraph (`langgraph_hitl.py`) |
|---|---|---|
| Where the pause is declared | A `BeforeToolCallEvent` hook calls `event.interrupt(name, reason=...)` | `HumanInTheLoopMiddleware({"book_travel": {"allowed_decisions": [...]}})` |
| What the first call returns | `result.stop_reason == "interrupt"`, request in `result.interrupts` | `"__interrupt__"` with `action_requests` |
| How to resume | Call the agent with `[{"interruptResponse": {"interruptId": ..., "response": ...}}]` | `invoke(Command(resume={"decisions": [...]}), config)` on the same `thread_id` |
| Where the paused state lives | The agent, or a repository session manager (`FileSessionManager`, `S3SessionManager`) so a new agent can resume | The checkpointer (required); use a durable one to resume in another process |
| Rejection | The hook sets `event.cancel_tool`; the model receives a tool error | `{"type": "reject", "message": ...}`; the model receives a tool error |

## Two layers, on purpose

1. **The framework pause** is a workflow feature. It decides *when* to ask a person.
2. **The gateway approval** (`ToolGateway.approve`, called by your application with the approver's identity) is the security control. It is bound to the exact arguments and the approver's role.

`test_the_gateway_still_refuses_if_the_pause_says_yes_but_nobody_approved` proves the second layer works alone. If the pause is misconfigured, or someone resumes with "approve" without recording a real approval, the booking is still refused.

The LangChain middleware can also offer an `edit` decision. It is turned off here because edited arguments are not the arguments the person approved; to support edits, record an approval for the edited arguments.

## Compared with the capstone

The [capstone](../../capstone/README.md) decides to book in *code* (the cheapest compliant option), so it approves a booking proposal at the workflow level. Use the tool-level pause shown here when the *model* chooses whether and what to call.

## Run from the repository root

```bash
python -m examples.m04_human_approval.strands_interrupt
python -m examples.m04_human_approval.langgraph_hitl
python -m pytest examples/m04_human_approval -q
```

## Expected output (abridged)

```text
approved: {"paused": {"stop_reason": "interrupt", ..., "bookings_while_paused": 0}, "approved": true, "bookings": ["BK-0001"], "model_calls": 2}
rejected: {..., "approved": false, "bookings": [], "model_calls": 2}
resumed in a new agent: {..., "approved": true, "bookings": ["BK-0001"], "model_calls": 2}
```

The model replies are scripted, so the final answer text is fixed. The pause, resume, session restore and gateway behaviour are real framework code.

Lesson: [Human in the loop: confirm before destructive actions](../../docs/04-agentic-prompt-design/human-confirmation.md).

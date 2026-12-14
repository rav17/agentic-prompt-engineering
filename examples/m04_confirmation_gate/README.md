# Confirmation gate for consequential tools

A small order agent back end with one read-only tool (`lookup_order`) and one consequential tool (`cancel_order`). No framework, no model, no network.

How the gate works:

1. The model asks for a tool. `ConfirmationGate.dispatch` runs read-only tools at once.
2. For `cancel_order` with no valid approval token, the call is **not run**. The application queues a `PendingRequest` and the model gets a result that says the call is waiting for the user.
3. The application shows the person `PendingRequest.summary()`, which it builds from the real call, not from model text.
4. If the person approves, the application calls `gate.approve(request_id)` and gets a single-use token bound to that exact tool and arguments. It re-dispatches the call with `approval_token=token`.
5. A token the model puts in its own arguments is rejected. A token for one order does not work for another. A used token does not work again.

The orders and tools are original teaching examples. Nothing here calls AWS.

## Run from the repository root

```bash
python -m examples.m04_confirmation_gate.confirmation
python -m pytest examples/m04_confirmation_gate -q
```

This is a teaching sketch of the control, not a complete security design. A real system also needs authentication of the approver, token expiry, audit logging and server-side permission checks inside the tool.

See the lesson at [human-confirmation.md](../../docs/04-agentic-prompt-design/human-confirmation.md).

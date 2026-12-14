# Template: Human confirmation for consequential actions

Source lesson: [04-agentic-prompt-design/human-confirmation.md](../../docs/04-agentic-prompt-design/human-confirmation.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{consequential_tool_names}}`, `{{what_to_say}}`, `{{tool_name}}`, `{{object_id}}`, `{{readable_name}}`, `{{what_changes}}`, `{{reversible_or_not}}`, `{{amount_if_any}}`, `{{agent_name}}`, `{{user}}`, `{{expiry}}`, `{{request_id}}`

## System prompt block (steers the model; the gate enforces)

```text
# Actions that need the user's confirmation
The application asks the user before these actions: {{consequential_tool_names}}.
Request them normally. If a result says the call needs confirmation and was not run:
1. Tell the user in one sentence what is waiting: {{what_to_say}}.
2. Stop. Do not retry the call, and do not use another tool to get the same effect.
3. Do not say an action happened until a tool result says it did.
Never put approval, confirmation or token values in tool arguments.
```

## Confirmation request (built by the application, shown to the person)

```text
Action: {{tool_name}}
Target: {{object_id}} ({{readable_name}})
Effect: {{what_changes}}. {{reversible_or_not}}
Amount: {{amount_if_any}}
Requested by: {{agent_name}} for {{user}}
Expires: {{expiry}}
[Approve] [Reject]
```

## Blocked-call result (returned to the model)

```text
error: {{tool_name}} needs the user's confirmation and was not run. Confirmation request {{request_id}} was sent to the user. Tell the user it is waiting for their approval. Do not retry this call.
```

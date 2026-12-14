# Template: Error recovery and stopping rules

Source lesson: [04-agentic-prompt-design/error-recovery-stopping.md](../../docs/04-agentic-prompt-design/error-recovery-stopping.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{max_same_errors}}`, `{{reason_in_plain_words}}`, `{{what_succeeded}}`, `{{what_did_not_happen}}`, `{{who_should_do_what}}`, `{{max_tool_calls}}`, `{{n}}`, `{{2}}`, `{{3}}`, `{{escalation_target}}`, `{{what_was_wrong, with the value received}}`, `{{what_a_valid_call_looks_like}}`, `{{next_step}}`

## System prompt block

```text
# When something goes wrong
- If a result starts with "error:", read it. If it says how to fix the call, make one corrected call.
- Do not repeat a call with the same arguments. If you did, change them or give your final answer.
- If a tool is unavailable or the same kind of error happens {{max_same_errors}} times, stop calling tools.
- Do not try another tool to get around a block or a missing permission.
- When you stop without finishing, reply in this form:
  Stopped: {{reason_in_plain_words}}
  Done: {{what_succeeded}}
  Not done: {{what_did_not_happen}}
  Suggested next step: {{who_should_do_what}}
- Use at most {{max_tool_calls}} tool calls.
```

## Limits table (decide these before you write the prompt)

```text
max_iterations: {{n}}            # hard stop for the whole loop
max_attempts per tool call: {{n}}  # retries for transient errors only
base_delay_seconds: {{n}}         # doubles each retry: n, 2n, 4n
repeat_warn_at / repeat_stop_at: {{2}} / {{3}}  # identical call counts
on_stop: {{escalation_target}}    # person, queue or fallback agent
```

## Error message (from [tool results and errors](./tool-results-pagination-errors.md))

```text
error: {{what_was_wrong, with the value received}}. {{what_a_valid_call_looks_like}}. {{next_step}}
```

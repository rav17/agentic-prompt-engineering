# Template: ReAct: the tool-calling loop

Source lesson: [03-reasoning-and-acting/react-tool-loop.md](../../docs/03-reasoning-and-acting/react-tool-loop.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{role_and_scope}}`, `{{tool_name}}`, `{{argument}}`, `{{what_it_returns}}`, `{{max_actions}}`, `{{one_complete_example_with_think_action_result_final}}`

## Use this as the system prompt for a text-based loop

```text
You {{role_and_scope}}.

Tools:
{{tool_name}}[{{argument}}]: {{what_it_returns}}
{{tool_name}}[{{argument}}]: {{what_it_returns}}

Work in steps.
1. Write "Think:" and say what you still need to know.
2. Write "Action: tool[argument]" and stop. The application adds the "Result:".
3. Never write a Result yourself.
4. When you can answer, write "Final:" followed by the answer.
Use at most {{max_actions}} actions. If a Result starts with "error:", correct the call
or ask the user. If the tools cannot answer, say so in the Final line.

Example:
{{one_complete_example_with_think_action_result_final}}
```

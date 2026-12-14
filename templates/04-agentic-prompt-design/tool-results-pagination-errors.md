# Template: Tool results, pagination and errors

Source lesson: [04-agentic-prompt-design/tool-results-pagination-errors.md](../../docs/04-agentic-prompt-design/tool-results-pagination-errors.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{row_1: id | the fields the model needs to decide}}`, `{{row_2}}`, `{{first}}`, `{{last}}`, `{{total}}`, `{{things}}`, `{{tool_name}}`, `{{cursor_arg}}`, `{{next_cursor}}`, `{{filter_arg}}`, `{{detail_tool}}`, `{{header: id | status | title}}`, `{{preview_of_first_N_units}}`, `{{remaining}}`, `{{unit}}`, `{{offset_arg}}`, `{{next_offset}}`, `{{what_was_wrong, with the value received}}`, `{{what_a_valid_call_looks_like}}`, `{{next_step}}`

## Page result

```text
{{row_1: id | the fields the model needs to decide}}
{{row_2}}
...
Showing {{first}}-{{last}} of {{total}} {{things}}. More: call {{tool_name}} again with {{cursor_arg}}="{{next_cursor}}". To narrow, add {{filter_arg}}. To read one item, call {{detail_tool}} with its id.
```

## Truncated detail

```text
{{header: id | status | title}}
{{preview_of_first_N_units}}
[truncated: {{remaining}} more {{unit}}. Call {{tool_name}} with {{offset_arg}}={{next_offset}}.]
```

## Error message

```text
error: {{what_was_wrong, with the value received}}. {{what_a_valid_call_looks_like}}. {{next_step}}
```

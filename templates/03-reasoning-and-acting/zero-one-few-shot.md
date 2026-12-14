# Template: Zero-shot, one-shot and few-shot: how many examples to send

Source lesson: [03-reasoning-and-acting/zero-one-few-shot.md](../../docs/03-reasoning-and-acting/zero-one-few-shot.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{task_instruction}}`, `{{allowed_labels}}`, `{{output_field}}`, `{{new_input}}`, `{{boundary_case_example}}`, `{{boundary_case_label}}`, `{{contrasting_example}}`, `{{contrasting_label}}`

## Zero-shot (start here)

```text
{{task_instruction}}
Categories: {{allowed_labels}}.
Return only JSON: {"{{output_field}}": "<one label>"}

Message: {{new_input}}
```

## Targeted few-shot (add only examples that cover a measured failure)

```text
{{task_instruction}}
Categories: {{allowed_labels}}.
Return only JSON: {"{{output_field}}": "<one label>"}

Examples:
Message: {{boundary_case_example}}
Answer: {"{{output_field}}": "{{boundary_case_label}}"}
Message: {{contrasting_example}}
Answer: {"{{output_field}}": "{{contrasting_label}}"}

Message: {{new_input}}
```

# Template: Writing tool descriptions

Source lesson: [04-agentic-prompt-design/tool-descriptions.md](../../docs/04-agentic-prompt-design/tool-descriptions.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{namespace}}`, `{{verb}}`, `{{object}}`, `{{one_sentence_purpose}}`, `{{situation}}`, `{{other_tool}}`, `{{read-only | changes data: what changes | cannot be undone}}`, `{{confirmation_rule}}`, `{{arg_name}}`, `{{type}}`, `{{required|optional}}`, `{{meaning, format, one example}}`, `{{meaning, allowed values, default}}`, `{{fields, maximum size}}`, `{{how_to_get_more_or_narrow}}`, `{{common_error_and_how_to_fix}}`

## Template 1

```text
Name: {{namespace}}_{{verb}}_{{object}}

{{one_sentence_purpose}}.
Use when: {{situation}}. Do not use when: {{situation}}; use {{other_tool}} instead.
Effect: {{read-only | changes data: what changes | cannot be undone}}. {{confirmation_rule}}
Arguments:
- {{arg_name}} ({{type}}, {{required|optional}}): {{meaning, format, one example}}.
- {{arg_name}} ({{type}}, {{required|optional}}): {{meaning, allowed values, default}}.
Returns: {{fields, maximum size}}. {{how_to_get_more_or_narrow}}
Errors: {{common_error_and_how_to_fix}}
```

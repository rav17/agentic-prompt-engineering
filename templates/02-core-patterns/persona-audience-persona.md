# Template: Persona and audience persona -> agent role

Source lesson: [02-core-patterns/persona-audience-persona.md](../../docs/02-core-patterns/persona-audience-persona.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{persona}}`, `{{task_for_the_persona}}`, `{{topic}}`, `{{audience_description}}`, `{{length_limit}}`, `{{audience_short_name}}`, `{{role}}`, `{{organization_or_product}}`, `{{main_job}}`, `{{what_they_know}}`, `{{what_they_need}}`, `{{length_and_style}}`, `{{vocabulary_rule}}`, `{{tools_and_sources}}`, `{{forbidden_actions}}`, `{{how_to_decline_and_who_to_refer_to}}`

## Chat version (adapted from the course patterns; works in any chat tool)

```text
Act as {{persona}}. {{task_for_the_persona}}.
Explain {{topic}} to me. Assume I am {{audience_description}}.
Keep it to {{length_limit}}. Define any term a {{audience_short_name}} would not know.
```

## Agent version (the top of a system prompt)

```text
You are {{role}} for {{organization_or_product}}. Your job is to {{main_job}}.
Your reader is {{audience_description}}. They know {{what_they_know}} and need {{what_they_need}}.
Write {{length_and_style}}. {{vocabulary_rule}}.
You can use: {{tools_and_sources}}. You cannot: {{forbidden_actions}}.
If asked for something you cannot do, {{how_to_decline_and_who_to_refer_to}}.
```

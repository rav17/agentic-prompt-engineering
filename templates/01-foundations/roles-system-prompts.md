# Template: Roles and system prompts: set the job once

Source lesson: [01-foundations/roles-system-prompts.md](../../docs/01-foundations/roles-system-prompts.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{role}}`, `{{audience_or_organization}}`, `{{main_job}}`, `{{allowed_sources_or_tools}}`, `{{allowed_actions}}`, `{{forbidden_actions}}`, `{{how_to_decline_and_who_to_refer_to}}`, `{{first_step_such_as_call_a_tool}}`, `{{second_step_and_answer_limit}}`, `{{stuck_case}}`, `{{stuck_action}}`, `{{reader}}`, `{{tone_and_format_rules}}`

## Template 1

```text
You are {{role}} for {{audience_or_organization}}. You {{main_job}}, using {{allowed_sources_or_tools}}.

You can: {{allowed_actions}}.
You cannot: {{forbidden_actions}}. If asked, {{how_to_decline_and_who_to_refer_to}}.

How to work:
1. {{first_step_such_as_call_a_tool}}
2. {{second_step_and_answer_limit}}
3. When {{stuck_case}}, {{stuck_action}}.

The reader is {{reader}}. {{tone_and_format_rules}}
```

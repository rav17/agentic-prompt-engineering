# Template: Prompt chaining

Source lesson: [03-reasoning-and-acting/prompt-chaining.md](../../docs/03-reasoning-and-acting/prompt-chaining.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{step_name}}`, `{{step_count}}`, `{{one_job_in_one_sentence}}`, `{{rules_for_this_step_only}}`, `{{validated_output_of_previous_step}}`, `{{schema_or_allowed_values}}`, `{{json_schema_or_enum}}`, `{{format_check}}`, `{{value_check}}`, `{{policy_check}}`, `{{max_retries}}`, `{{reason}}`

## Step prompt (one per step; the code fills the placeholders)

```text
STEP {{step_name}} of {{step_count}}.
Job: {{one_job_in_one_sentence}}.
Rules: {{rules_for_this_step_only}}
Input (already validated): {{validated_output_of_previous_step}}
Return {{schema_or_allowed_values}} and nothing else.
```

## Gate specification (this part is code, not a prompt; write it before the prompts)

```text
Step: {{step_name}}
Output type: {{json_schema_or_enum}}
Checks: {{format_check}}; {{value_check}}; {{policy_check}}
On failure: retry up to {{max_retries}} times, adding "Your previous output was rejected: {{reason}}".
After the last retry: stop the chain, record {{step_name}} as the failed step.
```

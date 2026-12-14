# Template: Output control: get replies your code can use

Source lesson: [01-foundations/output-control.md](../../docs/01-foundations/output-control.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{task_in_one_sentence}}`, `{{format_name}}`, `{{schema_with_keys_types_and_allowed_values}}`, `{{rule_for_values_that_do_not_fit}}`, `{{rule_for_how_to_set_each_hard_field}}`, `{{what_to_output_when_unsure}}`, `{{one_complete_example_input}}`, `{{the_exact_valid_reply_for_that_input}}`, `{{the_real_input}}`

## Template 1

```text
{{task_in_one_sentence}}
Reply with {{format_name}} only. No text before or after it.

Schema:
{{schema_with_keys_types_and_allowed_values}}

Rules:
- {{rule_for_values_that_do_not_fit}}
- {{rule_for_how_to_set_each_hard_field}}
- If you cannot tell, {{what_to_output_when_unsure}}. Do not guess.

Example:
{{one_complete_example_input}}
Reply: {{the_exact_valid_reply_for_that_input}}

{{the_real_input}}
Reply:
```

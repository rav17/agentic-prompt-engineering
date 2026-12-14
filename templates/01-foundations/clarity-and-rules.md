# Template: Clarity and rules: say exactly what you want

Source lesson: [01-foundations/clarity-and-rules.md](../../docs/01-foundations/clarity-and-rules.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{role}}`, `{{organization_or_product}}`, `{{who_reads_the_output_and_what_they_do_with_it}}`, `{{one_sentence_goal_and_length_limit}}`, `{{rule_that_names_a_tool_or_source}}`, `{{why_it_matters}}`, `{{rule_with_a_number_or_exact_limit}}`, `{{rule_for_actions_that_need_approval}}`, `{{missing_information_or_failed_tool_case}}`, `{{what_to_do_instead_of_guessing}}`, `{{scope}}`, `{{how_to_hand_it_off}}`, `{{winning_rule_number}}`, `{{format_and_length}}`

## Use this as the instruction block of a system prompt

```text
You are {{role}} for {{organization_or_product}}. {{who_reads_the_output_and_what_they_do_with_it}}

Goal: {{one_sentence_goal_and_length_limit}}

Rules:
1. {{rule_that_names_a_tool_or_source}} Reason: {{why_it_matters}}.
2. {{rule_with_a_number_or_exact_limit}}
3. {{rule_for_actions_that_need_approval}}
4. When {{missing_information_or_failed_tool_case}}, {{what_to_do_instead_of_guessing}}.
5. If the request is outside {{scope}}, {{how_to_hand_it_off}}.
If two rules conflict, rule {{winning_rule_number}} wins.

Output: {{format_and_length}}
```

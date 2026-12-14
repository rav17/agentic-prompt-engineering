# Template: Inference parameters: temperature, top-p, max tokens and stop sequences

Source lesson: [01-foundations/inference-parameters.md](../../docs/01-foundations/inference-parameters.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{task_type}}`, `{{configuration_key}}`, `{{prompt_version}}`, `{{test_set_name}}`, `{{number_of_cases}}`, `{{edge_cases}}`, `{{temperature_or_topP}}`, `{{range_from_the_model_page}}`, `{{value_1}}`, `{{value_2}}`, `{{value_3}}`, `{{longest_valid_reply_in_tokens}}`, `{{headroom_percent}}`, `{{max_tokens_value}}`, `{{list_or_none}}`, `{{why_the_text_cannot_appear_in_valid_output}}`, `{{off | adaptive | budget_value_if_the_model_takes_one}}`, `{{evidence_from_the_test_set}}`, `{{rate}}`, `{{accuracy}}`, `{{count}}`, `{{seconds}}`, `{{chosen_values}}`, `{{date}}`, `{{model_or_prompt_change}}`

## This is a worksheet to fill in once per task type, and to keep with the prompt version

```text
Worksheet: {{task_type}}   (extraction | classification | drafting | tool calling)
Model: read from {{configuration_key}} (see docs/reference/models.md)    Prompt version: {{prompt_version}}
Test set: {{test_set_name}}, {{number_of_cases}} cases, including {{edge_cases}}

1. Sampling. Change {{temperature_or_topP}} only, never both.
   Allowed range for this model: {{range_from_the_model_page}}
   Values to try: {{value_1}}, {{value_2}}, {{value_3}}
2. maxTokens = {{longest_valid_reply_in_tokens}} (measured) + {{headroom_percent}}% headroom = {{max_tokens_value}}
3. stopSequences: {{list_or_none}}
   Safe because a valid reply never contains: {{why_the_text_cannot_appear_in_valid_output}}
4. Thinking: {{off | adaptive | budget_value_if_the_model_takes_one}}
   Needed because: {{evidence_from_the_test_set}}
5. Results per sampling value:
   valid-output rate {{rate}}, accuracy {{accuracy}}, replies stopped at the limit {{count}}, p95 latency {{seconds}}
6. Decision: {{chosen_values}}   Date: {{date}}   Re-test when: {{model_or_prompt_change}}
```

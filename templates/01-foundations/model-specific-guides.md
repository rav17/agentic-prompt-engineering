# Template: Model-specific guides: Claude and Nova differences

Source lesson: [01-foundations/model-specific-guides.md](../../docs/01-foundations/model-specific-guides.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{profile_name}}`, `{{configuration_key}}`, `{{date}}`, `{{official_page_urls}}`, `{{prompt_file_and_version}}`, `{{schema_file_and_version}}`, `{{prompt_instructions | structured_output | forced_tool_use}}`, `{{allowed | not_allowed}}`, `{{temperature_or_topP}}`, `{{value}}`, `{{off | adaptive | model_specific_setting}}`, `{{system | messages | tools}}`, `{{tokens}}`, `{{ttl}}`, `{{tags | examples_count | document_position | emphasis_policy}}`, `{{additionalModelRequestFields_keys}}`, `{{test_set_name}}`, `{{number_of_cases}}`, `{{threshold}}`, `{{tool_failure_case}}`, `{{missing_information_case}}`, `{{injection_case}}`, `{{model_or_version_change | page_older_than_N_days}}`, `{{name_or_team}}`

## A model profile, one per model and step. Keep it next to the prompt in version control

```text
Model profile: {{profile_name}}
Model: read from {{configuration_key}} (candidates and checks: docs/reference/models.md)
Facts checked on {{date}} at: {{official_page_urls}}

Task contract (the same for every model):
  Goal and rules: {{prompt_file_and_version}}
  Output schema: {{schema_file_and_version}}

Adaptations for this model:
  Output mode: {{prompt_instructions | structured_output | forced_tool_use}}
  Assistant prefill: {{allowed | not_allowed}}
  Sampling: {{temperature_or_topP}} = {{value}}   (change one, not both)
  Thinking: {{off | adaptive | model_specific_setting}}
  Caching: checkpoints in {{system | messages | tools}}, minimum {{tokens}} tokens, TTL {{ttl}}
  Prompt style: {{tags | examples_count | document_position | emphasis_policy}}
  Extra request fields: {{additionalModelRequestFields_keys}}

Regression suite: {{test_set_name}} ({{number_of_cases}} cases), pass bar {{threshold}}
  Must include: {{tool_failure_case}}, {{missing_information_case}}, {{injection_case}}
Re-check when: {{model_or_version_change | page_older_than_N_days}}
Owner: {{name_or_team}}
```

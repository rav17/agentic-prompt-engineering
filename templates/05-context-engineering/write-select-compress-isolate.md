# Template: Write, select, compress and isolate

Source lesson: [05-context-engineering/write-select-compress-isolate.md](../../docs/05-context-engineering/write-select-compress-isolate.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{agent_name}}`, `{{input_budget_tokens}}`, `{{source}}`, `{{tokens}}`, `{{problem}}`, `{{write/select/compress/isolate/none}}`, `{{rule}}`, `{{who}}`, `{{golden_case}}`, `{{list}}`, `{{list_with_locations}}`, `{{allowed_actions}}`, `{{confirmation_actions}}`, `{{tool_output_documents_memory}}`

## Fill in a context plan for each agent. One row per source of context

```text
Agent: {{agent_name}}        Input budget per call: {{input_budget_tokens}}

| Context source | Size now (approx.) | Problem | Move | Trigger or rule | Owner | Test that proves nothing needed was lost |
|----------------|-------------------:|---------|------|-----------------|-------|------------------------------------------|
| {{source}}     | {{tokens}}         | {{problem}} | {{write/select/compress/isolate/none}} | {{rule}} | {{who}} | {{golden_case}} |

Facts that must survive any compression (pins): {{list}}
Facts that live outside the window (notes, memory, records): {{list_with_locations}}
What the agent may do without asking: {{allowed_actions}}
What needs human confirmation: {{confirmation_actions}}
Untrusted sources (data, never instructions): {{tool_output_documents_memory}}
```

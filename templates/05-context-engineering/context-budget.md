# Template: Context is a budget: measure it by section

Source lesson: [05-context-engineering/context-budget.md](../../docs/05-context-engineering/context-budget.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{agent_name}}`, `{{model_id}}`, `{{context_limit_tokens}}`, `{{calls_per_task}}`, `{{input_budget_tokens}}`, `{{n}}`, `{{yes/no}}`, `{{lever}}`, `{{sum}}`, `{{max_output_tokens}}`, `{{headroom}}`, `{{section}}`, `{{k}}`, `{{max_tool_result_tokens}}`, `{{golden_set_name}}`

## Copy this worksheet into the design doc of an agent

```text
Agent: {{agent_name}}      Model: {{model_id}}      Context limit: {{context_limit_tokens}}
Planned calls per task: {{calls_per_task}}        Budget for input per call: {{input_budget_tokens}}

| Section   | Tokens (approx.) | Repeats every call? | Can it be cached? | Lever if too large |
|-----------|-----------------:|---------------------|-------------------|--------------------|
| system    | {{n}}            | {{yes/no}}          | {{yes/no}}        | {{lever}}          |
| tools     | {{n}}            | {{yes/no}}          | {{yes/no}}        | {{lever}}          |
| memory    | {{n}}            | {{yes/no}}          | {{yes/no}}        | {{lever}}          |
| history   | {{n}}            | grows               | no                | {{lever}}          |
| retrieved | {{n}}            | {{yes/no}}          | {{yes/no}}        | {{lever}}          |
| user      | {{n}}            | no                  | no                | {{lever}}          |
| input total | {{sum}}        |                     |                   |                    |
| output reserved | {{max_output_tokens}} |             |                   |                    |

Headroom = {{context_limit_tokens}} - input total - output reserved = {{headroom}}
Largest section: {{section}}        Biggest single jump: call {{k}} (+{{n}})
Largest tool result allowed: {{max_tool_result_tokens}}
Quality check that must still pass after any cut: {{golden_set_name}}
```

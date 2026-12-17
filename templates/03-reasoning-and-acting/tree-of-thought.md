# Template: Tree of thoughts: search in code, prompts as generator and evaluator

Source lesson: [03-reasoning-and-acting/tree-of-thought.md](../../docs/03-reasoning-and-acting/tree-of-thought.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{task}}`, `{{partial_state}}`, `{{thought_unit_definition}}`, `{{k}}`, `{{fact_id}}`, `{{scoring_guide}}`

## Thought generator prompt

```text
You propose the next step for one partial solution. You do not finish the task.
Task: {{task}}
Current partial solution: {{partial_state}}
Step unit: {{thought_unit_definition}}

Propose {{k}} different next steps. Each must be valid for the step unit and use only the facts given.
Return JSON: {"candidates": [{"step": "...", "uses": ["{{fact_id}}"]}]}.
If no valid next step exists, return {"candidates": [], "reason": "..."}.
Return the JSON only.
```

## State evaluator prompt

```text
You score partial solutions for the task below. You do not solve the task.
Task: {{task}}
Scoring guide: {{scoring_guide}}

For each candidate partial solution, judge whether it can still reach a valid final answer.
Return JSON: {"scores": [{"step": "...", "keep": true | false, "reason": "one sentence"}]}.
Base keep only on the scoring guide and the facts given. Do not invent facts.
Return the JSON only.
```

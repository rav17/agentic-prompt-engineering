# Template: Chain of thought: brief rationale before the answer

Source lesson: [03-reasoning-and-acting/chain-of-thought.md](../../docs/03-reasoning-and-acting/chain-of-thought.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{question_type_intro}}`, `{{example_question}}`, `{{example_steps_one_per_line}}`, `{{example_answer}}`, `{{new_question}}`, `{{decision_type}}`, `{{max_sentences}}`, `{{decision_values}}`, `{{unknown_value}}`, `{{calculation_rule}}`

## Chat version (adapted from the course pattern)

```text
{{question_type_intro}}

Question: {{example_question}}
Reasoning: {{example_steps_one_per_line}}
Answer: {{example_answer}}

Question: {{new_question}}
Give the reasoning first, then the answer, in the same format.
Reasoning:
```

## Agent version (system-prompt block for a decision step)

```text
For {{decision_type}} decisions:
1. List the facts you were given, and the rule that applies to each.
2. Write a rationale of at most {{max_sentences}} sentences. Cite facts by name. Do not guess missing facts.
3. Then give the decision as {{decision_values}}.
Return JSON: {"rationale": "...", "decision": "..."}. The rationale comes first.
If a needed fact is missing, set decision to "{{unknown_value}}" and say what is missing.
{{calculation_rule}}
```

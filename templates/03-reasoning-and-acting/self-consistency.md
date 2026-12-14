# Template: Self-consistency: vote across several samples

Source lesson: [03-reasoning-and-acting/self-consistency.md](../../docs/03-reasoning-and-acting/self-consistency.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{task_and_facts}}`, `{{max_sentences}}`, `{{answer_format}}`, `{{allowed_answers_or_number_format}}`, `{{n}}`, `{{normalization_rules}}`, `{{min_agreement}}`, `{{escalate_to_person_or_run_tool_check}}`

## Sampling prompt (sent N times; the code fills the placeholders)

```text
{{task_and_facts}}

Work out the answer in at most {{max_sentences}} sentences, citing the facts you used.
Then end with exactly one line in this form:
Answer: {{answer_format}}
Allowed answers: {{allowed_answers_or_number_format}}.
If a needed fact is missing, end with: Answer: unknown
```

## Voting rules (code, not a prompt)

```text
Samples: {{n}} separate calls, same prompt, temperature above 0 (setting name depends on the model and framework).
Extract: the last line starting "Answer:". Normalize: {{normalization_rules}}.
Count only parseable answers, but measure agreement over all {{n}} samples.
Accept if: the top answer has more votes than any other AND agreement >= {{min_agreement}}.
Tie rule: if two answers share the top count, abstain. Do not pick the first.
On abstain: {{escalate_to_person_or_run_tool_check}}.
```

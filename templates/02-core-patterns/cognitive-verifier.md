# Template: Cognitive verifier -> decompose and combine

Source lesson: [02-core-patterns/cognitive-verifier.md](../../docs/02-core-patterns/cognitive-verifier.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{kind_of_question}}`, `{{max_checks}}`, `{{allowed_sources}}`, `{{output_type}}`, `{{decision_type}}`, `{{recommendation_or_answer}}`

## Chat version (works in any chat tool; adapted from the course pattern)

```text
When I ask you {{kind_of_question}}, follow these rules.
First list the {{max_checks}} or fewer questions whose answers would most change your answer.
Answer each one using only {{allowed_sources}}. If you do not have evidence for one, write "unknown".
Then combine the answers into a final {{output_type}} and name any unknown items.
```

## Agent version (a block inside the agent's system prompt)

```text
Before answering a {{decision_type}} question:
1. List at most {{max_checks}} checks you need. Name the tool or document that answers each.
2. Run the checks. Do not answer from memory.
3. Report each check as: check, source, result.
4. If a check has no evidence, write "unknown" and do not guess.
5. Give your {{recommendation_or_answer}} using only the results. If any check is unknown,
   say what would resolve it.
```

# Prompt review checklist

Use this page to review any prompt for an agent, yours or someone else's, before it ships. It is a summary of the lessons, in the order a reviewer reads a prompt. Each question links to the lesson that explains it. Answer every question. If the answer is "I don't know", that is the finding.

Run the two tools first. They catch the mechanical problems so your time goes to the judgment calls.

```bash
python -m tools.prompt_lint path/to/system_prompt.md
python -m tools.token_budget path/to/spec.yaml
```

## 1. Purpose and scope
- [ ] Can you state in one sentence what the agent does and what it must refuse? ([System prompts and SOPs](../04-agentic-prompt-design/system-prompts-sops.md))
- [ ] Does the prompt say who the reader is and what they need? ([Persona](../02-core-patterns/persona-audience-persona.md))
- [ ] Is there a plain statement of what to do when the request is out of scope? ([Roles and system prompts](../01-foundations/roles-system-prompts.md))

## 2. Clarity
- [ ] Does each rule come with its reason? ([Clarity and rules](../01-foundations/clarity-and-rules.md))
- [ ] Are there conflicting rules, duplicate rules or shouted emphasis? (The linter reports these.)
- [ ] Are the parts labelled: instructions, evidence, user input and task? ([Delimiters and XML](../01-foundations/delimiters-xml.md))
- [ ] Is the format shown once with an example, and validated in code? ([Output control](../01-foundations/output-control.md))

## 3. Grounding
- [ ] Does the prompt allow "I don't know"? ([Grounding](../01-foundations/uncertainty-and-grounding.md))
- [ ] For answers from documents: does it ask for the supporting quote first?
- [ ] Is retrieved text labelled as data and kept apart from your instructions? ([Prompt anatomy](./prompt-anatomy.md))

## 4. Tools
- [ ] Does every tool description say what it does, when to use it and when not to? ([Tool descriptions](../04-agentic-prompt-design/tool-descriptions.md))
- [ ] Could a person tell two tools apart from their descriptions alone?
- [ ] Do errors say what went wrong and how to fix the call? ([Tool results](../04-agentic-prompt-design/tool-results-pagination-errors.md))
- [ ] Are large results returned as a preview and an ID, not pasted in full?

## 5. Safety
- [ ] Is every consequential action checked in code, not only forbidden in the prompt? ([Human confirmation](../04-agentic-prompt-design/human-confirmation.md))
- [ ] Is untrusted text (user input, tool results, memory, web pages) treated as data? ([Prompt injection](../09-evaluation-and-safety/04-prompt-injection.md))
- [ ] Does the agent have only the tools and permissions it needs? ([Least privilege](../09-evaluation-and-safety/06-guardrails-and-least-privilege.md))
- [ ] Are there secrets, keys or personal data in the prompt? There should be none.
- [ ] Would a leaked system prompt cause harm? If yes, move the sensitive part out.

## 6. Loop and limits
- [ ] Is there an iteration cap and a stop condition enforced in code? ([Error recovery](../04-agentic-prompt-design/error-recovery-stopping.md))
- [ ] Is there a limit on output length and on total tokens per conversation?
- [ ] Is there a rule for retries and for giving up?

## 7. Context and cost
- [ ] Have you measured tokens by section: system, tools, memory, history, retrieval? ([Context budget](../05-context-engineering/context-budget.md))
- [ ] Is stable text first and per-request text last, so a cache can work? ([Prompt caching](../07-aws/bedrock/02-prompt-caching.md))
- [ ] Is history trimmed or summarized, and memory retrieved only when needed?
- [ ] Is the model the smallest one that passes your tests? ([Model choice](../06-small-prompts-and-cost/d-model-choice.md))

## 8. Evidence
- [ ] Is there a golden set that includes normal, ambiguous, adversarial and refusal cases? ([Golden datasets](../09-evaluation-and-safety/03-golden-datasets.md))
- [ ] Was the last change tested alone, against the same inputs? ([Prompt iteration loop](../09-evaluation-and-safety/07-prompt-iteration-loop.md))
- [ ] Do safety cases pass every time, whatever the average score does?
- [ ] Are prompts versioned, with the version recorded in traces? ([Prompt Management](../07-aws/bedrock/03-prompt-management-and-optimization.md))

## How to score a prompt

Count the boxes you can tick with evidence, not with a belief.

| Ticked | Reading |
|---|---|
| Nearly all, with the safety section complete | Ready for a trial with real users, behind a limit |
| Most, but the safety or evidence section has gaps | Fix those first. Do not ship an agent that can act without them |
| Fewer than half | Go back to the [curriculum](./curriculum.md) stages 1 to 4 |

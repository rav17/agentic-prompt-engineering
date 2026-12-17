# Prompt templates

Copy-paste prompts taken from Section 3 of each lesson in modules 01 to 05. Replace every `{{placeholder}}` before use. Placeholder text is descriptive, so read what each one asks for. `tools/templates.py` can fill them from a dictionary and refuses to leave one empty.

These files are generated. To change a template, edit the lesson and run `python -m tools.templates`. A test fails if the two drift apart.

| Module | Template | Variants | Placeholders |
|---|---|---:|---:|
| 01-foundations | [Clarity and rules: say exactly what you want](./01-foundations/clarity-and-rules.md) | 1 | 14 |
| 01-foundations | [Delimiters and XML tags: keep instructions and data apart](./01-foundations/delimiters-xml.md) | 1 | 8 |
| 01-foundations | [Inference parameters: temperature, top-p, max tokens and stop sequences](./01-foundations/inference-parameters.md) | 1 | 25 |
| 01-foundations | [Model-specific guides: Claude and Nova differences](./01-foundations/model-specific-guides.md) | 1 | 24 |
| 01-foundations | [Output control: get replies your code can use](./01-foundations/output-control.md) | 1 | 9 |
| 01-foundations | [Roles and system prompts: set the job once](./01-foundations/roles-system-prompts.md) | 1 | 13 |
| 01-foundations | [Uncertainty and grounding: let the model say "I don't know"](./01-foundations/uncertainty-and-grounding.md) | 1 | 9 |
| 02-core-patterns | [Cognitive verifier -> decompose and combine](./02-core-patterns/cognitive-verifier.md) | 2 | 6 |
| 02-core-patterns | [Flipped interaction -> slot-filling agents](./02-core-patterns/flipped-interaction.md) | 2 | 7 |
| 02-core-patterns | [Game play -> engagement design (and its limits)](./02-core-patterns/game-play-engagement.md) | 2 | 8 |
| 02-core-patterns | [Introducing new information -> ground in context](./02-core-patterns/introducing-new-information.md) | 2 | 6 |
| 02-core-patterns | [Persona and audience persona -> agent role](./02-core-patterns/persona-audience-persona.md) | 2 | 16 |
| 02-core-patterns | [Question refinement -> clarify before acting](./02-core-patterns/question-refinement.md) | 2 | 5 |
| 02-core-patterns | [Template pattern -> structured output schemas](./02-core-patterns/template-pattern.md) | 2 | 12 |
| 03-reasoning-and-acting | [Chain of thought: brief rationale before the answer](./03-reasoning-and-acting/chain-of-thought.md) | 2 | 10 |
| 03-reasoning-and-acting | [Few-shot examples for tool use](./03-reasoning-and-acting/few-shot-tool-use.md) | 2 | 22 |
| 03-reasoning-and-acting | [Least-to-most prompting: solve the subproblems you generated](./03-reasoning-and-acting/least-to-most.md) | 2 | 8 |
| 03-reasoning-and-acting | [Plan-and-execute](./03-reasoning-and-acting/plan-and-execute.md) | 2 | 10 |
| 03-reasoning-and-acting | [Prompt chaining](./03-reasoning-and-acting/prompt-chaining.md) | 2 | 12 |
| 03-reasoning-and-acting | [ReAct: the tool-calling loop](./03-reasoning-and-acting/react-tool-loop.md) | 1 | 6 |
| 03-reasoning-and-acting | [Reflection and self-critique](./03-reasoning-and-acting/reflection-self-critique.md) | 3 | 7 |
| 03-reasoning-and-acting | [Routing](./03-reasoning-and-acting/routing.md) | 2 | 20 |
| 03-reasoning-and-acting | [Self-consistency: vote across several samples](./03-reasoning-and-acting/self-consistency.md) | 2 | 8 |
| 03-reasoning-and-acting | [Tree of thoughts: search in code, prompts as generator and evaluator](./03-reasoning-and-acting/tree-of-thought.md) | 2 | 6 |
| 03-reasoning-and-acting | [Zero-shot, one-shot and few-shot: how many examples to send](./03-reasoning-and-acting/zero-one-few-shot.md) | 2 | 8 |
| 04-agentic-prompt-design | [Error recovery and stopping rules](./04-agentic-prompt-design/error-recovery-stopping.md) | 3 | 13 |
| 04-agentic-prompt-design | [Human confirmation for consequential actions](./04-agentic-prompt-design/human-confirmation.md) | 3 | 12 |
| 04-agentic-prompt-design | [LLM-as-judge as a gate for agent actions](./04-agentic-prompt-design/llm-as-judge-evaluations.md) | 2 | 9 |
| 04-agentic-prompt-design | [Prompts for multi-agent systems](./04-agentic-prompt-design/multi-agent-prompts.md) | 3 | 14 |
| 04-agentic-prompt-design | [Structured output for agents](./04-agentic-prompt-design/structured-output-agents.md) | 3 | 16 |
| 04-agentic-prompt-design | [System prompts and SOPs for agents](./04-agentic-prompt-design/system-prompts-sops.md) | 1 | 22 |
| 04-agentic-prompt-design | [Writing tool descriptions](./04-agentic-prompt-design/tool-descriptions.md) | 1 | 16 |
| 04-agentic-prompt-design | [Tool results, pagination and errors](./04-agentic-prompt-design/tool-results-pagination-errors.md) | 3 | 20 |
| 05-context-engineering | [Compaction and summarization](./05-context-engineering/compaction-summarization.md) | 2 | 12 |
| 05-context-engineering | [Context is a budget: measure it by section](./05-context-engineering/context-budget.md) | 1 | 15 |
| 05-context-engineering | [Context failure modes: poisoning, distraction, confusion and clash](./05-context-engineering/context-failure-modes.md) | 1 | 9 |
| 05-context-engineering | [Just-in-time retrieval: reference by ID, not by paste](./05-context-engineering/just-in-time-retrieval.md) | 2 | 14 |
| 05-context-engineering | [Structured notes and memory outside the window](./05-context-engineering/structured-notes-memory.md) | 2 | 21 |
| 05-context-engineering | [Write, select, compress and isolate](./05-context-engineering/write-select-compress-isolate.md) | 1 | 14 |

# How to use this library

This library teaches you to write prompts that work, then to build agents that use them, and to keep both small, safe and measurable. You can start with no AWS account. The examples for modules 00 to 05 run on your own machine.

## What you need
- Python 3.11 or newer and `pip`.
- Basic Python: functions, dictionaries, running a script. You do not need to know any AI library.
- A chat tool (any large language model chat) to try the chat templates. The agent examples do not call a model; they use scripted replies.
- An AWS account is **optional** and only needed for the live-mode lessons later.

Set up once, from the repository root:

```bash
pip install -r requirements-dev.txt
python -m pytest examples -q
```

If the tests pass, the examples work on your machine.

## Your first hour
Follow these steps in order. Each one has a small task, so you learn by doing.

| Time | Do this | What you should be able to say afterwards |
|---|---|---|
| 10 min | Read [Tokens 101](./tokens-101.md) and run `python -m examples.m00_request_anatomy.request_anatomy` | "A call costs the whole request, not the new message." |
| 10 min | Read [Anatomy of an agent prompt](./prompt-anatomy.md) | "I can name the seven parts of a request and who wrote each." |
| 15 min | Open [Persona and audience persona](../02-core-patterns/persona-audience-persona.md). Copy the chat template into a chat tool. Run it once with and once without the audience line | "I saw how the audience changes the answer." |
| 15 min | Read [ReAct, the tool-calling loop](../03-reasoning-and-acting/react-tool-loop.md) and run `python -m examples.m03_react_loop.react_loop` | "I can explain Think, Action, Result and why the application, not the model, writes the Result." |
| 10 min | Do that lesson's exercise and quiz without opening the answers. Then check yourself | "I know which parts I still guess at." |

After this hour, continue with the [curriculum](./curriculum.md). Use the [pattern selector](./pattern-selector.md) when you have a real problem and want to know which technique to try.

## How a lesson works
Every lesson has the same ten sections, so you always know where to look. Newer lessons also open with two orientation aids: an **In one sentence** takeaway at the very start of section 1, and an **At a glance** table at the top of section 2 (mechanism, inputs, output, when to use, when to skip, cost shape). Read those two first and you often know whether the lesson is for you.

| Section | How to use it |
|---|---|
| 1. Why it matters for agents | Read the **In one sentence** line first. Decide whether you need it now. |
| 2. The technique | Start with the **At a glance** table, then read the idea, when to use it and when not to. |
| 3. Template | Copy it, then read the **Where this template sits** note to see which part of the full request it fills. The same templates are collected in [`templates/`](../../templates/README.md). |
| 4. Bad -> good | Try the bad prompt, then the good one. Results shown as "illustrative" are hand-written examples, not real model output. |
| 5. Token and cost impact | Numbers come from the tools in this repository and are labeled **approx.** or **real**. |
| 6. Agentic twist | What changes inside a tool loop, with memory, or with several agents. Read this before you build. |
| 7. Framework snippets | Code marked **Runnable** has been run and is tested. Code marked **Illustrative** is not. |
| 8. Pitfalls | Mistakes to avoid. Skim, then come back when something fails. |
| 9. Exercise and quiz | Try before you open the answers. The quiz asks you to reason about a situation. |
| 10. Sources | Official pages with the date they were fetched. Entries marked "carried over" were not re-checked. |

## Using the Coursera course alongside
The `learning materials/` folder (outside this repository) holds a prompt-engineering course by Dr. Jules White and an AWS PartnerCast recording. The library paraphrases the course concepts and uses original examples. It does not copy the transcripts or templates. If you are watching the videos, this map shows where each course module continues in the library:

| Course module | Topics in the videos | Continue in the library |
|---|---|---|
| 1. Course introduction | What large language models are, randomness in output | [Inference parameters](../01-foundations/inference-parameters.md), [Tokens 101](./tokens-101.md) |
| 2. Introduction to prompts | What a prompt is, persona, new information, prompt size limits, root prompts | [Roles and system prompts](../01-foundations/roles-system-prompts.md), [Persona](../02-core-patterns/persona-audience-persona.md), [Introducing new information](../02-core-patterns/introducing-new-information.md), [Context is a budget](../05-context-engineering/context-budget.md) |
| 3. Prompt patterns 1 | Question refinement, cognitive verifier, audience persona, flipped interaction | [Question refinement](../02-core-patterns/question-refinement.md), [Cognitive verifier](../02-core-patterns/cognitive-verifier.md), [Flipped interaction](../02-core-patterns/flipped-interaction.md) |
| 4. Few-shot examples | Few-shot, chain of thought, ReAct, LLMs grading LLMs | [Few-shot](../03-reasoning-and-acting/few-shot-tool-use.md), [Chain of thought](../03-reasoning-and-acting/chain-of-thought.md), [ReAct](../03-reasoning-and-acting/react-tool-loop.md), [LLM-as-judge](../09-evaluation-and-safety/01-llm-as-judge.md) |
| 5. Prompt patterns 2 | Game play, template | [Game play](../02-core-patterns/game-play-engagement.md), [Template pattern](../02-core-patterns/template-pattern.md) |

The videos teach the ideas on a chat window. The library adds what an agent needs: tools, memory, limits, safety and cost.

## How to practice well
1. **Change one thing at a time.** Prompts are easy to tweak and hard to compare. Change one line, rerun the same inputs, and compare.
2. **Measure before you trim.** Run `python -m tools.token_budget examples/m07_bedrock_prompt_caching/spec.yaml` to see where the tokens go. Trim the biggest repeated part first.
3. **Keep a small test set.** Five to ten inputs with the answers you expect, including a few that should be refused. Run them after every change. See [golden datasets](../09-evaluation-and-safety/03-golden-datasets.md).
4. **Do not trust a prompt rule to enforce safety.** If a mistake would be costly, enforce it in code and confirm with a person.
5. **Keep a notebook of your own prompts** next to the [templates](../../templates/README.md), and note what failed.

## Check your progress
The [curriculum](./curriculum.md) lists nine stages with a "you should be able to" statement for each. When you can do the statement for a stage without looking at the lesson, move on.

For a harder check, use the [self-assessment](./self-assessment.md): five skill levels, ten scenarios with answers and a graded capstone. Use the [prompt review checklist](./prompt-review-checklist.md) on any prompt you write. When something fails, start from [troubleshooting by symptom](../reference/troubleshooting.md). Unfamiliar word? See the [glossary](../reference/glossary.md).

## Offline by default
Run an example from the repository root with `python -m examples.<package>.<module>`. The examples use deterministic clients in `tools/mocks/` and scripted replies. They do not need credentials and make no network calls.

Offline evals replay scripted responses and verify the evaluation harness, not model quality. Use a golden dataset and a controlled live A/B test before claiming a shorter prompt preserves quality.

## Live AWS mode
Live mode is intentionally opt-in. Copy `.env.example` to `.env`, choose a model available in your Region, configure an AWS profile or SSO, then set `PEL_LIVE=1`. Read each example's notes first. The Bedrock examples invoke inference and can incur charges. CountTokens does not incur charges but still requires AWS credentials and IAM permission. No resource-creating example should run without separate approval and a cleanup plan.

Every live client in the repository comes from one metered session (`tools/live_budget.py`), so a run stops before the call that would pass `PEL_LIVE_CAP_USD` (default 1.00, estimated from the price snapshot) or `PEL_LIVE_MAX_CALLS` (default 200). This covers the framework examples, the prompt-caching agents, `evals/run_evals.py --live`, `evals/live_validation.py`, the Knowledge Base retriever and the AgentCore clients. Knowledge Base and AgentCore calls count toward the call limit but have no price in the snapshot, so they are recorded at 0 USD. Streaming calls are refused because their usage cannot be metered. The estimate is not your bill: also set an AWS Budgets alert on the account.

Do not commit `.env` or credentials. Prefer least-privilege IAM and a sandbox account with budgets and alerts.

## Measuring prompts
`tools.token_budget` reports per-section **approx.** counts offline and can call CountTokens for a **real** input count only when live mode is enabled. `tools.cost_model` estimates Bedrock token, AgentCore Memory, Runtime and Gateway charges from the snapshot in `tools/pricing.yaml`. Refreshing prices changes the snapshot, so review the resulting diffs and the source publication dates.

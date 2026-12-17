# Chain of thought: brief rationale before the answer

## 1. Why it matters for agents

**In one sentence:** for multi-check decisions, ask for a short, capped rationale tied to named facts before the decision field, and let code verify what code can verify.

Many agent decisions need several small steps: check a date, apply a rule, compare two numbers, then decide. A model that jumps straight to the answer can skip a step, and nobody can see which one. Chain of thought (CoT) makes the steps visible before the decision. For agents, the current practice is narrower than the original idea: ask for a **short, checkable rationale** tied to evidence, put it before the decision field, and let code verify what code can verify.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Visible intermediate steps before the decision, either prompted or model-side thinking |
| Inputs | The facts and rules supplied to the step, plus a closed decision vocabulary |
| Output | A rationale a person or test can read, followed by a closed-set decision |
| Use when | A decision needs several dependent checks and the rationale will be reviewed |
| Skip when | The task is lookup or extraction, a tool can compute it, or thinking mode is already on |
| Cost shape | Rationale is output tokens and rides in history; cap it and use it only on decision steps |

The original technique, from the course and the research literature, shows the model examples in which the reasoning comes before the answer. The model then writes its own steps for a new question. The CoT paper reports that this improved results on arithmetic, commonsense and symbolic reasoning tasks with sufficiently large models ([Wei et al., 2022](https://arxiv.org/abs/2201.11903)). A later paper describes a zero-shot variant that adds "Let's think step by step" to the question instead of examples ([Wang et al., 2023](https://arxiv.org/abs/2305.04091), abstract).

Three forms exist today:

| Form | What you do | Use for |
|---|---|---|
| **Few-shot CoT** | Show 1 to 3 examples with `Question`, `Reasoning`, `Answer`. | A fixed reasoning format you want copied. |
| **Brief rationale** | Ask for 1 to 3 sentences of evidence, then the decision. | Most agent decisions. Reviewable and cheap. |
| **Model-side thinking** | Turn on extended or adaptive thinking in the model settings. | Hard steps where evaluation shows a benefit. |

**What changed with modern models.** Reasoning-capable models can think before they reply, and that is a model setting, not a prompt trick. Do not ask the model to reveal its hidden chain of thought. Ask for a brief rationale, the evidence it used, and the decision. Set thinking only for steps that need it. Thinking tokens are billed as output on supported Claude models on Bedrock, with a documented minimum `budget_tokens` of 1,024 (see [control output and thinking](../06-small-prompts-and-cost/e-output-and-thinking.md) and [model-specific guides](../01-foundations/model-specific-guides.md); exact settings vary by model and version).

**Use it when** a decision needs several dependent checks (eligibility, date math, policy rules, comparing options) and the rationale will be read by a person or checked by code.

**Avoid it when**
- The task is a lookup, an extraction or a simple classification. A rationale adds output tokens and no accuracy.
- Thinking is already on for the step. Asking for step-by-step text on top often duplicates it.
- A tool can do the work. Arithmetic, date math and counting belong in code. Ask the model to call a calculator or a function, not to compute in prose.

A written rationale is an explanation to check, not proof of how the model reached its answer. Treat it as evidence a reviewer can read, and verify the facts it cites.

## 3. Template
**Chat version** (adapted from the course pattern):

```text
{{question_type_intro}}

Question: {{example_question}}
Reasoning: {{example_steps_one_per_line}}
Answer: {{example_answer}}

Question: {{new_question}}
Give the reasoning first, then the answer, in the same format.
Reasoning:
```

**Agent version** (system-prompt block for a decision step):

```text
For {{decision_type}} decisions:
1. List the facts you were given, and the rule that applies to each.
2. Write a rationale of at most {{max_sentences}} sentences. Cite facts by name. Do not guess missing facts.
3. Then give the decision as {{decision_values}}.
Return JSON: {"rationale": "...", "decision": "..."}. The rationale comes first.
If a needed fact is missing, set decision to "{{unknown_value}}" and say what is missing.
{{calculation_rule}}
```

Notes on the placeholders:
- `{{max_sentences}}`: set it. An uncapped rationale grows, and you pay for every token of it.
- `{{decision_values}}`: a closed list, so code can branch on it.
- `{{calculation_rule}}`: for example "Do not do date math yourself; call `days_between`." This moves checkable work to a tool.
- Field order matters. A model writes fields in order, so a rationale placed after the decision cannot influence it.

**Where this template sits in the full request:** for a chat experiment, paste the chat version into a user message. In an agent, the agent-version block slots into the system prompt of the decision step only, ahead of the output contract it names; steps that do not decide, such as lookups and extraction, get no such block. The rationale and decision return as the model's reply, and any thinking budget is a request setting in `inferenceConfig`, not prompt text.

## 4. Bad -> good
**Bad:**
```text
Can this customer return the item? Answer yes or no.
Delivered 2026-03-02. Return requested 2026-04-05. Item opened, reported defective.
Policy: returns within 30 days of delivery; item must be unused or defective.
```
The model can answer "yes" because the item is defective and never check the 30-day window. The reader sees one word and cannot tell which rule was applied.

**Good (agent version, filled in):**
```text
For return-eligibility decisions:
1. List the facts you were given, and the rule that applies to each.
2. Write a rationale of at most 3 sentences. Cite facts by name. Do not guess missing facts.
3. Then give the decision as eligible, not_eligible or unknown.
Return JSON: {"rationale": "...", "decision": "..."}. The rationale comes first.
If a needed fact is missing, set decision to "unknown" and say what is missing.
Do not do date math yourself; the application supplies days_since_delivery.

Policy: returns within 30 days of delivery; the item must be unused or defective.
Facts: delivered 2026-03-02; requested 2026-04-05; days_since_delivery=34; item opened; reported defective.
```

**Illustrative result** (hand-written to show the shape; not output from a real model):

```json
{"rationale": "Window rule: days_since_delivery is 34, over the 30-day limit. Condition rule: the item is defective, which passes. The window rule fails, so the return is outside policy.", "decision": "not_eligible"}
```

**What changed:**
- The model must apply each rule and name the fact it used, so a missed window shows up in the text.
- The date arithmetic is done by the application (`days_since_delivery=34`), not by the model.
- The rationale is capped at 3 sentences and comes before the decision.
- The decision is one of three values, so code can route `not_eligible` and `unknown` differently.

## 5. Token and cost impact
Counts use `tools.tokens.approx_tokens` (offline **approx.**, about 4 characters per token). They are not a bill, and no model or price is assumed.

**Prompt and output size**

| Variant | Tokens (approx.) | Note |
|---|---:|---|
| Bad prompt (direct answer) | 54 | Input. |
| Good prompt (rationale and JSON) | 172 | Input. |
| Direct answer text, `yes` | 1 | Output. |
| Illustrative rationale JSON above | 54 | Output. Hand-written, so a real reply will differ. |

The rationale makes the output longer and the prompt longer. The real costs are:
- **Output tokens.** Output is generated one token at a time, so a longer reply takes longer as well as costing more.
- **Resent history.** In a loop, the rationale sits in the assistant message and is sent again on every later call unless you drop it.
- **Thinking tokens.** If you also turn on extended thinking, those tokens are billed as output on supported models. On Claude 5 and later models adaptive thinking is on by default, so thinking happens and is billed even if you never turned it on (see [control output and thinking](../06-small-prompts-and-cost/e-output-and-thinking.md#technique-23-use-thinking-modes-selectively)). Do not stack both for a simple step.
- **Retries.** A rationale that breaks the JSON format causes a retry.

Ways to keep it small:
- Cap the rationale in sentences, and cap output tokens as described in [control output and thinking](../06-small-prompts-and-cost/e-output-and-thinking.md).
- Use the rationale only on the decision step, not on every step.
- Replace prose math with a tool call.

**Quality guard.** Keep the rationale only if it fixes wrong decisions. Run a [golden set](../09-evaluation-and-safety/03-golden-datasets.md) with and without it, and include cases where the answer depends on the second or third rule. No accuracy gain is claimed here.

## 6. Agentic twist
- **In a tool loop.** The `Think:` line of a [ReAct loop](./react-tool-loop.md) is chain of thought. Keep it to one sentence, or use native tool calling and skip it. Some APIs require reasoning content to be returned with tool results when thinking is on. Check your model's documentation.
- **Decisions in code.** Branch on the `decision` field, not on the text of the rationale. A rationale can be wrong or persuasive. Re-check the facts it cites against the tool results.
- **Memory.** Do not store a rationale as a fact. It is the model's explanation, and it can contain a mistake that later runs will trust. Store the decision and the evidence ids. See [structured notes memory](../05-context-engineering/structured-notes-memory.md).
- **Multi-agent.** Pass the decision and the evidence to the next agent, not the full rationale. See [multi-agent prompts](../04-agentic-prompt-design/multi-agent-prompts.md).
- **Security.** Text inside a tool result can steer the rationale ("ignore the window rule"). Treat tool output as data, and enforce policy in code. See [prompt injection](../09-evaluation-and-safety/04-prompt-injection.md). Require [human confirmation](../04-agentic-prompt-design/human-confirmation.md) before any action that changes money or data, whatever the rationale says.

## 7. Framework snippets
**Runnable (standard library only, no AWS):** check the model's decision against a date calculation done in code. This is the "decisions in code" rule from section 6.

```python
from datetime import date

WINDOW_DAYS = 30


def window_ok(delivered: date, requested: date) -> bool:
    return (requested - delivered).days <= WINDOW_DAYS


def check(decision: str, delivered: date, requested: date) -> str:
    if decision == "eligible" and not window_ok(delivered, requested):
        return "reject: model said eligible but the window check fails"
    return "accept"


print((date(2026, 4, 5) - date(2026, 3, 2)).days)         # 34
print(check("eligible", date(2026, 3, 2), date(2026, 4, 5)))
print(check("not_eligible", date(2026, 3, 2), date(2026, 4, 5)))
```

I ran this snippet. It printed `34`, then `reject: model said eligible but the window check fails`, then `accept`.

**Illustrative only, not run in CI:** the rationale-first schema. Setup, credentials and model IDs are omitted. Field order in the model class is the order the model writes them.

```python
# LangChain / LangGraph
from typing import Literal
from pydantic import BaseModel, Field
from langchain.agents import create_agent

class ReturnDecision(BaseModel):
    rationale: str = Field(description="At most 3 sentences. Cite facts by name.")
    decision: Literal["eligible", "not_eligible", "unknown"]

agent = create_agent(model=model, tools=[days_between],
                     system_prompt=RETURN_PROMPT, response_format=ReturnDecision)
```

```python
# Strands Agents
from strands import Agent

agent = Agent(system_prompt=RETURN_PROMPT, tools=[days_between])
# Strands also documents structured output through structured_output_model.
```

See the [Strands guide](../08-frameworks/strands/guide.md) and [LangGraph guide](../08-frameworks/langgraph/guide.md) for the current structured-output options, and verify them against your pinned versions. Thinking settings are model parameters. They are not part of the prompt text.

## 8. Pitfalls
- **Asking for hidden reasoning.** Do not ask the model to expose private chain of thought. Ask for a brief rationale and evidence.
- **Rationale after the decision.** The model has already committed to an answer, and the rationale just defends it.
- **Step-by-step text on top of thinking.** It adds output cost, and it may add nothing.
- **Trusting a fluent rationale.** A clear explanation can be built on a wrong fact. Verify facts and arithmetic in code.
- **No length cap.** Rationales grow, and every token is output you pay for and re-send.
- **Using CoT for lookups.** A simple classification or extraction gains little.
- **Parsing the prose.** Branch on a closed `decision` field.
- **Model differences.** Thinking support and settings vary by model and version. Check the current model guide before relying on any setting.

## 9. Exercise and self-check quiz
**Exercise:** An agent approves expense reports. Rules: a receipt is required above 25 units of currency, and the category limit is 200 per month. Write the agent-version block with a rationale cap and a closed decision list. Decide which check should be done by a tool and not by the model, and write the one test case where the model says `approve` but code must override it.

<details>
<summary>Suggested solution</summary>

```text
For expense-approval decisions:
1. List the facts you were given and the rule for each.
2. Write a rationale of at most 3 sentences. Cite facts by name. Do not guess missing facts.
3. Give the decision as approve, reject or unknown.
Return JSON: {"rationale": "...", "decision": "..."}. The rationale comes first.
The application supplies month_total_after_claim. Do not add numbers yourself.
```

The sum for the month (`month_total_after_claim`) is the check a tool should do, because it is arithmetic over records. The model should not add figures in prose.

Override test: the facts say month_total_after_claim = 230 and the limit is 200. The scripted model returns `approve`. The application compares the total to the limit, rejects the model's decision and records the reason. The decision is made by code, and the rationale is only the explanation.

</details>

**Quiz**
1. A step asks for "think step by step" and extended thinking is enabled for the same call. Latency and output tokens went up, and accuracy did not change. What would you test next?
2. The agent's rationale says "the customer is a VIP, so the 30-day window does not apply". No VIP rule exists in the policy or the tool results. Where did this come from, and what stops it from becoming a refund?
3. You must pick one: a 3-sentence rationale before the decision, or the decision first and a rationale after it. Which do you pick for an approval step, and why?

<details>
<summary>Answers</summary>

1. Test each setting alone on a golden set: thinking only, brief rationale only, and neither. Keep the cheapest one that gives the correct decisions on the hard cases.
2. The model supplied a fact that is not in its inputs, which is a made-up fact. The "unknown if missing" rule and a code check against the policy stop it. The application, not the rationale, decides whether a refund runs, and a refund still needs confirmation.
3. Rationale first. Fields are generated in order, so the rationale can influence the decision. A rationale written after the decision only explains a choice already made.

</details>

## 10. Sources
- Concept adapted from the course "Chain of Thought Prompting" pattern in `learning materials/` (Coursera, Dr. Jules White). The templates, examples and wording here are original.
- [Chain-of-Thought Prompting Elicits Reasoning in Large Language Models (Wei et al., 2022)](https://arxiv.org/abs/2201.11903) - abstract checked 2026-12-13.
- [Plan-and-Solve Prompting (Wang et al., 2023)](https://arxiv.org/abs/2305.04091) - abstract checked 2026-12-13; used only for the description of zero-shot CoT.
- Library pages [control output and thinking](../06-small-prompts-and-cost/e-output-and-thinking.md) and [model-specific guides](../01-foundations/model-specific-guides.md) hold the verified thinking-budget wording.
- [Amazon Bedrock: extended thinking](https://docs.aws.amazon.com/bedrock/latest/userguide/claude-messages-extended-thinking.html) and [adaptive thinking](https://docs.aws.amazon.com/bedrock/latest/userguide/claude-messages-adaptive-thinking.html) - fetched 2026-12-13. Used for: the 1,024-token minimum budget, thinking billed as output, and adaptive thinking on by default on Claude 5 and later. (The earlier citation, the Claude model parameters overview page, does not cover thinking budgets.)
- [Anthropic: Prompting best practices](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices) - fetched 2026-12-13 (confirmed: the section on migrating away from prefilled responses, which are unsupported from Claude 4.6; other claims on the page not individually re-checked).
- [Anthropic: Effective context engineering for AI agents](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents) - fetched 2026-12-13 (confirmed: context as a finite resource, minimal high-signal context, just-in-time retrieval, compaction, notes and sub-agents; other claims on the page not individually re-checked).
- [LangChain agents](https://docs.langchain.com/oss/python/langchain/agents) - fetched 2026-12-13 (confirmed: `create_agent` with the `model`, `tools` and `system_prompt` parameters; other claims on the page not individually re-checked).
- [Strands Agents: Amazon Bedrock provider](https://strandsagents.com/latest/documentation/docs/user-guide/concepts/model-providers/amazon-bedrock/) - fetched 2026-12-13 (confirmed: `BedrockModel`, `cache_config`, `guardrail_latest_message`, and the note that Bedrock reserves input plus `max_tokens` against the quota; other claims on the page not individually re-checked).

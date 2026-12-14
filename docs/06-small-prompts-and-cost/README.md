# Small prompts, small bills

This playbook is a measurement-first guide to reducing unnecessary prompt and agent work without weakening task quality. Start with the [38-technique summary](./00-summary.md), choose the matching group below, then follow the [decision tree, quality guard, and worksheet](./measurement-and-decision.md). When you need to tell a customer what the agent will cost, use [From prompt size to a customer cost estimate](./customer-cost-estimate.md). It covers cost per conversation, a low, expected and high monthly range, ceilings enforced in code and AWS Budgets backstops.

| Group | Focus | Techniques |
|---|---|---:|
| [A. Write less](./a-write-less.md) | Prompt content and optimization | 1–6 |
| [B. Reuse instead of resend](./b-reuse.md) | Bedrock caching and application caching | 7–8 |
| [C. Send less](./c-context-hygiene.md) | Context, tools, retrieval, isolation, Guardrails | 9–16 |
| [D. Spend tokens on the right model](./d-model-choice.md) | Routing, tiers, batch and later-stage options | 17–20 |
| [E. Control output and thinking](./e-output-and-thinking.md) | Output length, quotas, reasoning and schemas | 21–24 |
| [F. Keep memory prompts small](./f-agentcore-memory.md) | AgentCore Memory | 25–33 |
| [G. Avoid idle and runaway agents](./g-agentcore-runtime.md) | AgentCore Runtime | 34–38 |

## How to read “effect”

An effect is a testable direction, not a promise of savings. The effect column in the summary states what should change; use the measurement instruction to produce a local before/after result. This repository has an offline prompt-caching ledger at [`examples/m07_bedrock_prompt_caching/ledger.md`](../../examples/m07_bedrock_prompt_caching/ledger.md); it is an **approx.** teaching estimate, not a live AWS measurement. For any other prompt, use `tools/token_budget.py`; for usage and costs, use `tools/cost_model.py` with the dated [AWS Price List snapshot](../../tools/pricing.yaml). Offline eval fixtures are scripted examples, not evidence that quality improved.

Do not treat a shorter prompt as better by default. Keep the same task set, model, inference settings and output cap; compare quality and operational outcomes before adopting a change. See [the measurement protocol](./measurement-and-decision.md).

All numerical service/model facts in these pages are sourced from primary documentation and were checked on **2026-12-13**. Rates are stored only in the committed pricing snapshot. A few pages quote dollar figures; those are dated outputs of this repository's tools, and a test fails if they go stale.

## Framework choices

The snippets use current Strands and LangChain/LangGraph APIs as documented in the repository verification log, checked **2026-12-13**. For a concrete prompt-caching request and usage-field example, see [the existing Bedrock caching lesson](../07-aws/bedrock/02-prompt-caching.md).


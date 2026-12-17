# Offline-first agentic case studies

These seven scenarios apply the library's prompt and context techniques to synthetic, realistic workflows. They are teaching cases, not production designs or AWS deployment instructions.

All token ledgers use the repository's offline **approx.** character-based counter and the dated `tools/pricing.yaml` snapshot. See the [ledger inputs and reproduction guide](../../examples/case_studies/README.md). Offline evaluation replays scripted reference outputs; it verifies the evaluation harness and output contract only. It does **not** show model quality, real cache hits, service latency, or production savings. Live AWS measurement remains gated separately.

| Case | Main design focus |
|---|---|
| [Retail support](01-retail-support.md) | AgentCore Memory, actor namespaces, prompt caching, batched events |
| [IT helpdesk triage](02-it-helpdesk-triage.md) | Structured output, routing, few-shot examples, output caps |
| [Insurance claims](03-insurance-claims.md) | Long-document ordering, evidence quotes, truncation, isolated work |
| [Travel booking](04-travel-booking.md) | Slot filling, preference memory, clarify-before-act |
| [SRE incident response](05-sre-incident-response.md) | Narrow tool selection, offloaded logs, bounded ReAct |
| [Policy Q&A](06-policy-qa.md) | Bedrock Knowledge Bases, citations, abstention, Guardrails |
| [DevOps self-healing](07-devops-self-healing.md) | Staged healing, approval gates, plan artifacts, rollback |

Each case has a **Prompt techniques used and why** table in its optimized-design section. The table shows how the optimized prompt applies each technique, why that technique was chosen and how it changes each turn's approximate token count. For short, filled-in prompts for each pattern, see [the pattern selector](../00-start-here/pattern-selector.md#what-the-prompt-looks-like).


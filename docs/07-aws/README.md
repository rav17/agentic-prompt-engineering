# AWS service guides

These pages focus on AWS-specific prompt, memory and runtime behavior. Each page lists its sources and says which ones were fetched on 2026-12-13 and which were not re-fetched. No AWS calls or resource creation were performed while authoring.

Start with [choosing the AWS layer](./choosing-the-aws-layer.md) if you are not sure which AWS product runs your agent.

Several pages here start section 2 with an **At a glance** table of the settings and limits to remember. Labels such as `[AC-Memory]` are explained in the [tag key](../reference/glossary.md#tags-used-in-the-lessons).

## Bedrock

- [Converse and CountTokens](./bedrock/01-converse-and-counttokens.md)
- [Prompt caching](./bedrock/02-prompt-caching.md)
- [Prompt Management and Optimization](./bedrock/03-prompt-management-and-optimization.md)
- [Models, RAG and Guardrails](./bedrock/04-models-rag-and-guardrails.md)
- [Prompt building for agentic RAG with Knowledge Bases](./bedrock/05-agentic-rag-prompt-building.md)
- [RAG prompt-building best practices: a checklist from documents to answer](./bedrock/06-rag-prompt-best-practices.md)
- [Multimodal prompting: images and documents](./bedrock/07-multimodal-prompting.md)
- [Latency and streaming: time to first token](./bedrock/08-latency-and-streaming.md)

## AgentCore

- [Memory: concepts, strategies and retrieval](./agentcore-memory/01-memory-fundamentals-and-retrieval.md)
- [Memory: event economics and safety](./agentcore-memory/02-event-economics-and-safety.md)
- [Memory: strategies for user-facing agents, and memory in prompts](./agentcore-memory/03-strategies-for-user-facing-agents.md)
- [Memory in practice: retrieved records, tags in the prompt, and direct access versus Gateway](./agentcore-memory/04-memory-in-the-prompt-and-through-gateway.md)
- [Runtime: cost and lifecycle](./agentcore-runtime/01-runtime-cost-and-lifecycle.md)
- [Gateway and Harness: tools, context and measurement](./agentcore-gateway-harness/01-gateway-and-harness.md)
- [Evaluations: scoring sessions in development, CI and production](./agentcore-evaluations/01-evaluations.md)
- [Optimization: improve a prompt with traces, recommendations and A/B tests](./agentcore-optimization/01-optimization-loop.md)
- [Policy: which rules belong in the prompt and which at the gateway](./agentcore-policy/01-policy-and-prompt-rules.md)

Consult the [reference verification log](../reference/verification-log.md) and [open questions](../reference/open-questions.md) for facts intentionally left uncertain, including Guardrails per-unit prices and live performance results.


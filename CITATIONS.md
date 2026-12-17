# Citations and source notes

**Checked: 2026-12-13.** Lessons paraphrase ideas and facts; examples and templates are original unless explicitly quoted and attributed. Re-check volatile facts (model availability, package APIs, prices, service limits) before reusing them. See the [verification log](docs/reference/verification-log.md) and [open questions](docs/reference/open-questions.md).

## Learning materials supplied with this project

- Dr. Jules White, Vanderbilt University, Coursera prompt-engineering course materials supplied in `learning materials/` (course transcripts, prompt-pattern worksheets and examples). Concepts are summarized and translated into agent workflows; the original templates and transcript text are not reproduced.
- AWS PartnerCast recording, *Amazon Bedrock & Prompt Engineering - Technical*, supplied as `learning materials/AWS PartnerCast - Amazon Bedrock & Prompt Engineering - Technical.mp4`. The library notes legacy prompt formatting where relevant and teaches current Converse patterns instead.
- Coursera completion certificate, supplied as `learning materials/Coursera 7KC9FUISGW65.pdf`; it is source metadata, not content reproduced in the library.

## Official AWS and framework sources

| Topic | Primary source |
|---|---|
| Bedrock prompt caching, supported models, cache checkpoints, TTL, pricing fields | [Amazon Bedrock prompt caching](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html) |
| Bedrock token counting | [Count tokens for a model](https://docs.aws.amazon.com/bedrock/latest/userguide/count-tokens.html) |
| Bedrock Converse request and response shapes | [Converse API](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html) |
| Bedrock service pricing | [Amazon Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) |
| AgentCore Memory and Runtime pricing | [Amazon Bedrock AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/) |
| AgentCore documentation | [Amazon Bedrock AgentCore Developer Guide](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/) |
| AgentCore CLI | [AWS AgentCore CLI source and documentation](https://github.com/aws/agentcore-cli) |
| Strands on Bedrock | [Strands Amazon Bedrock provider guide](https://strandsagents.com/latest/documentation/docs/user-guide/concepts/model-providers/amazon-bedrock/) |
| Strands prompt caching | [Strands Bedrock prompt-caching guide](https://strandsagents.com/docs/user-guide/sdk/model-providers/amazon-bedrock-prompt-caching/) |
| LangChain AWS middleware | [AWS middleware integrations](https://docs.langchain.com/oss/python/integrations/middleware/aws) |
| LangGraph and LangChain APIs | [LangChain Python documentation](https://docs.langchain.com/oss/python/) |
| AgentCore service list (Harness, Runtime, Memory, Gateway, Identity, Code Interpreter, Browser, Observability, Evaluations, Optimization, Policy, Registry, Payments) | [What is Amazon Bedrock AgentCore?](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html), fetched 2026-12-17 |
| AgentCore Optimization: recommendations, configuration bundles, A/B tests | [Optimization](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/optimization.html), [how it works](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/optimization-how-it-works.html), [recommendations](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/optimization-recommendations.html), [A/B testing](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ab-testing.html), [configuration bundles](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/configuration-bundles.html), fetched 2026-12-17 |
| AgentCore Policy | [Policy overview](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy.html) and [core concepts](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-core-concepts.html), fetched 2026-12-17 |
| AgentCore Gateway Lambda targets and MCP tool calls | [Lambda targets](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-add-target-lambda.html), [call a tool](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-using-mcp-call.html), fetched 2026-12-17 |
| Runtime header forwarding and inbound JWT | [Custom headers](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-header-allowlist.html), [inbound and outbound auth](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-oauth.html), fetched 2026-12-17 |
| AgentCore CLI commands, memory and gateway docs | [CLI README](https://github.com/aws/agentcore-cli), [commands](https://github.com/aws/agentcore-cli/blob/main/docs/commands.md), [memory](https://github.com/aws/agentcore-cli/blob/main/docs/memory.md), [gateway](https://github.com/aws/agentcore-cli/blob/main/docs/gateway.md), fetched 2026-12-17 |
| Images and documents in Converse; Claude vision | [Converse guide](https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference.html), [Anthropic vision](https://platform.claude.com/docs/en/build-with-claude/vision), [coordinates](https://platform.claude.com/docs/en/build-with-claude/vision-coordinates), fetched 2026-12-17 |
| Streaming, latency-optimized inference and service tiers | [ConverseStream](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_ConverseStream.html), [latency-optimized inference](https://docs.aws.amazon.com/bedrock/latest/userguide/latency-optimized-inference.html), [service tiers](https://docs.aws.amazon.com/bedrock/latest/userguide/service-tiers-inference.html), fetched 2026-12-17 |
| AgentCore Memory through Gateway (connector, OAuth, fine-grained access control, restricting direct access) | [Memory through a gateway](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory-gateway-connector.html), [setup](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory-gateway-setup.html), [OAuth](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory-gateway-oauth.html), [access control](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory-gateway-fgac.html), [restrict access](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory-gateway-restrict-access.html), fetched 2026-12-17 |
| Bedrock Agents Classic maintenance mode | [Maintenance mode](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html), fetched 2026-12-17 |
| OWASP Top 10 for LLM Applications | [OWASP GenAI Security Project](https://genai.owasp.org/llm-top-10/). Not fetched as a list; the 2026 edition details come from a [secondary source](https://www.honeyhive.ai/learn/owasp-llm-top-10) (2026-12-17) and are unverified. |
| Claude prompting guidance | [Claude prompting best practices](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices) |
| Claude context engineering | [Effective context engineering for AI agents](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents) |
| Claude tool design | [Writing effective tools for agents](https://www.anthropic.com/research/writing-tools-for-agents) |
| AWS prompt engineering guidance | [AWS Prescriptive Guidance](https://docs.aws.amazon.com/prescriptive-guidance/latest/llm-prompt-engineering-best-practices/best-practices.html) |
| AWS Well-Architected cost guidance | [Generative AI Lens: cost optimization](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/cost-optimization.html) |

Prices in the repo are a dated snapshot from the public AWS Price List bulk API, generated by
[`tools/fetch_prices.py`](tools/fetch_prices.py). `tools/pricing.yaml` records each source URL and
retrieval date. The pricing pages remain authoritative for current rates.

## Lesson-level source register

This deduplicated register includes the external URLs listed in the lesson `Sources` sections. They
were checked on **2026-12-13**, unless a lesson or the verification log states a different date.
Framework/package behavior was also checked against the installed versions; those introspection
results are dated **2026-12-12** in the [verification log](docs/reference/verification-log.md).

| Source | Verification |
|---|---|
| [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/) | 2026-12-13 |
| [Amazon Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) | 2026-12-13 |
| [CreateEvent API](https://docs.aws.amazon.com/bedrock-agentcore/latest/APIReference/API_CreateEvent.html) | 2026-12-13 |
| [RetrieveMemoryRecords API](https://docs.aws.amazon.com/bedrock-agentcore/latest/APIReference/API_RetrieveMemoryRecords.html) | 2026-12-13 |
| [SearchCriteria API](https://docs.aws.amazon.com/bedrock-agentcore/latest/APIReference/API_SearchCriteria.html) | 2026-12-13 |
| [StopRuntimeSession API](https://docs.aws.amazon.com/bedrock-agentcore/latest/APIReference/API_StopRuntimeSession.html) | 2026-12-13 |
| [AgentCore CLI quickstart](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-get-started-cli.html) | 2026-12-13 |
| [AgentCore Runtime service quotas](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html) | 2026-12-13 |
| [Gateway semantic tool search](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-using-mcp-semantic-search.html) | 2026-12-13 |
| [AgentCore Gateway](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway.html) | 2026-12-13 |
| [Harness memory](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-memory.html) | 2026-12-13 |
| [Harness models and instructions](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-models.html) | 2026-12-13 |
| [AgentCore Harness observability and cost controls](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-operations.html) | 2026-12-13 |
| [Harness tools and `allowedTools`](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-tools.html) | 2026-12-13 |
| [Harness overview](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness.html) | 2026-12-13 |
| [Customize a built-in memory strategy](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory-custom-strategy.html) | 2026-12-13 |
| [AgentCore Memory with LangChain/LangGraph](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory-integrate-lang.html) | 2026-12-13 |
| [AgentCore Memory types](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory-types.html) | 2026-12-13 |
| [AgentCore Memory guide](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory.html) | 2026-12-13 |
| [Runtime lifecycle settings](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-lifecycle-settings.html) | 2026-12-13 |
| [AgentCore Runtime permissions and least privilege](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-permissions.html) | 2026-12-13 |
| [AgentCore Runtime framework integration](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/using-any-agent-framework.html) | 2026-12-13 |
| [Bedrock Knowledge Bases retrieval](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_Retrieve.html) | 2026-12-13 |
| [Amazon Bedrock Converse API](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html) | 2026-12-13 |
| [Amazon Bedrock CountTokens API](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_CountTokens.html) | 2026-12-13 |
| [Bedrock conversation inference](https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference.html) | 2026-12-13 |
| [Amazon Bedrock CountTokens guide](https://docs.aws.amazon.com/bedrock/latest/userguide/count-tokens.html) | 2026-12-13 |
| [Guardrails IAM permissions](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-permissions.html) | 2026-12-13 |
| [Bedrock Guardrails prompt-attack filter](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-prompt-attack.html) | 2026-12-13 |
| [Bedrock Guardrails input tagging](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-tagging.html) | 2026-12-13 |
| [Amazon Bedrock Guardrails](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails.html) | 2026-12-13 |
| [Bedrock inference parameters](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-parameters.html) | 2026-12-13 |
| [Knowledge Bases query configuration](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-test-config.html) | 2026-12-13 |
| [Amazon Bedrock model cards](https://docs.aws.amazon.com/bedrock/latest/userguide/model-cards.html) | 2026-12-13 |
| [Claude model parameters and extended thinking](https://docs.aws.amazon.com/bedrock/latest/userguide/model-parameters-anthropic-claude-messages.html) | 2026-12-13 |
| [Claude model parameters](https://docs.aws.amazon.com/bedrock/latest/userguide/model-parameters-claude.html) | 2026-12-13 |
| [Bedrock regional model availability](https://docs.aws.amazon.com/bedrock/latest/userguide/models-region-compatibility.html) | 2026-12-13 |
| [Bedrock supported models](https://docs.aws.amazon.com/bedrock/latest/userguide/models-supported.html) | 2026-12-13 |
| [Amazon Bedrock prompt caching](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html) | 2026-12-13 |
| [Bedrock prompt-engineering guidelines](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-engineering-guidelines.html) | 2026-12-13 |
| [Bedrock Prompt Optimization](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-management-optimize.html) | 2026-12-13 |
| [Bedrock Prompt Management](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-management.html) | 2026-12-13 |
| [Bedrock Intelligent Prompt Routing](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-routing.html) | 2026-12-13 |
| [Amazon Bedrock quotas](https://docs.aws.amazon.com/bedrock/latest/userguide/quotas.html) | 2026-12-13 |
| [AWS Prescriptive Guidance: prompt-engineering best practices](https://docs.aws.amazon.com/prescriptive-guidance/latest/llm-prompt-engineering-best-practices/best-practices.html) | 2026-12-13 |
| [AWS Well-Architected Generative AI Lens: cost optimization](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/cost-optimization.html) | 2026-12-13 |
| [GENCOST05-BP01 Create stopping conditions](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/gencost05-bp01.html) | 2026-12-13 |
| [GENCOST03-BP02 Control model response length](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/gencost03-bp02.html) | 2026-12-13 |
| [Managing your costs with AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html) | 2026-12-13 |
| [Creating an AI cost budget](https://docs.aws.amazon.com/cost-management/latest/userguide/create-ai-cost-budget.html) | 2026-12-13 |
| [Blocking Amazon Bedrock usage with an AI budget](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-action-block-bedrock.html) | 2026-12-13 |
| [AWS Cost Anomaly Detection](https://docs.aws.amazon.com/cost-management/latest/userguide/manage-ad.html) | 2026-12-13 |
| [Create an application inference profile](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-create.html) | 2026-12-13 |
| [LangChain AWS middleware guide](https://docs.langchain.com/oss/python/integrations/middleware/aws) | 2026-12-13 |
| [LangChain agents](https://docs.langchain.com/oss/python/langchain/agents) | 2026-12-13 |
| [LangChain built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in) | 2026-12-13 |
| [LangChain middleware overview](https://docs.langchain.com/oss/python/langchain/middleware/overview) | 2026-12-13 |
| [LangChain multi-agent patterns](https://docs.langchain.com/oss/python/langchain/multi-agent) | 2026-12-13 |
| [LangChain structured output](https://docs.langchain.com/oss/python/langchain/structured-output) | 2026-12-13 |
| [LangChain agent testing](https://docs.langchain.com/oss/python/langchain/test) | 2026-12-13 |
| [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api) | 2026-12-13 |
| [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) | 2026-12-13 |
| [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence) | 2026-12-13 |
| [LangGraph subgraphs](https://docs.langchain.com/oss/python/langgraph/use-subgraphs) | 2026-12-13 |
| [NIST AI Risk Management Framework](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf) | 2026-12-13 |
| [Claude prompting best practices](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices) | 2026-12-13 |
| [LangChain AWS prompt-caching API reference](https://reference.langchain.com/python/langchain-aws/middleware/prompt_caching/BedrockPromptCachingMiddleware) | 2026-12-13 |
| [Strands user guide](https://strandsagents.com/docs/user-guide/) | 2026-12-13 |
| [Strands agent loop](https://strandsagents.com/docs/user-guide/sdk/agents/agent-loop/) | 2026-12-13 |
| [Strands structured output](https://strandsagents.com/docs/user-guide/sdk/agents/structured-output/) | 2026-12-13 |
| [Strands Bedrock prompt-caching guide](https://strandsagents.com/docs/user-guide/sdk/model-providers/amazon-bedrock-prompt-caching/) | 2026-12-13 |
| [Strands Python quickstart](https://strandsagents.com/docs/user-guide/sdk/quickstart/python/) | 2026-12-13 |
| [Strands Bedrock provider guide](https://strandsagents.com/latest/documentation/docs/user-guide/concepts/model-providers/amazon-bedrock/) | 2026-12-13 |
| [Anthropic context engineering for agents](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents) | 2026-12-13 |
| [Anthropic tool-design guidance](https://www.anthropic.com/research/writing-tools-for-agents) | 2026-12-13 |
| [Bedrock extended thinking (Claude)](https://docs.aws.amazon.com/bedrock/latest/userguide/claude-messages-extended-thinking.html) | 2026-12-13 |
| [Bedrock adaptive thinking (Claude)](https://docs.aws.amazon.com/bedrock/latest/userguide/claude-messages-adaptive-thinking.html) | 2026-12-13 |
| [Amazon Nova 2 extended thinking](https://docs.aws.amazon.com/nova/latest/nova2-userguide/extended-thinking.html) | 2026-12-13 |

The public AWS Price List snapshot uses these source files, retrieved **2026-12-12**:

| Price source | Retrieved |
|---|---|
| [AWS Price List bulk API guide](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/using-the-aws-price-list-bulk-api.html) | 2026-12-12 |
| [Amazon Bedrock foundation model price list](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBedrockFoundationModels/current/us-east-1/index.json) | 2026-12-12 |
| [Amazon Bedrock price list](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBedrock/current/us-east-1/index.json) | 2026-12-12 |
| [Amazon Bedrock AgentCore price list](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBedrockAgentCore/current/us-east-1/index.json) | 2026-12-12 |

## Research papers fetched for the reasoning lessons
| Paper | Fetched |
|---|---|
| [Least-to-Most Prompting Enables Complex Reasoning in Large Language Models (Zhou et al., 2022)](https://arxiv.org/abs/2205.10625) | 2026-12-18 (abstract confirmed: title, authors, motivation, strategy, SCAN result) |
| [Tree of Thoughts: Deliberate Problem Solving with Large Language Models (Yao et al., 2023)](https://arxiv.org/abs/2305.10601) | 2026-12-18 (abstract confirmed: title, authors, framework, tasks, Game of 24 result) |

## Standards and security sources fetched for the risk map and multimodal lesson
| Source | Fetched |
|---|---|
| [OWASP Top 10 for LLM Applications, LLM01:2025 Prompt Injection](https://genai.owasp.org/owasp-top-10-for-llm-applications/llm01-prompt-injection/) | 2026-12-18 (confirmed: 2025 numbering of the first entry; direct and indirect injection; the mitigation list) |
| [OWASP bare-number entry LLM07 (2023-24 edition)](https://genai.owasp.org/owasp-top-10-for-llm-applications/llm07/) and [LLM10](https://genai.owasp.org/owasp-top-10-for-llm-applications/llm10/) | 2026-12-18 (confirmed: these URLs serve Insecure Plugin Design and Model Theft, so numbering varies by URL on OWASP's own site) |
| [Amazon Nova vision understanding prompting best practices](https://docs.aws.amazon.com/nova/latest/userguide/prompting-video-understanding.md) and [vision prompting techniques](https://docs.aws.amazon.com/nova/latest/userguide/prompting-vision-prompting.md) | 2026-12-18 |
| [Amazon Nova 2 prompting multimodal inputs](https://docs.aws.amazon.com/nova/latest/nova2-userguide/prompting-multimodal.html) | 2026-12-18 |

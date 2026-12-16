# Troubleshooting: from symptom to lesson

Start with what you see. Each row gives the first thing to check and the lesson that explains it. For a method that works across symptoms, read the [prompt iteration loop](../09-evaluation-and-safety/07-prompt-iteration-loop.md). Do not change two things at once.

## The answer is wrong or inconsistent

| Symptom | Check first | Lesson |
|---|---|---|
| Invents facts that are not in your documents | Is the evidence in the prompt? Does the prompt allow "I don't know" and ask for a quote first? | [Grounding](../01-foundations/uncertainty-and-grounding.md) |
| Ignores one of your rules | Is the prompt long, or do two rules conflict? Does the rule say why? | [Clarity and rules](../01-foundations/clarity-and-rules.md) |
| Output format varies | Did you show the exact format once? Do you validate it in code? | [Output control](../01-foundations/output-control.md) |
| Different answer on each run | Temperature and top-p. Remember that low temperature reduces variation but does not remove it. | [Inference parameters](../01-foundations/inference-parameters.md) |
| Good on your examples, poor on real input | Is your test set too small or too neat? Add messy and adversarial cases. | [Golden datasets](../09-evaluation-and-safety/03-golden-datasets.md) |
| The same prompt behaves differently on another model | Prompt habits differ between model families. Re-test, do not assume. | [Model-specific guides](../01-foundations/model-specific-guides.md) |
| Quality drops late in a long conversation | The context is crowded, stale or contradictory. | [Context failure modes](../05-context-engineering/context-failure-modes.md) |

## The agent uses tools badly

| Symptom | Check first | Lesson |
|---|---|---|
| Picks the wrong tool | Do two descriptions overlap? Does each say when not to use it? | [Tool descriptions](../04-agentic-prompt-design/tool-descriptions.md) |
| Calls a tool with bad arguments | Schema types and enums. Does the error message say how to fix the call? | [Tool results and errors](../04-agentic-prompt-design/tool-results-pagination-errors.md) |
| Repeats the same failing call | Does the error steer? Is there a retry cap and a stop rule in code? | [Error recovery](../04-agentic-prompt-design/error-recovery-stopping.md) |
| Loops without finishing | Iteration cap in code, and a clear final-answer rule. | [ReAct](../03-reasoning-and-acting/react-tool-loop.md) |
| Does something it should not have | The prompt is not a barrier. Add a permission check, a confirmation or a gateway policy. | [Human confirmation](../04-agentic-prompt-design/human-confirmation.md), [AgentCore Policy](../07-aws/agentcore-policy/01-policy-and-prompt-rules.md) |
| Follows instructions found in a tool result or a web page | Label tool output as data and limit what the agent can do after reading it. | [Prompt injection](../09-evaluation-and-safety/04-prompt-injection.md) |
| Behaves oddly with many tools | The tool list is large. Load fewer tools per turn. | [Gateway and Harness](../07-aws/agentcore-gateway-harness/01-gateway-and-harness.md) |

## The bill is higher than expected

| Symptom | Check first | Lesson |
|---|---|---|
| Input tokens grow with every turn | History and tool results are re-sent each call. Trim or summarize. | [Context is a budget](../05-context-engineering/context-budget.md) |
| Cache reads stay at zero | Does the cached prefix change between calls? Is it long enough for the model? Is the model supported? Has the cache expired? | [Prompt caching](../07-aws/bedrock/02-prompt-caching.md) |
| Output tokens are high | A missing length rule, or reasoning tokens billed as output. | [Chain of thought](../03-reasoning-and-acting/chain-of-thought.md) |
| One request is far dearer than the rest | A loop without a cap, or a large tool result. | [Error recovery](../04-agentic-prompt-design/error-recovery-stopping.md) |
| Memory costs more than the model | How many events does each turn write, and how much is retrieved back? | [Event economics](../07-aws/agentcore-memory/02-event-economics-and-safety.md) |
| Runtime cost is high while the agent is idle | Session lifetime and idle time. | [Runtime cost and lifecycle](../07-aws/agentcore-runtime/01-runtime-cost-and-lifecycle.md) |
| You cannot say what one conversation costs | Price a whole conversation and set a ceiling in code. | [Customer cost estimate](../06-small-prompts-and-cost/customer-cost-estimate.md) |

## Something fails on AWS

| Symptom | Check first | Lesson |
|---|---|---|
| `CreateAgent` returns `AccessDeniedException` about maintenance mode | Bedrock Agents Classic is closed to accounts without recent use. Choose another option. | [Choosing the AWS layer](../07-aws/choosing-the-aws-layer.md) |
| A model ID is rejected or not found | Region, account access and whether the model needs an inference profile. Read the ID from configuration. | [Models](./models.md) |
| Token counts differ from the bill | Offline counts are approximate. Use CountTokens for real counts, and read `usage` from the response. | [Converse and CountTokens](../07-aws/bedrock/01-converse-and-counttokens.md) |
| Throttling or timeouts under load | Retry with backoff, cap loop length, and check quotas and Region. | [AWS best practices](../11-production/06-aws-best-practices.md) |
| An agent does not remember the user | Memory strategy, actor and session IDs, and whether the record is retrieved into the prompt. | [Memory fundamentals](../07-aws/agentcore-memory/01-memory-fundamentals-and-retrieval.md) |
| A recommendation or A/B test cannot find traces | Observability, Transaction Search and the log group ARN. Wait a few minutes for telemetry. | [Optimization loop](../07-aws/agentcore-optimization/01-optimization-loop.md) |
| You cannot see why an agent chose a tool | Tracing is off or sparse. | [Observability](../11-production/04-observability.md) |
| A live example costs money you did not expect | Live mode is opt-in. Check `PEL_LIVE`, the spend cap and your AWS Budgets alert. | [How to use this library](../00-start-here/how-to-use.md) |

## The library does not run

| Symptom | Check first |
|---|---|
| `ModuleNotFoundError` for `langgraph`, `strands` or `pytest` | The virtual environment is not active, or `requirements-dev.txt` is not installed. Activate it and install it. |
| An example cannot find `tools` or `examples` | Run commands from the repository root with `python -m package.module`. |
| `PEL_LIVE` is set and a call fails | You need AWS credentials, a Region, a model you can use and IAM permission. Unset `PEL_LIVE` to return to offline mode. |
| A test fails after you edit a lesson | `python -m pytest tests -q` names the check: structure, links, prices, templates or snippets. Read the message. |

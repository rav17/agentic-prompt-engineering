# AgentCore Gateway and Harness: tools, context and cost

This guide covers the managed tool surface and managed Harness. No gateway/harness resources are created or invoked here.

## 1. Why it matters for agents

An agent with many tools carries large schemas even when most tools are irrelevant to a turn. AgentCore Gateway can expose governed tools and semantic search can discover the relevant ones on demand. The managed Harness configures model, prompt, tools, memory and execution controls while running the agent loop. Both can help reduce tool/context sprawl, but they add their own calls, usage and authorization boundaries.

## 2. The technique

### <a id="gateway-semantic-tool-search"></a>Lesson 1 — Gateway semantic tool search [AC-Runtime] [Any]

Enable semantic search for a Gateway and query the `x_amz_bedrock_agentcore_search` tool with a natural-language request. It returns relevant tool definitions for subsequent selection; it does not itself execute the selected business action. Gateway is an MCP-compatible endpoint with authentication and governed target connections. Semantic search availability is Region/configuration-specific. AWS [Gateway search guide](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-using-mcp-semantic-search.html) and [Gateway guide](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway.html) checked 2026-12-13.

**Measure:** count search/invocation calls, returned tool-schema tokens, tool-selection accuracy, latency and Gateway operations.
**Trade-off:** Search adds a call and can return a poor match; validate the returned tool, arguments and authorization.

**Illustrative MCP request body only—not executed.** It requires a configured Gateway endpoint and supported protocol; no Gateway client or AWS request is made here.

```json
{
  "method": "tools/call",
  "params": {
    "name": "x_amz_bedrock_agentcore_search",
    "arguments": {"query": "{{current_task_and_needed_capability}}"}
  }
}
```

### <a id="harness-allowedtools"></a>Lesson 2 — Harness `allowedTools` and least privilege [AC-Runtime]

Harness `allowedTools` selects which configured/built-in tools the agent can use in an invocation. Prefer explicit selectors to a wildcard unless every configured and built-in capability is intended. AWS documents that the recommended built-in tool set adds **approximately 3,000 input tokens per model request**; this is a service-doc estimate that varies by model and tool definitions, not a local measurement. It remains open question Q11. Tool definitions consume input even when not called. (AWS [Harness tools](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-tools.html), checked 2026-12-13.)

**Measure:** record tool-definition tokens before/after, discovery overhead and tool-selection quality.
**Trade-off:** Over-restricting can prevent task completion; over-broad tool access increases context and potential impact. `allowedTools` controls LLM tool selection during `InvokeHarness`, not direct command APIs/IAM.

### <a id="harness-truncation-and-retrieve-context"></a>Lesson 3 — Harness truncation and `retrieve_context` [AC-Runtime]

Harness truncation supports `sliding_window`, `summarization` or `none`. The built-in `retrieve_context` moves tool results larger than **approximately 1,500 tokens** out of active context and leaves a preview; it can retrieve full output later. Defaults and exact behavior may change, so inspect current Harness documentation. The preview threshold is a documented approximate value, not a measured value for every model/result. (AWS [Harness tools](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-tools.html) and [cost controls](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-operations.html), checked 2026-12-13.)

**Measure:** count prompt tokens after truncation, full-result retrieval calls, preview usefulness and answer correctness.
**Trade-off:** A preview may omit a needed value; retrieval adds a tool operation. Summarization can lose details and use model tokens.

### <a id="harness-memory-and-prompt-caching"></a>Lesson 4 — Harness memory and prompt caching [AC-Runtime] [AC-Memory] [Bedrock]

Harness managed memory persists raw short-term session events and can extract long-term records. Managed Memory can be enabled by default for a new Harness; disable it when unused and understand the standard Memory charges. Prompt caching may reduce repeated eligible input processing, but does not replace Harness memory or conversation persistence. See [Harness Memory](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-memory.html), checked 2026-12-13.

**Measure:** memory event/record/retrieval usage, cache read/write counters, total context and model calls.
**Trade-off:** Memory creates persistent data and charges; caching does not persist conversations. Use managed or bring-your-own Memory intentionally.

### <a id="recommendations-and-evaluations"></a>Lesson 5 — Recommendations and Evaluations [AC-Runtime]

AgentCore Harness observability traces can support prompt/tool-description recommendations and evaluation workflows. Treat a generated recommendation as a candidate: version it, inspect semantic and safety changes, run an eval and compare complete usage before deployment. Harness documentation describes evaluation/optimization and A/B testing capabilities; availability and configuration should be rechecked for the account/Region.

**Measure:** trace-based behavior, before/after task quality, confidence/quality measures, latency and full usage.
**Trade-off:** Statistical or model-based evaluation does not replace critical-case review; recommendations can regress task behavior.

## 3. Template

**Illustrative planning template—not validated or deployed.** Replace placeholders with the current Harness schema and test in a non-production setup.

```yaml
tools:
  - gateway: {{approved_gateway_reference}}
allowedTools:
  - {{specific_tool_selector}}
truncation:
  strategy: {{sliding_window_or_summarization_or_none}}
  # Choose all context limits from a measured quality/cost test.
memory:
  mode: {{disabled_managed_or_existing}}
limits:
  maxIterations: {{validated_limit}}
  timeoutSeconds: {{validated_deadline}}
  maxTokens: {{validated_output_cap}}
```

This is a planning template, not a complete deployable Harness schema. Use current CLI/API field names for the pinned release.

## 4. Bad → good

**Bad:** Give the Harness `allowedTools=["*"]`, attach every Gateway tool, replay all tool output, and enable Memory without a use case.

**Good:** Configure the Gateway as a governed tool surface, retrieve only relevant definitions, allow only task-required tools, preview/offload large results, and enable Memory only when persistence is needed.

Do not treat tool hiding as a security boundary: enforce IAM and service authorization independently.

## 5. Token and cost impact

Tool schemas, memory context, history and retrieved results contribute to model input. Gateway search, tool operations, Runtime, Memory and observability each have separate usage. Use `tools/cost_model.py` with the [dated pricing snapshot](../../../tools/pricing.yaml); do not infer savings from the documented Harness tool-set estimate. The approximately 3,000-token estimate and approximately 1,500-token retrieval threshold are documented values, not committed local measurements; see [Q11](../../reference/open-questions.md#not-verified-in-research).

## 6. Agentic twist

Gateway search is a discovery action; a selected tool call is a separate action. Harness handles the loop, session, memory and tool invocation, while IAM and Gateway policies govern access. Observe tool selection and execution as distinct spans. Keep tool results as untrusted data and validate before subsequent actions.

## 7. Framework snippets

The framework fragments below are illustrative and not standalone or tested as written. They require application-provided credentials, endpoint and adapter setup; this documentation does not contact AWS. The [offline framework mock tests](../../../tests/test_framework_mocks.py) cover selected Bedrock/Memory integrations, not Gateway MCP calls.

**Strands — illustrative fragment, not tested as written**

```python
from strands import Agent
from strands.tools.mcp import MCPClient
from mcp.client.streamable_http import streamablehttp_client

gateway_client = MCPClient(
    lambda: streamablehttp_client(url=gateway_endpoint, headers=auth_headers)
)
with gateway_client:
    agent = Agent(
        system_prompt="Discover only tools needed for the current task.",
        tools=gateway_client.list_tools_sync(),
    )
```

**LangGraph / LangChain — illustrative fragment, not tested as written**

```python
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain.agents import create_agent

client = MultiServerMCPClient({
    "agentcore_gateway": {
        "transport": "streamable_http",
        "url": gateway_endpoint,
        "headers": auth_headers,
    }
})
tools = await client.get_tools()
agent = create_agent(model, tools=tools, system_prompt=stable_prompt)
```

These MCP integration examples are schematic: verify the current framework adapter and gateway protocol version. Do not embed credentials in source code; no live Gateway was contacted.

## 8. Pitfalls

- Semantic search must be enabled and supported for the Gateway/Region.
- Search results are candidates, not permission grants or safe tool plans.
- Wildcard `allowedTools` may include powerful built-in shell/filesystem tools; use least privilege.
- The docs' approximately 3,000-token tool overhead and approximately 1,500-token result threshold are not repository measurements.
- Harness `allowedTools` does not replace IAM restrictions for direct Runtime command APIs.
- Harness memory can carry ongoing event and record charges; disable it when not needed.
- Trace-based recommendations need evaluation before deployment.

## 9. Exercise and self-check quiz

**Exercise:** Design a Harness for a read-only order support agent with a large catalog of Gateway tools. Choose `allowedTools`, a search strategy, a truncation policy and a memory choice. Define a test for tool discovery and cross-customer isolation.

<details><summary>Solution</summary>

Expose only the order lookup and policy retrieval capabilities needed, use Gateway semantic search to discover narrower tool schemas if the collection warrants it, and enforce customer authorization at the tool/API layer. Offload large results with a retrieval handle and keep a small evidence preview. Disable memory unless the agent needs continuity; if enabled, scope it to an actor. Test no match, wrong-tenant order ID, injection in a result and exact-detail retrieval.

</details>

**Quiz**

1. What is the distinction between Gateway semantic search and a business tool invocation?
2. Is the documented built-in tool overhead a locally measured result?
3. Does `allowedTools` replace IAM?

<details><summary>Answers</summary>

1. Search discovers relevant tool definitions; the agent later invokes a selected tool.
2. No; it is an approximate service-document estimate and can vary.
3. No; IAM and service authorization remain independent enforcement layers.

</details>

## 10. Sources

- [AgentCore Gateway](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway.html) — checked 2026-12-13.
- [Gateway semantic tool search](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-using-mcp-semantic-search.html) — checked 2026-12-13.
- [Harness overview](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness.html) — checked 2026-12-13.
- [Harness tools and `allowedTools`](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-tools.html) — checked 2026-12-13.
- [Harness models and instructions](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-models.html) — checked 2026-12-13.
- [Harness memory](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-memory.html) — checked 2026-12-13.
- [Harness operations and costs](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-operations.html) — checked 2026-12-13.
- [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/) — checked 2026-12-13.
- [Repository open questions](../../reference/open-questions.md#not-verified-in-research) — reviewed 2026-12-13.


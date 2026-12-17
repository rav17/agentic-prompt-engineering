# AgentCore Gateway and Harness: tools, context and cost

This guide covers the managed tool surface and managed Harness. No gateway/harness resources are created or invoked here.

## 1. Why it matters for agents

**In one sentence:** keep tools behind Gateway, let semantic search load only the tools a turn needs, narrow a Harness with allowedTools, and count the calls these add.

An agent with many tools carries large schemas even when most tools are irrelevant to a turn. AgentCore Gateway can expose governed tools and semantic search can discover the relevant ones on demand. The managed Harness configures model, prompt, tools, memory and execution controls while running the agent loop. Both can help reduce tool/context sprawl, but they add their own calls, usage and authorization boundaries.

## 2. The technique

**At a glance.** Gateway is where tools live; Harness is a managed agent loop. Both decide how many tool tokens reach the model. Each row links to the details below. The labels in the headings say which product a technique applies to ([key](../../reference/glossary.md#tags-used-in-the-lessons)).

| Topic | What to remember | What to do |
|---|---|---|
| [Semantic tool search](#gateway-semantic-tool-search) | The `x_amz_bedrock_agentcore_search` tool returns matching tool definitions; it runs nothing. It must be enabled when the gateway is created. | Use it when the catalog is large; validate the tool it picks. |
| [`allowedTools`](#harness-allowedtools) | Omitting it, or `["*"]`, enables the built-in set (shell and file tools), about 3,000 input tokens per request by AWS's estimate. | List the exact tools the agent needs. |
| [Truncation and `retrieve_context`](#harness-truncation-and-retrieve-context) | Strategies: `sliding_window`, `summarization`, `none`. `retrieve_context` moves tool results over about 1,500 tokens out of context and leaves a preview. | Pick a strategy from a measured quality test; allow `retrieve_context` for large results. |
| [Memory and caching](#harness-memory-and-prompt-caching) | Managed memory can be on by default and is billed. Caching lowers the price of repeated tokens but keeps them in context. | Turn memory off if unused; do not treat caching as memory. |
| [Recommendations](#recommendations-and-evaluations) | Model-generated changes to prompts and tool descriptions. | Treat them as candidates: version, evaluate, then promote. See the [optimization loop](../agentcore-optimization/01-optimization-loop.md). |


### <a id="gateway-semantic-tool-search"></a>Lesson 1 — Gateway semantic tool search [AC-Runtime] [Any]

Enable semantic search for a Gateway and query the `x_amz_bedrock_agentcore_search` tool with a natural-language request. It returns relevant tool definitions for subsequent selection; it does not itself execute the selected business action. Gateway is an MCP-compatible endpoint with authentication and governed target connections. Semantic search must be enabled when the gateway is created, and it is available only in the Regions listed on the AWS page (18 at the time of fetch, including us-east-1, us-west-2 and eu-west-1). The request needs the gateway's authorization header and an `MCP-Protocol-Version` your gateway supports. AWS [Gateway search guide](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-using-mcp-semantic-search.html), fetched 2026-12-13. The [Gateway guide](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway.html) was not re-fetched in this revision.

**Measure:** count search/invocation calls, returned tool-schema tokens, tool-selection accuracy, latency and Gateway operations.
**Trade-off:** Search adds a call and can return a poor match; validate the returned tool, arguments and authorization.

**Illustrative MCP request—not executed.** It follows the shape on AWS's search page (JSON-RPC over HTTP POST to the gateway's `/mcp` endpoint, with `Authorization` and `MCP-Protocol-Version` headers). It requires a configured Gateway; no Gateway client or AWS request is made here.

```json
{
  "jsonrpc": "2.0",
  "id": "{{request_name}}",
  "method": "tools/call",
  "params": {
    "name": "x_amz_bedrock_agentcore_search",
    "arguments": {"query": "{{current_task_and_needed_capability}}"}
  }
}
```

### <a id="harness-allowedtools"></a>Lesson 2 — Harness `allowedTools` and least privilege [AC-Runtime]

Harness `allowedTools` selects which configured/built-in tools the agent can use in an invocation. Prefer explicit selectors to a wildcard. When `allowedTools` is omitted or set to `["*"]`, the Harness uses the current recommended built-in set, which includes `shell` and the `read`, `write` and `edit` filesystem tools, and AWS says that set can gain tools over time. Selectors look like `shell`, `@builtin/read`, `@my-gateway` (all tools of one Gateway) or `@my-gateway/orders___Start*` (a glob); each entry is 1 to 64 characters. AWS documents that the recommended built-in tool set adds **approximately 3,000 input tokens per model request**; this is a service-doc estimate that varies by model, not a local measurement (open question Q11). Tool definitions consume input even when not called. For supported Bedrock models using `converse_stream`, the Harness includes the system prompt, tool definitions and history in prompt caching automatically, which lowers the price of repeating those tokens but does not remove them from context. (AWS [Harness tools](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-tools.html), fetched 2026-12-13.)

**Measure:** record tool-definition tokens before/after, discovery overhead and tool-selection quality.
**Trade-off:** Over-restricting can prevent task completion; over-broad tool access increases context and potential impact. `allowedTools` controls LLM tool selection during `InvokeHarness`, not direct command APIs/IAM.

### <a id="harness-truncation-and-retrieve-context"></a>Lesson 3 — Harness truncation and `retrieve_context` [AC-Runtime]

Harness truncation supports `sliding_window`, `summarization` or `none`. The built-in `retrieve_context` selector moves each tool result larger than **approximately 1,500 tokens** out of active context and leaves a preview; the agent can retrieve the full result later. It only applies when `retrieve_context` is permitted in `allowedTools`. The threshold is a documented approximate value, not a measured value for every model or result. (AWS [Harness tools](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-tools.html), fetched 2026-12-13. The truncation strategies come from the [Harness operations page](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-operations.html), not re-fetched in this revision.)

**Measure:** count prompt tokens after truncation, full-result retrieval calls, preview usefulness and answer correctness.
**Trade-off:** A preview may omit a needed value; retrieval adds a tool operation. Summarization can lose details and use model tokens.

### <a id="harness-memory-and-prompt-caching"></a>Lesson 4 — Harness memory and prompt caching [AC-Runtime] [AC-Memory] [Bedrock]

Harness managed memory persists raw short-term session events and can extract long-term records. Managed Memory can be enabled by default for a new Harness; disable it when unused and understand the standard Memory charges. Prompt caching may reduce repeated eligible input processing, but does not replace Harness memory or conversation persistence. See [Harness Memory](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-memory.html) (not re-fetched in this revision).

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

**Where this template sits in the full request:** the YAML is a planning template for Harness configuration and not prompt text. Tool selection, memory mode, truncation and limits are settings that wrap the agent loop, while the system prompt is a separate field of the same configuration. The page labels it illustrative, so replace it with the current Harness schema.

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
    # list_tools_sync() is paginated; AWS's example loops on pagination_token.
    # Loading every tool defeats the purpose of search, so keep only the search tool.
    all_tools = gateway_client.list_tools_sync()
    search_only = [t for t in all_tools if t.tool_name == "x_amz_bedrock_agentcore_search"]
    agent = Agent(
        system_prompt="Search for the tool you need, then use it.",
        tools=search_only,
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
# Keep only the search tool, as AWS's own example does, so the model does not
# receive every tool schema on every call.
search_only = [t for t in tools if t.name == "x_amz_bedrock_agentcore_search"]
agent = create_agent(model, tools=search_only, system_prompt=stable_prompt)
```

These MCP integration examples are schematic. After the search returns tool definitions, your application still has to make the selected tools callable, which these fragments do not show. Verify the current framework adapter and gateway protocol version. Do not embed credentials in source code; no live Gateway was contacted.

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

1. Your Harness has `allowedTools` omitted. A security reviewer asks what the agent can do. What is the answer, and what do you write instead?
2. You attach a Gateway with 200 tools and load every tool schema into the agent. Search is enabled, but token use is unchanged. Why, and what do you change?
3. A tool returns a 6,000-token JSON result and the agent only needs one field. Which built-in selector helps, and what must you keep in `allowedTools` for it to work?
4. A teammate says `allowedTools` removes `shell`, so nobody can run commands. Is that enough?

<details><summary>Answers</summary>

1. Omitting it means the current recommended built-in set, including `shell` and the `read`, `write` and `edit` filesystem tools, and the set can grow. Write an explicit list such as `["read", "@orders-gateway/orders___Get*"]`.
2. Search only saves tokens if the model sees the search tool instead of all schemas. Load only `x_amz_bedrock_agentcore_search` and let the search results supply the other definitions.
3. `retrieve_context`, which replaces results over about 1,500 tokens with a preview and lets the agent fetch the full result. It must be permitted in `allowedTools`.
4. No. `allowedTools` only scopes the model's tool selection in `InvokeHarness`. `InvokeAgentRuntimeCommand` is a separate API with its own IAM action, so withhold `bedrock-agentcore:InvokeAgentRuntimeCommand` where direct commands must not run.

</details>

## 10. Sources

- [Gateway semantic tool search](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-using-mcp-semantic-search.html) — fetched 2026-12-13 (confirmed: `x_amz_bedrock_agentcore_search`, enable at creation, Region list, request shape).
- [Harness tools and `allowedTools`](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-tools.html) — fetched 2026-12-13 (confirmed: wildcard behavior, selectors, about 3,000 and 1,500 token figures, automatic caching, `InvokeAgentRuntimeCommand`).
- [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/) — fetched earlier on 2026-12-13.
- [AgentCore Gateway](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway.html), [Harness overview](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness.html), [Harness models](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-models.html), [Harness memory](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-memory.html) and [Harness operations](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-operations.html) — not re-fetched in this revision.
- [Repository open questions](../../reference/open-questions.md#not-verified-in-research).


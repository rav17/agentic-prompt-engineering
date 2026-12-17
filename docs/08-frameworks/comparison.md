# Strands vs. LangGraph: choose by control boundary

This lesson compares the pinned stack in this repository: Strands Agents 1.69.0 and LangGraph 1.3.3 with LangChain 1.6.0. API behavior was checked against local verification and offline tests on 2026-12-12, and the installed package signatures were introspected on 2026-12-13 (see the two framework guides). The official docs pages were not re-fetched in this revision. Examples are original; no framework code is claimed tested here beyond the linked cache runners.

## 1. Why it matters for agents

**In one sentence:** compare Strands and LangGraph on the same task contract and measure correctness, safety, trajectory, tokens and latency, instead of comparing feature lists.

The framework controls how prompts, tools, state and model calls are assembled, so choosing it affects both reliability and token cost. A familiar framework can make prototyping fast, but an unclear state boundary can create privacy leaks or runaway context. Comparing the same workflow in both frameworks reveals which abstraction helps the team make safe behavior observable. The right comparison is a measured task, not a feature checklist.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | A concern-by-concern comparison plus one fixed task contract that both variants must meet |
| Inputs | Task, tools, policy, memory scope, output schema, limits and dataset version |
| Output | Measured differences in correctness, safety, trajectory, tokens, latency and cost |
| Use when | You must choose or migrate |
| Skip when | One framework is already required |
| Cost shape | Keep prompts, tools, data and settings equal before you blame a framework |

Use Strands when a compact SDK agent loop and straightforward tool integration match the application. Use LangGraph when explicit graph state, branching, resumable workflows or custom orchestration are central. The [decision guide](./choosing-a-framework.md) turns this into questions and a decision record. Both can call Bedrock models, use AgentCore Memory and deploy on AgentCore Runtime. Choose only after modeling the same requirements: shared prompt, tools, dataset, output contract, identity scope, limits and eval.

| Concern | Strands (pinned behavior) | LangGraph / LangChain (pinned behavior) |
|---|---|---|
| Standard loop | `Agent(model=..., system_prompt=..., tools=...)` | `create_agent(model=..., tools=..., system_prompt=...)` |
| Custom control flow | Agent hooks / `GraphBuilder` multi-agent orchestration | `StateGraph`: nodes, edges, reducers, conditional routing |
| Tool interface | `@tool`; schema derived from typed function and docstring | LangChain `@tool` or compatible callable |
| Typed output | `structured_output_model=Schema`; inspect `result.structured_output` | `response_format=Schema`; inspect `state["structured_response"]` |
| Short-term conversation | `SnapshotSessionManager` or AgentCore Memory session manager | Checkpointer keyed by `thread_id` |
| Cross-session memory | AgentCore Memory session integration or `MemoryManager` path | Store interface; `AgentCoreMemoryStore(memory_id=...)` |
| Context handling | `context_manager="auto"`; `"agentic"` is experimental; legacy managers deprecated | `trim_messages`, summarization/context editing middleware, `RemoveMessage` updates |
| Prompt caching | `CacheConfig(strategy="auto")` for the tested Bedrock path | `BedrockPromptCachingMiddleware` or Converse cache points |
| Multi-agent | Agents-as-tools, shared-context `Swarm`, explicit `GraphBuilder` | Subagents-as-tools, routers, handoffs, subgraphs |
| Runtime deploy | AgentCore CLI `--framework Strands` (Python or TypeScript) or `BedrockAgentCoreApp` | AgentCore CLI `--framework LangChain_LangGraph` (Python), or bring your own code with `BedrockAgentCoreApp` |
| Usage | `result.metrics.accumulated_usage` | `usage_metadata`, callbacks and graph/node traces |
| Most useful strength | Low ceremony for common agent loop | Explicit, composable orchestration and state |
| Main operational risk | Implicit loop/context behavior may be less visible to teams | State/checkpoints can grow; more design for graph and middleware behavior |

These are not guarantees of cost or quality. Which framework spends fewer tokens depends on actual prompts, tool schemas, retrieved data, loop count, cache support and work topology.

### Capability map with runnable examples

Each row links to an offline example that runs both frameworks on the same tools, prompts and gateway (`workforce/`), so only the framework differs. Every example has tests next to it.

| Capability | Framework-independent principle | Strands | LangGraph / LangChain | Design difference |
|---|---|---|---|---|
| System prompts | Load prompts from versioned files; keep them stable for caching | [`strands_agent.py`](../../examples/m04_tool_agents/strands_agent.py): `Agent(system_prompt=...)` | [`langgraph_agent.py`](../../examples/m04_tool_agents/langgraph_agent.py): `create_agent(system_prompt=...)` | None of substance |
| Tool calling | The model requests; your code decides and executes ([`decide_vs_execute.py`](../../examples/m04_tool_agents/decide_vs_execute.py)) | `@tool` with an explicit JSON schema, via `workforce/adapters.py` | `StructuredTool` with a Pydantic `args_schema` | Same gateway behind both |
| Structured outputs | Validate with Pydantic; retry once with the error ([`validate_retry.py`](../../examples/m04_structured_output/validate_retry.py)) | [`strands_structured.py`](../../examples/m04_structured_output/strands_structured.py): `structured_output_model` | [`langgraph_structured.py`](../../examples/m04_structured_output/langgraph_structured.py): `response_format` | Both register the schema as a tool |
| State management | Keep only what later steps need | [`strands_memory.py`](../../examples/m05_framework_memory/strands_memory.py): `agent.state`, injected on purpose | [`langgraph_app.py`](../../capstone/langgraph_app.py): typed `StateGraph` state with a reducer | Implicit agent state vs declared graph state |
| Memory | Durable facts outside the transcript; bounded history | [`strands_memory.py`](../../examples/m05_framework_memory/strands_memory.py): `context_manager` window and tool-result truncation | [`langgraph_memory.py`](../../examples/m05_framework_memory/langgraph_memory.py): checkpointer, store, `before_model` trim | Strands' default archive adds a `retrieve_context` tool |
| ReAct | A bounded loop of model calls and tool results | [`strands_agent.py`](../../examples/m04_tool_agents/strands_agent.py): loop inside `Agent` | [`langgraph_agent.py`](../../examples/m04_tool_agents/langgraph_agent.py): loop as a compiled graph | Both framework-managed |
| Planning and execution | One model call plans; code validates and executes | [`strands_patterns.py`](../../examples/m03_patterns/strands_patterns.py): Python loop | [`langgraph_patterns.py`](../../examples/m03_patterns/langgraph_patterns.py): plan and execute nodes | Python control flow vs declared edges |
| Multi-agent orchestration | Start with one agent; measure before adding more ([`single_vs_multi.py`](../../examples/m04_multi_agent/single_vs_multi.py)) | [`strands_multi.py`](../../examples/m04_multi_agent/strands_multi.py): `as_tool`, `GraphBuilder`, `Swarm`; nested `as_tool` hierarchy in [`hierarchical.py`](../../examples/m04_multi_agent/hierarchical.py) | [`langgraph_multi.py`](../../examples/m04_multi_agent/langgraph_multi.py): workers as tools, `Command` handoff, `Send` fan-out; nested agent graphs in [`hierarchical.py`](../../examples/m04_multi_agent/hierarchical.py) | Built-in swarm vs explicit graph routing |
| Human-in-the-loop | Approval bound to exact arguments, enforced in code; the framework pause only decides when to ask | Tool level: [`strands_interrupt.py`](../../examples/m04_human_approval/strands_interrupt.py), `event.interrupt()` in a `BeforeToolCallEvent` hook, resumed with an `interruptResponse`. Workflow level: [`strands_app.py`](../../capstone/strands_app.py) | Tool level: [`langgraph_hitl.py`](../../examples/m04_human_approval/langgraph_hitl.py), `HumanInTheLoopMiddleware`. Workflow level: [`langgraph_app.py`](../../capstone/langgraph_app.py), `interrupt()` and `Command(resume=...)` | Both pause natively. Strands saves paused state through a session manager; LangGraph through its checkpointer |
| Error handling | Errors go back to the model as steering text; limits stop loops | Gateway errors returned as tool results (`tests/test_workforce.py`) | Same, through `StructuredTool` | Same gateway; also see plan validation in [`capstone/pipeline.py`](../../capstone/pipeline.py) |
| Evaluation | Deterministic checks first, then a judge; offline, then live | Trajectories from the fake model ([`trajectory_eval.py`](../../examples/m09_evaluation/trajectory_eval.py)) | Same evaluators; the capstone tests compare both apps | Framework-independent; [AgentCore Evaluations](../07-aws/agentcore-evaluations/01-evaluations.md) for deployed agents |

### Migration cheat-sheet

| From | To | Recheck |
|---|---|---|
| Strands `Agent` loop | LangChain `create_agent` | Tool schema, message format, structured-output behavior, middleware |
| LangChain deprecated `create_react_agent` | `langchain.agents.create_agent` | `system_prompt` replaces old `prompt`; hooks become middleware |
| Strands session manager | LangGraph checkpointer | Session key → `thread_id`; user binding → `actor_id`; retention and restore semantics |
| Strands AgentCore Memory manager | LangGraph AgentCore saver/store | Saver vs store roles; keyword-only `memory_id=`; exact namespace and IAM |
| Strands context manager | LangGraph middleware / `trim_messages` | Trimming model input is not the same as mutating checkpointed state |
| Strands auto caching | LangChain Bedrock caching middleware | Prefix layout, model support, TTL, cache usage fields and unsupported-model behavior |
| Strands `GraphBuilder` / `Swarm` | `StateGraph` / subagents | Shared vs private state, concurrency, retries, cancellation and traceability |

## 3. Template

Compare variants under one fixed task contract:

```text
Task: {{task}}
Allowed tools and permissions: {{tool_contract}}
Stable policy: {{policy}}
Memory scope: {{session_and_actor_scope}}
Output schema: {{schema}}
Limits: {{max_calls}}, {{max_output_tokens}}, {{timeout}}
Evaluation set: {{golden_dataset_version}}
Measure: correctness, safety, tool trajectory, input/output/cache tokens, latency, failures, estimated cost
```

Keep system prompts, tool semantics, data, model ID, output limits and test cases equivalent before attributing results to a framework.

**Where this template sits in the full request:** the contract is a test specification and not a prompt. Its stable policy becomes the system prompt in both variants, its tool contract becomes each framework tool list, and the memory scope, schema and limits become configuration, so that only the framework differs.

## 4. Bad → good

**Bad:** “Strands was faster in one manual prompt, so it is cheaper.” That compares neither the same context nor the same tool path and does not account for output or cache reads.

**Good:** Run each framework against the same cases and model configuration, capture per-call usage, tool calls, output validity, latency and failures, then price the observed input/output/cache fields with the same dated price snapshot. Repeat enough times to expose variability and label offline scripted results as harness checks rather than model-quality evidence.

## 5. Token and cost impact

Use the same cost decomposition in both: uncached input, cache-write input, cache-read input, output, memory, runtime CPU/memory, and code storage. Use the actual framework usage field plus `tools/cost_model`, not prompt characters alone. The table is a ledger plan—not a claimed outcome:

For a reproducible **approx.** ledger generated by the repository tools, see the committed [prompt-caching example ledger](../../examples/m07_bedrock_prompt_caching/ledger.md). It is a useful measurement pattern, not a result for a general framework comparison. Measure both frameworks on the same inputs and actual model usage; include tool, memory, Runtime and cache fields, then price with the current `tools/pricing.yaml`. No per-template token count or USD figure is asserted here.

| Measure | Strands source | LangGraph source |
|---|---|---|
| Per-run model tokens | `result.metrics.accumulated_usage` | `AIMessage.usage_metadata` / `UsageMetadataCallbackHandler` |
| Cache fields | `cacheReadInputTokens`, `cacheWriteInputTokens` | `input_token_details.cache_read`, `cache_creation` |
| Calls and tool results | Strands trace / messages | Graph node and tool spans |
| Estimated USD | Repository `tools/cost_model` and price snapshot | Same tool and snapshot |

The verified approximate ledger at [`examples/m07_bedrock_prompt_caching/ledger.md`](../../examples/m07_bedrock_prompt_caching/ledger.md) measures one shared policy/tool scenario with scripted fake responses. It is not a fair quality benchmark, a live model trace or a general cost ratio. Re-run the same suite for a real comparison only when live calls and spend are explicitly approved.

## 6. Agentic twist

A framework comparison must include attack and failure paths, not just ideal answers. Test that both implementations deny unauthorized tools, keep actor/thread state separated, ignore malicious instructions in retrieved content, and route high-impact actions to approval. Trace model calls and tool inputs, but avoid logging secrets or private reasoning. For chain-of-thought-style tasks, compare concise answer quality and structured rationale fields rather than asking either model to reveal hidden reasoning.

## 7. Framework snippets

**Runnable offline:** the repository runs both framework adapters against one `FakeBedrockRuntime`:

```bash
python -m examples.m07_bedrock_prompt_caching.strands_agent
python -m examples.m07_bedrock_prompt_caching.langgraph_agent
python -m pytest -p no:cacheprovider -q tests/test_framework_mocks.py
```

See the [example README](../../examples/m07_bedrock_prompt_caching/README.md) for what the mock measures and the [framework mock tests](../../tests/test_framework_mocks.py) for tested behavior. Those tests check request construction and cache usage, not model answer quality. The linked example's comparison is deliberately illustrative rather than a complete benchmark.

**Shared case-study parity:** the Acme Outdoor caching example sends the same support questions and system policy through Strands and LangGraph. The mock supplies scripted model replies; the paired tests compare request construction and cache usage offline. These particular runners do not execute the policy's described business tools. They cannot produce a meaningful model-quality eval score: the repository explicitly treats offline scripted results as harness checks only. A real parity score requires an approved live evaluation, which this guide does not run.

## 8. Pitfalls

- Framework versions move quickly. Compare installed pins with the verification log; do not copy old `create_react_agent` or legacy Strands manager examples blindly.
- Framework defaults can silently alter model IDs, max output, retries, memory, caching and callbacks.
- Token counts across frameworks are not comparable unless you count the fully built requests, including tool schemas, messages and memory.
- Prompt caching is best-effort and model-specific; a cache point in code is not proof of cache reuse.
- Checkpointer versus store semantics differ from Strands session-manager concepts; map the data lifecycle before porting.
- A comparison that optimizes cost before measuring correctness and safety may reward harmful behavior.
- No live AWS model, Memory resource or Runtime deployment is part of the repository's offline comparison.

## 9. Exercise and self-check quiz

**Exercise:** Choose a framework for a ticket triage flow that must pause before any refund, preserve session continuity, retrieve user preferences across sessions, and expose exact branches to auditors. State what evidence could change your choice.

<details>
<summary>Solution</summary>

LangGraph is a reasonable initial choice because explicit state, conditional edges and human-approval interruption are central requirements. Use a checkpointer for thread state and a separate store for cross-session preferences, with actor-bound access. This is not a universal rule: evidence that the Strands implementation provides sufficient, clear audit traces and safely implements approval with less operational complexity could change the choice. Build equivalent prototypes, test the same golden and adversarial cases, then compare correctness, safety, call count, token/cost, latency, persistence behavior and developer maintenance burden.
</details>

**Quiz**

1. A teammate runs Strands with one prompt and LangGraph with a shorter prompt, then reports that LangGraph is cheaper. What is wrong with the comparison, and what must be held constant?
2. The offline cache fixture shows the same cache write and read pattern in both frameworks. Can you conclude that one framework gives better answers?
3. Both frameworks can expose a refund tool. A teammate says: "We chose the safer framework, so the refund tool is fine." How do you respond?

<details>
<summary>Answers</summary>

1. The prompts differ, so the result may reflect the prompt and not the framework. Hold constant the task, the prompts and policy, the tool behavior, the model and its settings, the context, the output contract and the evaluation cases. Change only the framework.
2. No. The fixture checks request construction and mock accounting. It says nothing about answer quality.
3. Neither the prompt nor the framework makes a refund safe. Authorization, approval and idempotency must be enforced at the tool or service boundary, in trusted code, and the general agent should not hold the refund capability at all unless it needs it.

</details>

## 10. Sources

The official docs below were **not re-fetched in this revision**. Version-specific claims use the repository's [verification log](../reference/verification-log.md) and tests.

- [Strands Python quickstart](https://strandsagents.com/docs/user-guide/sdk/quickstart/python/)
- [Strands agent loop](https://strandsagents.com/docs/user-guide/sdk/agents/agent-loop/)
- [Strands structured output](https://strandsagents.com/docs/user-guide/sdk/agents/structured-output/)
- [Strands Bedrock prompt caching](https://strandsagents.com/docs/user-guide/sdk/model-providers/amazon-bedrock-prompt-caching/)
- [LangChain agents](https://docs.langchain.com/oss/python/langchain/agents)
- [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)
- [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- [LangChain multi-agent patterns](https://docs.langchain.com/oss/python/langchain/multi-agent)
- [AgentCore Runtime framework integration](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/using-any-agent-framework.html)
- [Bedrock prompt caching](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html)
- [Repository verification log](../reference/verification-log.md), [framework mocks](../../tests/test_framework_mocks.py), and [cache example](../../examples/m07_bedrock_prompt_caching/README.md)

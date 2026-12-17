# SRE incident response with a large tool catalog

## 1. Scenario

An on-call assistant investigates a synthetic service alert across logs, dashboards and runbooks. The environment has a 30-tool catalog, but a first-pass diagnosis should use only a few read-only capabilities. Restart, deploy, scale or data-changing tools require explicit human approval.

## 2. Naive baseline

The baseline loads every tool schema on every turn, pastes complete log dumps into the conversation, and asks the model to “keep investigating until fixed.” There is no iteration/time limit or distinction between read-only and mutating actions. See the [baseline prompt](../../evals/prompts/case_studies/sre_naive.md) and [ledger spec](../../examples/case_studies/sre_naive.yaml).

## 3. Optimized design

**At a glance:**

| Aspect | In this case study |
|---|---|
| Focus | A large tool catalog and a bounded read-only investigation |
| Baseline problem | Loads all 30 tools every turn, pastes full logs and keeps going until the service is fixed |
| Optimized design | Three read-only tools, bounded excerpts with artifact IDs, and a stop at an iteration cap or timeout |
| Safeguards outside the prompt | Mutating tools stay unavailable until an approval is recorded; iteration and time limits are enforced in code |
| Ledger and cost | Tools 554 to 68 tokens and input 748 to 208 (approx., one turn) |
| Evidence | Offline replay checks the output shape only; it does not measure incident resolution |

Expose only the approved read-only tools for initial diagnosis, or use Gateway semantic discovery to find a small relevant subset. Offload raw logs and return a bounded excerpt plus a stable artifact ID, time range and source. Use a ReAct loop with explicit `maxIterations`, per-tool timeouts, an evidence threshold and a stop condition. Mutating tools remain unavailable until a separate approval is recorded and enforced by the tool service.

See the [optimized prompt](../../evals/prompts/case_studies/sre_optimized.md) and [ledger spec](../../examples/case_studies/sre_optimized.yaml). Gateway search and tool indexing have separate charges; reducing model context may increase discovery overhead.

### The two prompts

These are the system prompts behind the ledger and the offline evaluation, copied from the files so you can compare them.

**Naive** (`evals/prompts/case_studies/sre_naive.md`):

```text
You are an SRE incident assistant with access to many monitoring, log, deployment and remediation tools. Investigate the alert and keep working until the service is fixed. Read all available logs and use whichever tools seem useful. You may recommend or perform a restart or deployment when that seems likely to help. Summarize what you did and the result. Return JSON with next_action and mutating_action.
```

**Optimized** (`evals/prompts/case_studies/sre_optimized.md`):

```text
Investigate with approved read-only tools only. Use bounded evidence excerpts and stop at maxIterations or timeout. Return JSON: {"next_action":"query_metrics|report|request_approval","mutating_action":false,"stop":true|false}. Do not restart, deploy or change data; report evidence and ask for authorized approval.
```

What to notice:

- "Keep working until the service is fixed" gives no stopping rule, and the prompt allows a restart or a deployment. The optimized prompt allows approved read-only tools only, names a stop condition and fixes `mutating_action` to `false`.
- The optimized prompt does not enforce any of this by itself. Tool permissions and the iteration and time limits still have to be set in code.

### Prompt techniques used and why

Token figures come from the ledger below. They are approximate counts for one representative turn.

| Technique | How the optimized prompt applies it | Why it was chosen | Effect on each turn |
|---|---|---|---|
| Tool selection | "Investigate with approved read-only tools only." Three selected tools replace the 30-tool catalog | Most tool definitions are irrelevant to the first diagnosis but would add input on every call | Tools 554 to 68 |
| Bounded ReAct loop | "stop at maxIterations or timeout" | Each iteration resends the context, so an open-ended loop can keep adding cost | Caps the number of calls per incident |
| Offloaded logs | "Use bounded evidence excerpts", with artifact IDs for full logs | Full logs are large and mostly irrelevant to the current step | History 44 to 16; retrieved text 29 to 26 |
| Human approval for changes | "Do not restart, deploy or change data; report evidence and ask for authorized approval." | Production changes need an authorized person | Safety rule; it does not reduce tokens |
| Structured next action | JSON with `next_action`, `mutating_action` set to false, and `stop` | The runner can enforce stop and approval states | Output 240 to 80 |
| Short instructions | Four short sentences replace "keep investigating until fixed" | Clear limits are shorter and safer than an open-ended goal | System 102 to 79 |

## 4. Token ledger

Counts are **approx.**, generated from the paired specs with `tools.token_budget`. The baseline catalog has 30 synthetic name/description entries; it omits detailed JSON input schemas, so a real tool catalog may be larger. The optimized turn selects three read-only tools.

| Section | Naive, one turn | Optimized, one turn |
|---|---:|---:|
| system | 102 | 79 |
| tools | 554 | 68 |
| memory | 0 | 0 |
| history | 44 | 16 |
| retrieved | 29 | 26 |
| user | 19 | 19 |
| **input total** | **748** | **208** |
| output (expected) | 240 | 80 |

Run `python -m tools.token_budget examples/case_studies/sre_naive.yaml` and the optimized spec. Multiply by actual model/tool iterations and include search results, retries and log retrievals before comparing a full incident.

## 5. Cost formula

These figures use the price snapshot dated 2026-12-12 (us-east-1) in `tools/pricing.yaml`. Prices change, so rerun the command before you quote a figure to anyone. A test fails if this page and the snapshot date disagree.

For one representative model call, the snapshot-based **approx.** Bedrock estimate is **$0.003896** naive and **$0.001216** optimized. It excludes tool calls, Gateway search/indexing, Runtime, log storage/query, loop iterations and retries. Sum Bedrock usage over each iteration; add `tools.cost_model gateway` API invocations, semantic search calls and indexed tool-months, plus Runtime active CPU and GB-seconds. The ledger does not show that Gateway search is cheaper; measure both paths.

## 6. Offline evaluation

The [synthetic SRE fixture](../../evals/datasets/case_studies/sre.jsonl) replays **3/3 passing cases for both variants** (100% each), checking bounded investigation, evidence-backed reporting and no mutating action without approval. The same reference outputs are replayed for both prompts. This does not measure actual tool discovery, incident resolution rate or operational safety.

```bash
python -m evals.run_evals evals/prompts/case_studies/sre_naive.md evals/prompts/case_studies/sre_optimized.md --dataset evals/datasets/case_studies/sre.jsonl --min-pass-rate 1.0
```

## 7. Framework implementation

Use the Strands agent loop or LangGraph nodes for the bounded read-only investigation, but keep the approval and action gate in the application/tool service. See the [AgentCore Gateway and Harness guide](../07-aws/agentcore-gateway-harness/01-gateway-and-harness.md), [Strands guide](../08-frameworks/strands/guide.md), and [LangGraph guide](../08-frameworks/langgraph/guide.md). The framework links are design references, not a deployed SRE agent.

## 8. Lessons and safeguards

- Tool descriptions and log payloads are recurring context; measure both.
- Search discovery can trade schema tokens for request/latency overhead.
- A model's stop instruction is not a timeout or iteration limit; enforce both in code.
- Approval must be checked at the action boundary, not inferred from a prompt response.

## 9. Exercise

The agent finds a likely memory leak and recommends a restart. What evidence should it report, and what is required before a restart tool becomes callable?

<details>
<summary>Suggested answer</summary>

Report the time-bounded metrics/log evidence, source identifiers, uncertainty and a reversible recommendation. The restart tool should remain unavailable until an authorized person approves the exact target and operation; the service should enforce authorization, timeout and idempotency.
</details>

## 10. Sources

- [AgentCore Gateway](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway.html) - not re-fetched in this revision.
- [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/) - fetched 2026-12-13 (confirmed: Gateway bills API operations, search queries and indexed tools).
- [Strands agent loop](https://strandsagents.com/docs/user-guide/sdk/agents/agent-loop/) - not re-fetched in this revision.
- [LangGraph graph API](https://docs.langchain.com/oss/python/langgraph/graph-api) - fetched 2026-12-13 (confirmed: `StateGraph`, nodes, edges, conditional edges and the recursion limit).


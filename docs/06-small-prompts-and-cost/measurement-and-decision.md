# Measure, decide, and protect quality

## 1. Why it matters for agents

**In one sentence:** freeze a baseline, change one thing, measure every section and the full usage, and accept a smaller prompt only when the quality checks still pass.

The smallest prompt that still completes the task safely is usually a better target than the smallest possible prompt. Agent changes can shift cost into retrieval, summaries, tool calls or idle runtime. A repeatable baseline and task-level quality checks distinguish real improvements from a shorter but less capable interaction. This page provides a measurement protocol and worksheet without inventing token savings or prices.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | A measurement protocol and a baseline-versus-candidate worksheet |
| Inputs | A frozen baseline, a task dataset and per-section token counts |
| Output | A side-by-side record of tokens, usage, quality and the decision |
| Use when | You want to prove that a change helped |
| Skip when | The change is a throwaway experiment you will not ship |
| Cost shape | Offline counts are approx.; real counts need the CountTokens API where it is supported |

### Measurement protocol

1. **Freeze the baseline:** record prompt version, model alias, Region, inference parameters, tools, memory settings and task dataset.
2. **Measure each section:** system, tools, memory, history, retrieved data, user and expected output. Use `tools/token_budget.py`; offline counts are **approx.**. For eligible AWS requests, CountTokens is free but requires the `bedrock:CountTokens` permission and model support. Some Claude models, including those offered only through cross-Region inference on `bedrock-runtime`, do not support it there. AWS documents a `count_tokens` call on the `bedrock-mantle` endpoint for those models, and the AWS SDKs do not expose a method for it ([AWS CountTokens](https://docs.aws.amazon.com/bedrock/latest/userguide/count-tokens.html), fetched 2026-12-13).
3. **Observe full usage:** capture input, output, cache reads/writes, model calls, tool calls, memory events/retrievals and Runtime active CPU/memory.
4. **Compare one change at a time:** run baseline and candidate over identical cases with the same model and settings.
5. **Protect quality:** compare task correctness, required fields, safety/authorization, tool choice, grounded evidence, refusal behavior, truncation and human corrections.
6. **Calculate end-to-end impact:** run observed usage through `tools/cost_model.py` and the committed price snapshot; include extra model/retrieval calls and cache writes. Do not convert approximate characters into a billing claim.
7. **Keep, revert or investigate:** retain the change only when the quality guard passes and the total observed effect meets the product goal.

### When NOT to shrink

- Accuracy cliffs: token reduction removes a fact, constraint, evidence passage or needed example.
- Safety/authorization: a shortened policy no longer blocks an unsafe action.
- Cache-breaking edits: dynamic data is moved into a stable prefix and forces new writes.
- Summary loss: the agent forgets an entity, decision, source or open question.
- Over-pruned tools: a necessary tool is hidden or loses a safety-relevant description.
- Retrieval miss: fewer passages improve token count but omit answer support.
- Model downgrade: routing increases retries or error severity.
- Runtime timeout: lifecycle limits interrupt otherwise valid work.

### Decision tree: “My agent’s bill is high; where do I look first?”

```mermaid
flowchart TD
    A[Start: inspect per-task usage and billing] --> B{Which component dominates?}
    B -->|Unknown| C[Instrument model, tools, memory, Runtime]
    C --> B
    B -->|Repeated stable input| D[Measure cache read/write buckets and eligibility]
    D --> E[Check prefix stability, model minimum and TTL]
    B -->|Tool schemas/results or history| F[Measure tools, history and retrieved sections]
    F --> G[Trim, retrieve, offload or isolate; run quality eval]
    B -->|Model calls or tier| H[Evaluate model routing and service eligibility]
    H --> I[Compare router/retry overhead and task quality]
    B -->|Output/reasoning| J[Measure output and thinking usage]
    J --> K[Constrain format/caps only if quality remains intact]
    B -->|Memory| L[Count event bytes, reads, records, retrievals and model extraction]
    L --> M[Review batching, retention, strategy and retrieval scope]
    B -->|Runtime| N[Separate active CPU, memory and idle lifetime]
    N --> O[Tune limits; verify with billing data]
    E --> P[Re-run identical eval; keep or revert]
    G --> P
    I --> P
    K --> P
    M --> P
    O --> P
```

## 3. Template

### Token-budget worksheet

Copy this table for a baseline and candidate. Use `approx.` or `real` in every token result.

| Section / usage | Baseline | Candidate | How to measure |
|---|---:|---:|---|
| System prompt |  |  | `tools/token_budget.py` section count |
| Tool definitions |  |  | Count full request tool specs |
| Memory context |  |  | Count retrieved records in model input |
| Conversation history |  |  | Count model-visible retained turns |
| Retrieved documents/tool results |  |  | Count passages/previews and retrieval calls |
| User input |  |  | Count actual request |
| Output |  |  | Record response usage, not only cap |
| Cache writes / reads |  |  | Read provider usage counters |
| Model/tool/retrieval calls |  |  | Trace calls and retries |
| Memory events/bytes/read |  |  | Record event batch sizes and reads |
| Runtime active CPU / memory time |  |  | Runtime telemetry + billed report |
| Eval quality / safety |  |  | Same golden set and acceptance criteria |

### Cost-model worksheet

Use the repository's calculator and pricing snapshot instead of putting rates in a lesson:

```text
Bedrock usage → python -m tools.cost_model bedrock
Memory events/records/retrievals → python -m tools.cost_model memory
Runtime active CPU seconds + memory segments → python -m tools.cost_model runtime
Gateway operation/search usage → python -m tools.cost_model gateway --help
```

The component formulas and CLI options are documented in [`tools/README.md`](../../tools/README.md). The cost model uses per-token Bedrock input/output/cache rates, AgentCore Memory event/record/retrieval rates, Runtime CPU/memory time and Gateway operations from [`tools/pricing.yaml`](../../tools/pricing.yaml). This snapshot is dated; refresh via the supported tool before making purchasing decisions. Estimate output is an estimate, not an invoice.

Example workload worksheet (no prices assumed):

| Component | Workload inputs to record | Tool/output |
|---|---|---|
| Bedrock | Model alias, ordinary input, output, cache reads/writes, call count | `python -m tools.cost_model bedrock` |
| AgentCore Memory | Event count/average bytes, reads, stored LTM records, retrieval count | `python -m tools.cost_model memory` |
| AgentCore Runtime | Active CPU seconds, vCPU, memory-size/time segments, pricing plan | `python -m tools.cost_model runtime` |
| Gateway | API invocations, semantic search calls, indexed tools and months | `python -m tools.cost_model gateway --help` |

No sample workload dollar total is stated here. For committed reference outputs, see the tests and price worked examples in [`docs/reference/verification-log.md`](../reference/verification-log.md#pricing-page-worked-examples-test-oracles). For a worked conversation-level and monthly estimate, with turn growth, memory, Runtime and enforced ceilings, see [From prompt size to a customer cost estimate](./customer-cost-estimate.md).

**Where this template sits in the full request:** the worksheet is a document and never goes to the model. It records numbers from tools and traces, and the baseline it freezes includes the prompt version, the model alias and the inference settings.

## 4. Bad → good

**Bad:** “We removed half the prompt, so the agent is cheaper.”

**Good:** “On the same dataset and model, measure section-level tokens, cache buckets, output, retries, retrieval/memory calls and runtime use. Confirm task quality and safety remain acceptable, then compare total cost using the dated tool snapshot.”

## 5. Token and cost impact

The repository has one committed offline prompt-caching ledger at [`examples/m07_bedrock_prompt_caching/ledger.md`](../../examples/m07_bedrock_prompt_caching/ledger.md), generated using the **approx.** local character tokenizer and fake runtime. Do not treat it as a measured result for these other techniques or for live Bedrock. Other effects remain unmeasured unless a committed tool output or live usage evidence is linked.

The tools are designed to report estimated costs from the current `pricing.yaml`; Cost Explorer/CUR is needed to validate actual billed usage. No AWS calls, resource creation or live model requests were performed for Phase 3.

## 6. Agentic twist

One user task may trigger several model/tool/memory calls. Record per-call usage and aggregate at the task/session level; report retries, route changes, cache writes and memory extraction separately. Prompt caching may reduce repeated inference processing but does not restore conversation state. Runtime wall-clock duration is not CPU consumption, and memory retention remains a separate dimension.

## 7. Framework snippets

**Snippet status:** Both fragments are illustrative and not tested verbatim; `agent` and `task` are application-provided, and no AWS calls are made. [Offline framework mock tests](../../tests/test_framework_mocks.py) assert selected fake-provider usage metadata, but do not test these aggregations; there is no corresponding runnable end-to-end cost-reporting example.

**Strands — illustrative fragment, not tested as written**

```python
result = agent(task)
usage = result.metrics.accumulated_usage
print({
    "input": usage.get("inputTokens"),
    "output": usage.get("outputTokens"),
    "cache_read": usage.get("cacheReadInputTokens"),
    "cache_write": usage.get("cacheWriteInputTokens"),
})
```

**LangGraph / LangChain — illustrative fragment, not tested as written**

```python
from langchain_core.callbacks import UsageMetadataCallbackHandler

usage_callback = UsageMetadataCallbackHandler()
result = agent.invoke(
    {"messages": [{"role": "user", "content": task}]},
    config={"callbacks": [usage_callback]},
)
print(usage_callback.usage_metadata)
```

Framework usage metadata may differ in field names and aggregation. Normalize it with `tools.cost_model.py` and keep raw provider usage for audit.

## 8. Pitfalls

- `tools/token_budget.py` offline approximation is not a provider tokenizer; label it **approx.**.
- Scripted offline evals validate harness flow, not model quality.
- A tool's response size, memory extraction and retries can offset a shorter system prompt.
- Pricing snapshots age; no hardcoded prose values should replace current official rates.
- Account for cost of observability, search, storage, network and human review where applicable.
- Before you rely on a number, check the [verification log](../reference/verification-log.md) and the [open questions](../reference/open-questions.md) for facts this library could not confirm.

## 9. Exercise and self-check quiz

**Exercise:** Use the worksheet to create a baseline plan for one agent flow. Identify the largest prompt section and choose one technique to test. Define a quality guard and list the complete cost components before changing the prompt.

<details><summary>Solution</summary>

Capture prompt/tool/model version, one representative workload and a fixed golden set. Measure all context sections, actual usage and downstream service calls. Pick one candidate edit, run it against the same set, compare correctness/safety and complete per-task usage. Label offline counts **approx.** and leave the technique unclaimed if the data is absent.

</details>

**Quiz**

1. You cut the system prompt by 35%. Input tokens per call fell, but average calls per task rose from 4 to 6 because the agent now re-asks for missing fields. Did you save money? What do you compare?
2. Your offline ledger says the prompt is 1,900 tokens, and CountTokens returns 2,250 for the same request. Which number do you report, and how do you label the other?
3. Your cost-model output for last month is $410 and the AWS bill for the same usage is $455. Name two places to look for the gap before you doubt the tool.

<details><summary>Answers</summary>

1. Not necessarily. Compare total tokens, calls, retries and cost per completed task, along with the quality guard, on the same cases. Fewer tokens per call can be outweighed by two extra calls that each resend the stable prefix.
2. Report the CountTokens figure as the real count, since AWS documents it as matching what inference would charge. Label the ledger figure **approx.**.
3. Usage the tool was not given (retries, extra model calls, memory extraction, retrieval, observability and storage) and a rate snapshot that has aged. The model is an estimate of observed inputs, so billing data is the reference.

</details>

## 10. Sources

- [Amazon Bedrock CountTokens](https://docs.aws.amazon.com/bedrock/latest/userguide/count-tokens.html) — fetched 2026-12-13 (confirmed: no charge, model-specific counts, `bedrock-mantle` alternative).
- [Amazon Bedrock prompt caching](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html) — fetched 2026-12-13 for the caching lesson.
- [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/) — fetched 2026-12-13 for the Runtime lesson.
- [AWS Well-Architected Generative AI Lens: cost optimization](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/cost-optimization.html) — not re-fetched in this revision.
- [Repository token, cost and pricing tools](../../tools/README.md) and [dated pricing snapshot](../../tools/pricing.yaml) — snapshot retrieved 2026-12-12.


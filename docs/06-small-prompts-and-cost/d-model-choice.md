# D. Spend tokens on the right model

## 1. Why it matters for agents

An agent often performs mixed work: routing, extraction, tool selection, summarization and complex reasoning. Sending every step to the same model can be wasteful, but selecting a cheaper model without a task-level quality comparison can cause retries or incorrect actions. Consider total workflow cost and quality, not a model's label or token rate in isolation. Keep routing rules observable and reversible.

## 2. The technique

### <a id="technique-17-right-size-the-model-by-task"></a>Technique 17 — Right-size the model by task [Bedrock]

**What / how:** Evaluate a suitable set of Bedrock model families for different stages. A smaller/less capable option may handle classification or extraction; reserve a stronger model for cases where the eval shows it is needed. Select using model IDs available in the user's Region and account, and the current model card—not names in a copied example.

**Effect / measure:** Run the same labeled task set on each candidate. Compare the current price snapshot with measured input/output/cache usage, end-to-end latency, tool success and quality. Include failure and retry costs.

**Trade-offs:** A fast/low-cost model may need more tokens, calls or human correction. Do not route high-impact decisions to a weak model solely on token pricing. Candidate IDs and availability change; check `docs/reference/models.md`.

### <a id="technique-18-route-to-an-appropriate-model"></a>Technique 18 — Route to an appropriate model [Bedrock]

**What / how:** Use a lightweight classifier, explicit rules or a supported Bedrock Intelligent Prompt Routing configuration to send a request to an eligible model for its difficulty. Keep route criteria small, deterministic where feasible and visible in traces.

**Effect / measure:** Compare router overhead plus downstream model usage against the single-model baseline. Track misroutes, fallback frequency, latency and quality by task class. Do not repeat unverified vendor savings claims.

**Trade-offs:** Intelligent Prompt Routing supports specific compatible model families and configurations; the current support matrix must be verified before deployment. An incorrect route can increase total cost or reduce quality. This support matrix remains an open item in [Q6](../reference/open-questions.md#not-verified-in-research).

### <a id="technique-19-service-tiers-and-batch"></a>Technique 19 — Service tiers and batch [Bedrock]

**What / how:** Select a service tier only after checking model, Region, request and latency eligibility. Batch inference can fit offline classification or evaluation work that tolerates asynchronous completion. Prompt caching is **not supported with batch inference**. Strands and Converse expose service-tier configuration for supported models, but availability is model/API-specific.

**Effect / measure:** Compare actual tier price, throughput, queue time and output quality for the same workload; for batch also measure completion delay and retry/cancellation behavior.

**Trade-offs:** A tier's price or latency promise may not apply to every model/Region. Interactive agent turns generally cannot be replaced with delayed batch work. Recheck current pricing and service documentation; this page quotes no discount.

### <a id="technique-20-distillation-and-provisioned-throughput"></a>Technique 20 — Consider distillation or provisioned throughput later [Bedrock]

**What / how:** Treat model distillation and provisioned throughput as later-stage architecture choices after prompt/context waste has been measured. Distillation requires a representative task set and a quality/safety evaluation; provisioned capacity requires workload and utilization analysis.

**Effect / measure:** Model a full deployment period from current AWS rates and traffic; include idle/unused capacity, training or optimization work, operational burden, quality and rollback.

**Trade-offs:** These are not prompt-shortening techniques. They can add fixed commitments, operational work or quality regressions. Use current service terms rather than extrapolating from a short sample.

## 3. Template

```text
Route: {{small_classifier_or_rule}}
Input features allowed for routing: {{minimal_non_sensitive_features}}
Class A → {{candidate_model_a}}
Class B → {{candidate_model_b}}
Fallback on low confidence or model error → {{safe_fallback}}
Log: route, model alias, usage, latency, retries and eval outcome.
```

## 4. Bad → good

**Bad:** “Use the cheapest model for every request.”

**Good:** “Use the evaluated extraction model for schema extraction. Route ambiguous or high-impact cases to the stronger evaluated model. If the route is uncertain, request human review.”

The better instruction is still only a hypothesis. Define “ambiguous” from labeled data, then measure route accuracy, total usage and quality.

## 5. Token and cost impact

No model-routing savings or current rate values are claimed here. Use `tools/cost_model.py` with the exact model alias and usage distribution; its source rates are in the dated [AWS Price List snapshot](../../tools/pricing.yaml). For each candidate, report tokens and quality from the same eval set. Pricing pages—not prose copied into this lesson—are authoritative for rates and eligible tiers.

## 6. Agentic twist

Routing applies to individual calls, not just whole applications. A single user workflow can route extraction, planning and final response differently, but model changes can alter tool-call schema behavior and instruction following. Keep the tool contract constant and capture which model handled each node/call.

## 7. Framework snippets

**Snippet status:** Both fragments are illustrative and not tested verbatim; `choose_route`, `model_registry` and other values are application-defined, and no Bedrock request is made. There is no corresponding runnable routing example; [offline framework mock tests](../../tests/test_framework_mocks.py) cover selected model integrations, not routing.

**Strands — illustrative fragment, not tested as written**

```python
from strands import Agent
from strands.models import BedrockModel

router = Agent(model=BedrockModel(model_id=small_model_id), system_prompt=route_prompt)
selected = choose_route(router, request)
worker = Agent(model=BedrockModel(model_id=selected), tools=tools, system_prompt=task_prompt)
```

**LangGraph / LangChain — illustrative fragment, not tested as written**

```python
from langchain.agents import create_agent

def build_agent(model):
    return create_agent(model, tools=tools, system_prompt=task_prompt)

# Resolve model aliases from configuration; do not hard-code IDs in prompt text.
agent = build_agent(model_registry[selected_route])
```

These are architectural sketches: `choose_route` and `model_registry` are application code. They do not imply an AWS Intelligent Prompt Routing API call.

## 8. Pitfalls

- Compare end-to-end cost, including failed tool calls, retries, model switching and router calls.
- Keep personal/sensitive content out of routing features unless explicitly required and protected.
- Candidate model IDs, tiers and regional availability are volatile.
- Batch inference does not support prompt caching; do not apply interactive cache assumptions.
- Distillation/provisioned throughput require workload-scale review and are not quick token-count fixes.

## 9. Exercise and self-check quiz

**Exercise:** Classify a support workload into a deterministic extraction step and an ambiguous policy interpretation step. Design two candidate routes and specify the eval outcomes that would justify the stronger model.

<details><summary>Solution</summary>

Route extraction to the lowest candidate that meets a schema-validity and field-accuracy threshold defined by the project; route ambiguous policy cases to the stronger candidate or a human. Compare all calls and retries using the same golden set, then review cost, latency and failure severity together.

</details>

**Quiz**

1. What must be counted when comparing a router with a single-model baseline?
2. Is an Intelligent Prompt Routing model-family matrix permanent?
3. Can batch inference be assumed to support prompt caching?

<details><summary>Answers</summary>

1. Router cost and latency, all downstream usage, retries/fallbacks and quality outcomes.
2. No; verify current eligible model families, Region and configuration.
3. No. Bedrock documents prompt caching as unsupported with batch inference.

</details>

## 10. Sources

- [Amazon Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) — checked 2026-12-13; consult live eligible rates.
- [Amazon Bedrock prompt caching and model/API support](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html) — checked 2026-12-13.
- [Amazon Bedrock model cards](https://docs.aws.amazon.com/bedrock/latest/userguide/model-cards.html) and [regional model availability](https://docs.aws.amazon.com/bedrock/latest/userguide/models-region-compatibility.html) — checked 2026-12-13.
- [Amazon Bedrock intelligent prompt routing](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-routing.html) — checked 2026-12-13; compatible families remain under Q6.
- [AWS Well-Architected Generative AI Lens: cost optimization](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/cost-optimization.html) — checked 2026-12-13.


# D. Spend tokens on the right model

## 1. Why it matters for agents

**In one sentence:** route each step to the smallest model that passes a task-level eval, with a safe fallback and logged routes, instead of sending everything to one model.

An agent often performs mixed work: routing, extraction, tool selection, summarization and complex reasoning. Sending every step to the same model can be wasteful, but selecting a cheaper model without a task-level quality comparison can cause retries or incorrect actions. Consider total workflow cost and quality, not a model's label or token rate in isolation. Keep routing rules observable and reversible.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Techniques 17 to 20: right-size the model by task, route to an appropriate model, use service tiers and batch, and consider distillation or provisioned throughput later |
| Inputs | Labeled tasks for each stage and the candidate models available in your Region |
| Output | A routing table with a fallback and measured quality, latency and usage |
| Use when | An agent mixes easy and hard steps |
| Skip when | One model already meets the bar, or a weak model would take a high-impact decision |
| Cost shape | Retries and corrections on a cheaper model can cost more than they save |

### <a id="technique-17-right-size-the-model-by-task"></a>Technique 17 — Right-size the model by task [Bedrock]

**What / how:** Evaluate a suitable set of Bedrock model families for different stages. A smaller/less capable option may handle classification or extraction; reserve a stronger model for cases where the eval shows it is needed. Select using model IDs available in the user's Region and account, and the current model card—not names in a copied example.

**Effect / measure:** Run the same labeled task set on each candidate. Compare the current price snapshot with measured input/output/cache usage, end-to-end latency, tool success and quality. Include failure and retry costs.

**Trade-offs:** A fast/low-cost model may need more tokens, calls or human correction. Do not route high-impact decisions to a weak model solely on token pricing. Candidate IDs and availability change; check `docs/reference/models.md`.

**Quality guard:** Run the golden set with `evals/run_evals.py --min-pass-rate` on both models with the same prompt; switch only if the smaller model passes at the required rate, including tool-use cases.

### <a id="technique-18-route-to-an-appropriate-model"></a>Technique 18 — Route to an appropriate model [Bedrock]

**What / how:** Use a lightweight classifier, explicit rules or a supported Bedrock Intelligent Prompt Routing configuration to send a request to an eligible model for its difficulty. Keep route criteria small, deterministic where feasible and visible in traces.

**Effect / measure:** Compare router overhead plus downstream model usage against the single-model baseline. Track misroutes, fallback frequency, latency and quality by task class. Do not repeat unverified vendor savings claims.

**Trade-offs:** AWS's page says Intelligent Prompt Routing routes between models within the same model family. When I fetched it on 2026-12-13 it listed Amazon Nova Lite and Pro and three Meta Llama models as supported, and Claude models were not in the table. An agent built on Claude therefore needs its own router, using rules or a small classifier. The same page says the router is optimized only for English prompts, cannot adjust to your application's own performance data, and may not route optimally for specialized use cases. The support list changes, so check it before you rely on it ([Q6](../reference/open-questions.md#not-verified-in-research)). An incorrect route can increase total cost or reduce quality.

**Quality guard:** Label routing cases by expected model and check the router's choices (`examples/m03_router` tests); misrouted hard cases count as failures.

### <a id="technique-19-service-tiers-and-batch"></a>Technique 19 — Service tiers and batch [Bedrock]

**What / how:** Select a service tier only after checking model, Region, request and latency eligibility. Batch inference can fit offline classification or evaluation work that tolerates asynchronous completion. Prompt caching is **not supported with batch inference**. Strands and Converse expose service-tier configuration for supported models, but availability is model/API-specific.

**Effect / measure:** Compare actual tier price, throughput, queue time and output quality for the same workload; for batch also measure completion delay and retry/cancellation behavior.

**Trade-offs:** A tier's price or latency promise may not apply to every model/Region. Interactive agent turns generally cannot be replaced with delayed batch work. Recheck current pricing and service documentation; this page quotes no discount.

**Quality guard:** None for answer quality: the tier changes latency and price, not the model. Guard latency instead: check that the tier meets the response-time target for user-facing traffic.

### <a id="technique-20-distillation-and-provisioned-throughput"></a>Technique 20 — Consider distillation or provisioned throughput later [Bedrock]

**What / how:** Treat model distillation and provisioned throughput as later-stage architecture choices after prompt/context waste has been measured. Distillation requires a representative task set and a quality/safety evaluation; provisioned capacity requires workload and utilization analysis.

**Effect / measure:** Model a full deployment period from current AWS rates and traffic; include idle/unused capacity, training or optimization work, operational burden, quality and rollback.

**Trade-offs:** These are not prompt-shortening techniques. They can add fixed commitments, operational work or quality regressions. Use current service terms rather than extrapolating from a short sample.

**Quality guard:** A distilled model is a new model: run the golden set with `evals/run_evals.py --min-pass-rate` and the safety cases before switching. Provisioned throughput changes capacity, not output, so it needs a utilization check, not a quality one.

## 3. Template

```text
Route: {{small_classifier_or_rule}}
Input features allowed for routing: {{minimal_non_sensitive_features}}
Class A → {{candidate_model_a}}
Class B → {{candidate_model_b}}
Fallback on low confidence or model error → {{safe_fallback}}
Log: route, model alias, usage, latency, retries and eval outcome.
```

**Where this template sits in the full request:** the routing template is application configuration and code, not a prompt. The classifier or rule runs before the main call and picks the model alias, so each route has its own request. Model IDs come from configuration, and the log records the route taken.

## 4. Bad → good

**Bad:** “Use the cheapest model for every request.”

**Good:** “Use the evaluated extraction model for schema extraction. Route ambiguous or high-impact cases to the stronger evaluated model. If the route is uncertain, request human review.”

The better instruction is still only a hypothesis. Define “ambiguous” from labeled data, then measure route accuracy, total usage and quality.

## 5. Token and cost impact

No model-routing savings or current rate values are claimed here. Use `tools/cost_model.py` with the exact model alias and usage distribution; its source rates are in the dated [AWS Price List snapshot](../../tools/pricing.yaml). For each candidate, report tokens and quality from the same eval set. Pricing pages—not prose copied into this lesson—are authoritative for rates and eligible tiers.

**When does routing pay for itself?** Let `c_large` be the cost of one call on the strong model, `c_small` the cost on the small model, `c_router` the cost of the routing step, `r` the share of requests the router sends to the small model, and `m` the share of those that fail the quality check and are re-run on the strong model. Per request, routing costs `c_router + r x c_small + (1 - r) x c_large + r x m x c_large`, against `c_large` with no routing. It saves money only when `r x (c_large - c_small - m x c_large) > c_router`. With no misroutes, that means `r > c_router / (c_large - c_small)`.

A worked example in made-up cost units (not dollars, and not a real price ratio): `c_large` = 10, `c_small` = 1 and `c_router` = 0.5. Routing then needs at least 5.6% of requests to be routable (0.5 / 9) before it breaks even, and misroutes raise that bar.

| Case | r | m | Routed cost per request | Saving versus 10 (negative means routing costs more) |
|---|---:|---:|---:|---:|
| Most requests are easy, no misroutes | 0.8 | 0 | 3.30 | +67.0% |
| Most requests are easy, 1 in 5 re-run | 0.8 | 0.2 | 4.90 | +51.0% |
| Only 1 in 5 requests is easy, 1 in 5 re-run | 0.2 | 0.2 | 9.10 | +9.0% |
| Only 1 in 20 requests is easy | 0.05 | 0 | 10.05 | -0.5% |
| 1 in 10 is easy and half of those re-run | 0.1 | 0.5 | 10.10 | -1.0% |

Read this as arithmetic, not a prediction. Your cost ratio, the share of easy requests and the misroute rate come from your own evaluations, and the router call can also add latency.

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

1. A router costs 1 unit per request, the large model 10 and the small model 4. Twenty percent of requests can go to the small model, and 10% of those need a re-run on the large model. Does routing save money?
2. A team moves a nightly 50,000-item classification job to batch inference and expects its cached 3,000-token prompt to stay cheap. What are they missing?
3. A team builds on Claude models and wants to use Bedrock's managed Intelligent Prompt Routing. What should they check first, and what is the alternative?

<details>
<summary>Answers</summary>

1. It only breaks even. Routed cost is 1 + 0.2 x 4 + 0.8 x 10 + 0.2 x 0.1 x 10 = 10, the same as sending everything to the large model. Without any re-runs it would save 0.2 units per request (2%). The router's own cost and the misroutes use up the gain, so measure both before you adopt it.
2. Bedrock's documentation says prompt caching is only supported for on-demand inference and is not supported with the batch inference API. The shared prefix would be billed at the ordinary input rate for every item. Compare the batch terms with the cached on-demand cost, using current pricing, before you move the job.
3. Check the supported-models list. When I fetched AWS's page on 2026-12-13, it listed only Amazon Nova and Meta Llama models, and Claude was not in the table. The alternative is a router you own: deterministic rules or a small classifier, with the route logged for each call and a safe fallback.

</details>
## 10. Sources

- [Amazon Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) — not re-fetched in this revision; consult live eligible rates.
- [Amazon Bedrock prompt caching and model/API support](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html) — fetched 2026-12-13 (confirmed: caching is supported only for on-demand inference and not with the batch inference API, and the TTL resets on each successful hit).
- [Amazon Bedrock model cards](https://docs.aws.amazon.com/bedrock/latest/userguide/model-cards.html) and [regional model availability](https://docs.aws.amazon.com/bedrock/latest/userguide/models-region-compatibility.html) — not re-fetched in this revision.
- [Amazon Bedrock intelligent prompt routing](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-routing.html) — fetched 2026-12-13 (confirmed: routing within one model family, the supported-models table of Nova Lite and Pro and three Llama models, English-only optimization, and no adjustment to application-specific performance data).
- [AWS Well-Architected Generative AI Lens: cost optimization](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/cost-optimization.html) — carried over from the earlier draft; not re-fetched in this revision.


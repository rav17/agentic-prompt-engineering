# Bedrock Prompt Management and Prompt Optimization

## 1. Why it matters for agents

**In one sentence:** store prompts as versioned resources with variables, treat optimizer output as a draft, and promote a version only after a golden-set run with measured usage.

Production agents need prompt versions that can be reviewed and reproduced. Prompt Management can store reusable prompts with variables and versions; it does not remove the tokens of values supplied at runtime. Prompt Optimization can generate candidate text but needs a quality and safety review. Keep deployment/version governance separate from prompt-token measurement.

## 2. The technique

**At a glance.** Each row links to the details below. The labels in the headings say which product a technique applies to ([key](../../reference/glossary.md#tags-used-in-the-lessons)).

| Topic | What to remember | What to do |
|---|---|---|
| [Prompt Management](#prompt-management-variables-and-versions) | Stores prompts with variables, variants and versions. It improves reproducibility, not token count. | Version every prompt and record the version in traces. |
| [Prompt Optimization](#prompt-optimization-candidates) | Rewrites one short prompt (about 1,000 tokens or less) for one model. It is billed per token and uses no evaluation data. | Treat the result as a candidate and run your golden set before you use it. |


### <a id="prompt-management-variables-and-versions"></a>Lesson 1 — Prompt Management variables and versions [Bedrock]

Prompt Management supports reusable prompts, variables, variants and saved versions; prompts can be integrated with inference or Flows using supported workflows. Keep stable instructions in a versioned prompt and pass request-specific values via variables. Check model, Region and invocation support for the chosen feature. See [Prompt Management](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-management.html), fetched 2026-12-13 (confirmed: variables, variants, versions, use in inference or Flows).

**Effect / measure:** Compare full model input tokens before and after template reuse. Versioning improves reproducibility but does not reduce runtime input by itself.
**Trade-offs:** Remote prompt retrieval can add dependencies and permissions. Variables must be validated and properly escaped/delimited.

### <a id="prompt-optimization-candidates"></a>Lesson 2 — Treat Prompt Optimization as a candidate [Bedrock]

Bedrock simple Prompt Optimization is a heuristic rewrite of one short prompt for one model. AWS says it works best for prompts of approximately **1,000 tokens or less** and does not use evaluation data; supported models/Regions are listed in the live documentation. Generate a candidate, compare it against the original on fixed examples, inspect safety and meaning, and measure complete input tokens. AWS's pricing page bills the simple optimizer on the input prompt tokens plus the optimized prompt tokens, so it is not a free call (rate and fetch date in [Q5](../../reference/open-questions.md#not-verified-in-research)). AWS also documents a separate **Advanced Prompt Optimization** that uses evaluation data and can target several models.

**Effect / measure:** Candidate-versus-baseline token count, eval quality, output consistency, latency and the optimization operation's current charge.
**Trade-offs:** Candidate text may change semantics or omit requirements; re-review every update and version it explicitly.

### Original example

**Stable prompt:** “Check the shipment record using `{{tracking_id}}`. Return status, source timestamp and next action. Use `unknown` when the carrier has no record.”

Store this as a prompt version and pass the authorized tracking ID at invocation. Do not put an actor-specific authorization rule into a shared prompt variable that can be mixed across tenants.

## 3. Template

```text
Prompt ID/version: {{approved_version}}
Variables:
  tracking_id: {{validated_id}}
  current_date: {{trusted_date}}
Evaluate:
  fixed golden set, including unknown and adversarial inputs
Promotion rule:
  approve only when quality/safety pass and total usage is measured
```

**Where this template sits in the full request:** the record is a promotion checklist. The prompt itself lives in Prompt Management as text with variables that your application fills at call time, the golden set runs against that fixed version, and the version ID is recorded in traces.

## 4. Bad → good

**Bad:** Overwrite the production prompt with an optimizer's result and assume fewer words means lower costs.

**Good:** Save the candidate as a separate version, inspect changes, run regression/safety cases, count the full request, and promote only after review.

## 5. Token and cost impact

No saving is claimed for Prompt Optimization. Its charge is per token on the input and the optimized prompt, and the current rate is recorded in Q5 with its fetch date. AWS's own worked example on the pricing page counts 429 tokens in and 511 tokens out for the first rewrite, so the billable tokens are the sum of both. Count runtime input with the target model; include variables and tool definitions. Check the current [Bedrock pricing page](https://aws.amazon.com/bedrock/pricing/) before invoking paid features. The offline token tool produces **approx.** counts unless a supported real CountTokens request is explicitly enabled.

## 6. Agentic twist

A versioned prompt improves traceability across an agent's multiple stages. Include the prompt version in each trace and eval report; ensure the router, planner and tool-using worker do not silently load different versions. Keep dynamic user content outside reusable stable prefixes where caching is used.

## 7. Framework snippets

The fragments below are illustrative and not standalone or tested verbatim. `load_approved_prompt` and `render_variables` are application-defined; no AWS call is made. The [offline framework mock tests](../../../tests/test_framework_mocks.py) cover selected provider/cache/Memory paths, not Prompt Management.

**Strands — illustrative fragment, not tested as written**

```python
stable_prompt = load_approved_prompt(prompt_version)
agent = Agent(model=model, system_prompt=stable_prompt)
result = agent(render_variables({"tracking_id": tracking_id}))
```

**LangGraph / LangChain — illustrative fragment, not tested as written**

```python
from langchain.agents import create_agent

stable_prompt = load_approved_prompt(prompt_version)
agent = create_agent(model, tools=tools, system_prompt=stable_prompt)
```

`load_approved_prompt` and `render_variables` are application adapters, not AWS APIs.

## 8. Pitfalls

- Prompt versioning is not a token-cache mechanism.
- Every variable value still becomes model input if included in the request.
- Prompt Optimization is billed per token on input and output; check the current rate and the model eligibility table before use.
- Protect prompt retrieval permissions and avoid untrusted template expansion.
- Keep cache behavior aligned with stable-prefix design; changing the version may cause a miss.

## 9. Exercise and self-check quiz

**Exercise:** Create a stable shipment-status prompt with two runtime variables. List three regression cases and the data you would use to compare a proposed optimized version.

<details><summary>Solution</summary>

Use tracking ID and trusted current date as variables. Test a valid status, no record and malformed ID. Compare exact prompt version, model, input/output/cache usage, response fields and safety/authorization behavior; do not promote on length alone.

</details>

**Quiz**

1. You move a 1,500-token policy into a Prompt Management variable. The agent still receives 1,500 tokens on each call. Why, and what would reduce them?
2. The optimizer returns a prompt 30% shorter than yours. Your team lead wants it live today. What do you do first?
3. Two stages of one agent log different prompt versions for the same task. What breaks, and what do you change?

<details><summary>Answers</summary>

1. Variable values are substituted into the request, so they are still model input. Retrieve only the relevant passage, or cache the stable part.
2. Save it as a separate candidate version, diff it for dropped constraints, and run the golden and adversarial cases. Promote only if quality and safety pass.
3. Traces and evals no longer describe one behavior, so results cannot be compared. Pin one approved version for every stage and log it on each call.

</details>

## 10. Sources

- [Amazon Bedrock Prompt Management](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-management.html) — fetched 2026-12-13.
- [Optimize a prompt with Prompt Management](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-management-optimize.html) — fetched 2026-12-13.
- [Amazon Bedrock pricing, Prompt Optimization section](https://aws.amazon.com/bedrock/pricing/) — fetched 2026-12-13.
- [Repository open questions](../../reference/open-questions.md#not-verified-in-research) and [verification log](../../reference/verification-log.md).


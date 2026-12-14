# Bedrock Prompt Management and Prompt Optimization

## 1. Why it matters for agents

Production agents need prompt versions that can be reviewed and reproduced. Prompt Management can store reusable prompts with variables and versions; it does not remove the tokens of values supplied at runtime. Prompt Optimization can generate candidate text but needs a quality and safety review. Keep deployment/version governance separate from prompt-token measurement.

## 2. The technique

### <a id="prompt-management-variables-and-versions"></a>Lesson 1 — Prompt Management variables and versions [Bedrock]

Prompt Management supports reusable prompts, variables, variants and saved versions; prompts can be integrated with inference or Flows using supported workflows. Keep stable instructions in a versioned prompt and pass request-specific values via variables. Check model, Region and invocation support for the chosen feature. See [Prompt Management](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-management.html), checked 2026-12-13.

**Effect / measure:** Compare full model input tokens before and after template reuse. Versioning improves reproducibility but does not reduce runtime input by itself.
**Trade-offs:** Remote prompt retrieval can add dependencies and permissions. Variables must be validated and properly escaped/delimited.

### <a id="prompt-optimization-candidates"></a>Lesson 2 — Treat Prompt Optimization as a candidate [Bedrock]

Bedrock simple Prompt Optimization is a heuristic rewrite of one short prompt for one model. AWS says it works best for prompts of approximately **1,000 tokens or less** and does not use evaluation data; supported models/Regions are listed in the live documentation. Generate a candidate, compare it against the original on fixed examples, inspect safety and meaning, and measure complete input tokens. Pricing remains unresolved in [Q5](../../reference/open-questions.md#not-verified-in-research); do not assume a free call.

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

## 4. Bad → good

**Bad:** Overwrite the production prompt with an optimizer's result and assume fewer words means lower costs.

**Good:** Save the candidate as a separate version, inspect changes, run regression/safety cases, count the full request, and promote only after review.

## 5. Token and cost impact

No Prompt Optimization price or saving is stated because Q5 remains unresolved. Count runtime input with the target model; include variables and tool definitions. Check the current [Bedrock pricing page](https://aws.amazon.com/bedrock/pricing/) before invoking paid features. The offline token tool produces **approx.** counts unless a supported real CountTokens request is explicitly enabled.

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
- Prompt Optimization pricing/limits are open; verify before use.
- Protect prompt retrieval permissions and avoid untrusted template expansion.
- Keep cache behavior aligned with stable-prefix design; changing the version may cause a miss.

## 9. Exercise and self-check quiz

**Exercise:** Create a stable shipment-status prompt with two runtime variables. List three regression cases and the data you would use to compare a proposed optimized version.

<details><summary>Solution</summary>

Use tracking ID and trusted current date as variables. Test a valid status, no record and malformed ID. Compare exact prompt version, model, input/output/cache usage, response fields and safety/authorization behavior; do not promote on length alone.

</details>

**Quiz**

1. Do reusable prompt versions make runtime variable values free?
2. What status should an optimizer output have before evaluation?
3. Which open question covers Prompt Optimization pricing/limits?

<details><summary>Answers</summary>

1. No, supplied values are part of the model input.
2. Candidate only.
3. Q5 in `docs/reference/open-questions.md`.

</details>

## 10. Sources

- [Amazon Bedrock Prompt Management](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-management.html) — checked 2026-12-13.
- [Optimize a prompt with Prompt Management](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-management-optimize.html) — checked 2026-12-13; price remains unresolved.
- [Amazon Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) — checked 2026-12-13.
- [Repository open questions](../../reference/open-questions.md#not-verified-in-research) and [verification log](../../reference/verification-log.md) — reviewed 2026-12-13.


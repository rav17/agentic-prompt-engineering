# E. Control output and thinking

## 1. Why it matters for agents

**In one sentence:** ask for the minimum useful output in a fixed shape with a realistic cap, and turn thinking on only for the steps where a test shows it helps.

An agent's response may trigger another model call, a tool or a customer-visible action. Unbounded output can add tokens and make parsing less reliable; an overly tight cap can cut off required information. Reasoning modes should be selected for the step that benefits from them, not enabled by habit. Evaluate the final task outcome together with input, output and any billed reasoning usage.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Techniques 21 to 24: constrain output shape and length, set a realistic cap, use extended or adaptive thinking selectively and use structured output |
| Inputs | The consumer of the reply, the required fields and an unknown value |
| Output | Short, validated replies and billed reasoning only where it pays |
| Use when | Outputs are long, parsed by code or paired with a reasoning mode |
| Skip when | A tight cap would cut off required fields or caveats |
| Cost shape | Output and thinking tokens are billed as output, and a cut-off reply costs a retry |

### <a id="technique-21-constrain-output-shape-and-length"></a>Technique 21 — Constrain output shape and length [Any]

Ask for the minimum useful response, name required fields and state when to omit a preamble. Use a concise response schema for tools where the caller only needs a compact status. Anthropic's tool-design research includes a vendor-reported example in which a response-format choice reduced a sample result; this is a published example, not a general expected saving. (Not re-fetched in this revision; see sources.)

**Effect / measure:** Compare output token usage, completeness, parse success and retries.
**Trade-offs:** Tight formats can hide caveats, uncertainty or explanations needed by a human. Define a place for errors and unknowns.

**Quality guard:** Validate every output against the expected shape (`examples/m01_output_validation`) and score completeness on the golden set; a short answer that drops required fields fails.

### <a id="technique-22-set-a-realistic-output-cap"></a>Technique 22 — Set a realistic output cap [Bedrock]

Set `maxTokens` based on a measured distribution and valid response size. On Bedrock, request quotas can account for input plus configured maximum output; model-specific quota rules vary. A high cap is not itself a charge for the entire reserved amount, but can affect capacity/quota and throughput behavior. Read current quota docs for the model/Region.

**Effect / measure:** Compare actual output length, truncated/incomplete responses, quota errors and latency against the former cap.
**Trade-offs:** A cap that is too low causes retries or drops structured fields; a cap that is too high can reserve unnecessary quota.

**Quality guard:** Count `max_tokens` stop reasons in the eval run; any truncated answer is a failure, so raise the cap until none occur on the golden set.

### <a id="technique-23-use-thinking-modes-selectively"></a>Technique 23 — Use extended or adaptive thinking selectively [Bedrock]

Use extended reasoning only for steps where evals show a benefit. On Claude models that use a fixed thinking budget, the minimum `budget_tokens` is **1,024** and it must be less than `max_tokens` ([extended thinking](https://docs.aws.amazon.com/bedrock/latest/userguide/claude-messages-extended-thinking.html), fetched 2026-12-13). Thinking tokens are billed as output tokens ([adaptive thinking](https://docs.aws.amazon.com/bedrock/latest/userguide/claude-messages-adaptive-thinking.html), fetched 2026-12-13). **On Claude 5 and later models, adaptive thinking is on by default.** A request that omits the `thinking` field still thinks, and `enabled` with `budget_tokens` returns an error on those models. A request moved over from an older model can therefore produce, and be billed for, thinking output even though the request body did not change. Because `max_tokens` is a hard limit on thinking plus response text, revisit it when you migrate. To turn thinking off where the model allows it, send `"thinking": {"type": "disabled"}`; some models cannot turn it off, so check the model card. Exact settings and model availability are version-specific. Do not request private chain-of-thought in user-facing output; ask for concise conclusions, evidence and actions instead.

**Effect / measure:** Compare total output/thinking usage, task accuracy, latency and tool decisions, separated by task class.
**Trade-offs:** Disabling thinking for complex decisions can harm quality; enabling it for simple extraction adds cost without demonstrated value.

**Quality guard:** Run the hard reasoning cases with and without thinking; disable it only where the pass rate does not drop.

### <a id="technique-24-use-structured-output"></a>Technique 24 — Use structured output [Bedrock] [Strands]

Use Bedrock native structured output where the model/API supports it, or framework-validated schemas. Strands supports `structured_output_model`; LangChain agent APIs support structured response strategies. Count schema overhead and validate the returned object before acting.

**Effect / measure:** Compare output tokens plus invalid-output retries and downstream parse failures.
**Trade-offs:** Schemas consume prompt/configuration capacity and may constrain expressive responses. A syntactically valid object can still contain unsafe or incorrect values.

**Quality guard:** Validate with the Pydantic schema and count retries (`examples/m04_structured_output/validate_retry.py`); keep the schema only if valid-output rate and field accuracy hold.

### Original example

**Before:** “Explain everything you found and include all possible next steps.”

**After:** “Return `{"status": "...", "evidence_ids": [], "next_action": "..."}`. Include only evidence that supports the status; use `unknown` when evidence is insufficient.”

The compact contract is useful only if it preserves evidence and uncertainty needed by the next step.

## 3. Template

```text
Return {{schema_or_format}} only.
Include: {{required_fields}}.
Use {{length_or_item_limit}} suitable for {{consumer}}.
If evidence is insufficient, represent that as {{unknown_value}}.
Do not omit safety-relevant caveats or source identifiers.
```

**Where this template sits in the full request:** the block is the output contract. It goes at the end of the system prompt, or into the format of a tool result. The output cap and any thinking setting are request fields in inferenceConfig and the model request, not prompt text.

## 4. Bad → good

Replace generic requests for “full detail” with an output contract that the next tool or interface can consume. Retain a field for evidence and uncertainty so brevity does not become unsupported certainty.

**Worked output-cap example (illustrative numbers).** You log 200 responses for a refund-status step. The longest valid JSON result is 180 output tokens and the 99th percentile is 120. Setting `maxTokens` to 4,096 leaves room for a runaway response that you then pay for and must parse. Setting it to 100 truncates more than 1% of valid results (the 99th percentile is already 120), and each truncated JSON object fails to parse and triggers a retry. A cap near 256 covers the observed maximum with margin. Re-measure after any prompt or model change, and when thinking is enabled remember that `max_tokens` also has to hold the thinking tokens.

## 5. Token and cost impact

No generic output saving is claimed. Use Bedrock usage metadata or the repository's token/cost tools and compare full task behavior. Model-specific pricing for output and reasoning tokens is in [`tools/pricing.yaml`](../../tools/pricing.yaml), not duplicated here. For an offline **approx.** teaching ledger, see [`examples/m07_bedrock_prompt_caching/ledger.md`](../../examples/m07_bedrock_prompt_caching/ledger.md); it is not evidence about output caps or thinking modes.

## 6. Agentic twist

Output often becomes the next node's input. A shorter structured result can prevent a long natural-language handoff, but omitted rationale, evidence IDs or failure state can cause a downstream tool action to be unsafe. Validate before tool execution, and treat model output as untrusted.

## 7. Framework snippets

**Snippet status:** Both fragments are illustrative and not tested verbatim; their models, tools and prompts are application-provided, and they make no AWS calls. There is no corresponding runnable structured-output example; [offline framework mock tests](../../tests/test_framework_mocks.py) cover selected cache/Memory integrations, not these schemas.

**Strands — illustrative fragment, not tested as written**

```python
from pydantic import BaseModel
from strands import Agent

class LookupResult(BaseModel):
    status: str
    evidence_ids: list[str]
    next_action: str

result = Agent(model=model, system_prompt=prompt)(
    "Check the shipment record.",
    structured_output_model=LookupResult,
)
validated = result.structured_output
```

**LangGraph / LangChain — illustrative fragment, not tested as written**

```python
from langchain.agents import create_agent
from pydantic import BaseModel

class LookupResult(BaseModel):
    status: str
    evidence_ids: list[str]
    next_action: str

agent = create_agent(model, tools=tools, system_prompt=prompt, response_format=LookupResult)
```

The framework's supported structured-output strategy depends on the selected model and installed version. Validate that behavior in the offline test environment before relying on it.

## 8. Pitfalls

- Do not equate shorter output with correct output.
- An output cap can truncate JSON or reasoning required for a valid result.
- Extended thinking availability/settings differ by model; the **1,024-token** minimum above is a documented constraint for fixed-budget Claude models, not a universal setting ([extended thinking](https://docs.aws.amazon.com/bedrock/latest/userguide/claude-messages-extended-thinking.html), fetched 2026-12-13).
- Structured output does not establish truth or authorization.
- Track output and cache usage separately from ordinary input tokens.

## 9. Exercise and self-check quiz

**Exercise:** Turn a verbose refund recommendation into a compact typed result containing eligibility, evidence IDs and a next step. Include an `unknown` case and compare validity, quality and total output tokens.

<details><summary>Solution</summary>

Define fields for `eligibility`, `evidence_ids` and `next_step`, with an explicit unknown value. Test an eligible request, an ineligible request and a missing-policy-evidence request. Count schema prompt overhead and any invalid-output retry alongside the response.

</details>

**Quiz**

1. Your refund step returns `{"status": "ok"}` after you shortened the output. Two weeks later a downstream tool refunds an ineligible order. What did the shortened contract probably drop, and what would you add?
2. You migrate a request unchanged from an older Claude model to a Claude 5 model. Output cost rises although the prompt is identical. What is the likely cause, and what are two fixes?
3. A classifier step labels tickets into 5 fixed categories. A teammate proposes enabling extended thinking for it. What do you ask for first?

<details><summary>Answers</summary>

1. Evidence IDs and an explicit unknown or failure state. Add `evidence_ids`, an `unknown` value and validation before the tool runs.
2. Adaptive thinking is on by default on Claude 5 and later, so the request now thinks and bills thinking tokens as output. Send `"thinking": {"type": "disabled"}` where the model allows it, or keep thinking and raise and re-measure `max_tokens`.
3. An eval comparing accuracy, latency and total output tokens with and without thinking on this step. Simple fixed-label tasks often show no gain, but only the eval can say.

</details>

## 10. Sources

- [Claude extended thinking on Bedrock](https://docs.aws.amazon.com/bedrock/latest/userguide/claude-messages-extended-thinking.html) — fetched 2026-12-13 (confirmed: 1,024 minimum `budget_tokens`).
- [Claude adaptive thinking on Bedrock](https://docs.aws.amazon.com/bedrock/latest/userguide/claude-messages-adaptive-thinking.html) — fetched 2026-12-13 (confirmed: adaptive thinking default on Claude 5 and later; thinking billed as output).
- [Amazon Bedrock Converse API](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html) — not re-fetched in this revision.
- [Amazon Bedrock quotas](https://docs.aws.amazon.com/bedrock/latest/userguide/quotas.html) — not re-fetched in this revision; model-specific quota burndown should be rechecked.
- [Amazon Bedrock Claude model parameters](https://docs.aws.amazon.com/bedrock/latest/userguide/model-parameters-anthropic-claude-messages.html) — not re-fetched in this revision.
- [Strands structured output](https://strandsagents.com/docs/user-guide/) — not re-fetched in this revision; pinned API details in [verification log](../reference/verification-log.md).
- [Anthropic writing effective tools for agents](https://www.anthropic.com/research/writing-tools-for-agents) — not re-fetched in this revision; reported sample is vendor-specific.
- [AWS Well-Architected Generative AI Lens: cost optimization](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/cost-optimization.html) — not re-fetched in this revision.


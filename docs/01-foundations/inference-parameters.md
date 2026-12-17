# Inference parameters: temperature, top-p, max tokens and stop sequences

## 1. Why it matters for agents

**In one sentence:** once the prompt is stable, change one sampling setting at a time, size `maxTokens` from measured replies, and treat thinking as a billed request setting that can disable other knobs.

Every model call in an agent carries a few settings next to the prompt. They are not part of the prompt text. They decide how much randomness the model uses when it picks each word, how long the reply may be, and where generation must stop. Most beginners meet them as a "creativity" slider. In an agent they matter for a different reason: a reply that is cut off in the middle of a tool call, or a stop rule that fires too early, breaks the loop just as badly as a wrong answer. These settings tune a prompt that already works. They do not fix a vague task, and they do not make an agent safe.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Request-side settings (temperature or topP, maxTokens, stopSequences, thinking) reshape sampling and reply length |
| Inputs | A stable prompt, a labeled test set, and the model page's documented ranges and conflicts |
| Output | Fewer truncated or erratic replies at measured latency and cost |
| Use when | A measured problem remains after the prompt is fixed, such as truncation or wrong variety |
| Skip when | The prompt is vague or code can enforce the rule; settings add neither clarity nor safety |
| Cost shape | Thinking tokens bill as output; one change at a time keeps attribution honest |

**Inference** is the model producing a reply. An **inference parameter** is a setting for that request. This lesson covers the ones that appear in the Amazon Bedrock Converse `inferenceConfig`, plus thinking.

**How a model picks a word.** At each step the model scores many possible next tokens (a **token** is a small piece of text, see [tokens 101](../00-start-here/tokens-101.md)). It then samples from those scores. The AWS guide shows an example: after "I hear the hoof beats of", the candidates might be horses (0.7), zebras (0.2) and unicorns (0.1). The settings below change which candidates are allowed.

| Parameter | What it does | Converse `inferenceConfig` key |
|---|---|---|
| **Temperature** | Reshapes the odds. A lower value makes the likely words even more likely. A higher value gives less likely words a better chance. | `temperature` |
| **Top-p** | Keeps only the most likely candidates whose probabilities add up to p. With p of 0.7 in the example, only "horses" stays. | `topP` |
| **Max tokens** | The largest number of tokens the reply may contain. It is a limit, not a target. | `maxTokens` |
| **Stop sequence** | A piece of text that ends generation when the model produces it. | `stopSequences` |

The Converse API reference lists `temperature` and `topP` as floats from 0 to 1, `maxTokens` as an integer of at least 1, and `stopSequences` as strings with at least one character each. The defaults depend on the model. `maxTokens` defaults to the largest value the model allows. If a model supports another setting, such as top-k, you pass it in `additionalModelRequestFields` instead.

**Model pages differ in detail.** AWS's Claude request page lists a temperature default of 1 and a top-p default of 0.999. It says to change either temperature or top-p, not both, and it warns that Claude Sonnet 4.5 and Haiku 4.5 accept one of them but not both. The request-schema page in the Nova user guide lists a temperature range of 0.00001 to 1, with a default of 0.7, and a top-p default of 0.9, with the same advice to change one of them. The Nova prompting page says that guide covers Nova Version 1, and Nova 2 has its own guide, so check the page for the Nova model you use. The Nova structured-output page also recommends `temperature=0` for structured output, which disagrees with the request-schema page's lowest value of 0.00001. Test the lowest value your model accepts. See [model-specific guides](./model-specific-guides.md).

**Temperature does not guarantee the same answer twice.** A low temperature makes the output more repeatable, and it does not make it deterministic. AWS's prompt guide says responses may vary because generation is stochastic (it involves chance), and the Nova page says output "is not deterministic" even with a schema. The course makes the same point: you should not expect an exact, repeatable answer every time, and your job is to constrain the variation. Build checks and retries, as in [output control](./output-control.md), and do not write tests that need byte-identical output.

**Thinking.** Some models can reason before they reply. That is a request setting, not a prompt trick. Anthropic's guide says Claude 4.6 and later models use adaptive thinking, where the model decides when and how much to think, and that older models use a manual `budget_tokens` value. It also says `budget_tokens` returns an error on Claude 4.7 and later, and is deprecated but accepted on Opus 4.6 and Sonnet 4.6. AWS's Nova 2 page says extended thinking is off by default, is turned on with `reasoningConfig` inside `additionalModelRequestFields` on Converse, and has an effort setting of low, medium or high. It also says that with effort set to high, temperature and top-p cannot be used, and that another note on the same page says the maximum tokens setting must be left unset. So a thinking setting can change which other settings are allowed. Support differs by model and changes, so check the current page for your model. AWS's extended-thinking page also says thinking is not compatible with changes to `temperature`, `top_p` or `top_k` on Claude. Thinking tokens are billed as output tokens, and on Claude 5 and later models adaptive thinking is on by default, so a request that never mentions thinking can still produce and be billed for it (see [control output and thinking](../06-small-prompts-and-cost/e-output-and-thinking.md#technique-23-use-thinking-modes-selectively)).

**How to tune.** Fix the prompt and a labeled test set first. Change one setting at a time, run every case, and compare the valid-output rate, accuracy, truncated replies and latency. One run of one example proves nothing, because the output varies.

**Use it when** the prompt is stable and a measured problem remains, such as truncated replies, too much variety in a classification, or too little variety in a draft.

**Avoid it when** the prompt is unclear. A lower temperature will not make a vague instruction clear. Do not use sampling settings to try to enforce a rule that code can enforce, such as a length limit.

## 3. Template
This is a worksheet to fill in once per task type, and to keep with the prompt version. Replace each placeholder, and record the results. Section 7 gives the checks to run on the values.

```text
Worksheet: {{task_type}}   (extraction | classification | drafting | tool calling)
Model: read from {{configuration_key}} (see docs/reference/models.md)    Prompt version: {{prompt_version}}
Test set: {{test_set_name}}, {{number_of_cases}} cases, including {{edge_cases}}

1. Sampling. Change {{temperature_or_topP}} only, never both.
   Allowed range for this model: {{range_from_the_model_page}}
   Values to try: {{value_1}}, {{value_2}}, {{value_3}}
2. maxTokens = {{longest_valid_reply_in_tokens}} (measured) + {{headroom_percent}}% headroom = {{max_tokens_value}}
3. stopSequences: {{list_or_none}}
   Safe because a valid reply never contains: {{why_the_text_cannot_appear_in_valid_output}}
4. Thinking: {{off | adaptive | budget_value_if_the_model_takes_one}}
   Needed because: {{evidence_from_the_test_set}}
5. Results per sampling value:
   valid-output rate {{rate}}, accuracy {{accuracy}}, replies stopped at the limit {{count}}, p95 latency {{seconds}}
6. Decision: {{chosen_values}}   Date: {{date}}   Re-test when: {{model_or_prompt_change}}
```

Notes on the placeholders:
- `{{temperature_or_topP}}`: pick one. Vendor pages advise changing only one, and some models reject both.
- `{{longest_valid_reply_in_tokens}}`: measure it on your test set from real usage data. Do not guess it.
- `{{why_the_text_cannot_appear_in_valid_output}}`: a stop sequence that can appear inside a valid reply cuts that reply short.
- Fill `{{evidence_from_the_test_set}}` with cases that failed without thinking and passed with it. If there are none, leave thinking off.

Starting points to test for each task type. These are hypotheses to measure, not rules.

| Task type | Sampling | `maxTokens` | Stop sequences | Thinking |
|---|---|---|---|---|
| Extraction | Low temperature | Longest valid JSON plus headroom | None, or a marker that follows the JSON | Off unless messy inputs fail without it |
| Classification | Low temperature | Just above the longest label or short JSON | None | Off |
| Drafting | Medium temperature may help variety | The length limit in the prompt plus headroom | None | Off unless tests show a gain |
| Tool calling | Low temperature | Largest valid arguments plus a short note | Only text that cannot appear in arguments | Test with and without |

**Where this template sits in the full request:** it is not prompt text at all. The values it records travel in the request's `inferenceConfig` - and in `additionalModelRequestFields` for thinking or top-k - next to the prompt rather than inside it. Keep the filled worksheet beside the prompt version in your configuration, not in the prompt file, so the prompt stays cache-stable.

## 4. Bad -> good
**Task:** an agent extracts the vendor, invoice number, total and due date from an invoice email and passes a JSON object to a payment-review tool.

**Bad** (an `inferenceConfig` copied from a chat demo):
```text
{"temperature": 1.0, "topP": 0.5, "maxTokens": 20, "stopSequences": ["}"]}
```

**Good** (the filled-in worksheet):
```text
Worksheet: extraction
Model: read from PEL_MODEL_ID (see docs/reference/models.md)    Prompt version: invoice-extract-v3
Test set: invoices-30, 30 cases, including a missing due date and a total in a foreign currency

1. Sampling. Change temperature only, never both.
   Allowed range for this model: 0 to 1 (Converse); check the model page for its own lowest value
   Values to try: 0.0, 0.2, 0.5
2. maxTokens = 75 (longest valid reply on the test set, including a short reason field when a value is
   missing) + 300% headroom = 300   (illustrative figures for this worked example)
3. stopSequences: none
   (the closing "}" is part of every valid reply, so it cannot be a stop sequence)
4. Thinking: off
   Needed because: no failures on the test set that thinking would address
5. Results per sampling value: (filled in from the real test run, not shown here)
6. Decision: temperature 0.2, maxTokens 300   Date: 2026-12-13   Re-test when: the model or prompt changes
```

The resulting settings: `{"temperature": 0.2, "maxTokens": 300}`.

**Illustrative result** (hand-written to show the shape; not output from a real model). The reply is the same invoice in both cases.

| | Reply and stop reason |
|---|---|
| Bad settings | `{"vendor": "Acme Freight", "invoice_no": "INV-3081", "total_eur": 1240.5, "due_d` with stop reason `max_tokens`. The cap of 20 tokens cut the reply off. Even with a larger cap, the stop sequence `}` is a trap. It would end a nested object at its first closing brace, and depending on the model the stop text may be dropped from the reply, which leaves even a flat object without its last brace. |
| Good settings | `{"vendor": "Acme Freight", "invoice_no": "INV-3081", "total_eur": 1240.5, "due_date": "2027-01-15"}` with stop reason `end_turn`. |

**What changed:**
- Only one sampling value is changed (temperature), because vendor guidance says to change one and some models reject both. The temperature of 1.0 in the bad settings leaves more room for odd wording than extraction needs.
- The output cap comes from a measured reply length, not a guess. The bad cap is below the length of a valid reply.
- The stop sequence is removed, because `}` is part of every valid reply.
- The values are recorded with a prompt version and a re-test trigger, so the next model change is tested.

## 5. Token and cost impact
Counts use `tools.tokens.approx_tokens` (offline **approx.**, about 4 characters per token). They are not a bill, and no model or price is assumed. No dollar amounts are given here.

| Item | Tokens (approx.) |
|---|---:|
| Valid JSON reply from section 4 (hand-written) | 25 |
| The same reply cut off by a cap of 20 tokens | 20 |
| A trailing note the model might add after the JSON | 22 |
| Reply plus the trailing note | 47 |
| `Action: lookup_order[A-1042]` line in a text tool loop | 7 |
| A made-up `Result:` line and `Final:` line after it | 19 |
| Whole generation if nothing stops it | 26 |

How each setting changes the output tokens:
- **Max tokens.** It sets an upper limit on output tokens. It does not make the model write more. A cap that is too low gives a cut-off reply (20 of 25 tokens above), and the output tokens are still billed and unusable. A cap that is too high costs nothing by itself, but the library's guide notes it can affect quota use and throughput on Bedrock. See [control output and thinking](../06-small-prompts-and-cost/e-output-and-thinking.md) and [Converse and CountTokens](../07-aws/bedrock/01-converse-and-counttokens.md). A retry after truncation costs a whole extra call, and it fails again unless you change the cap or the task.
- **Stop sequences.** They end generation early. In a text tool loop, a stop sequence at `\nResult:` ends the reply after the `Action:` line (7 tokens), so the 19 tokens the model would have invented are never generated. That is a saving of 19 of 26 tokens (approx.) on this reply, and it also removes the made-up result. Whether the stop text itself is in the reply depends on the model, so test it.
- **Thinking.** Thinking tokens count as output tokens on supported Claude models. A manual budget at the documented minimum of 1,024 tokens allows up to about 41 times the size of the 25-token reply in this example. A budget is a ceiling, not a measured use, so read real usage from the response. AWS's Nova 2 page also says reasoning tokens are billed as output tokens and appear in `outputTokens`, even though the reasoning text is shown as `[REDACTED]`. It adds that effort `high` can produce a very large amount of reasoning output. Thinking is worth its cost only when tests show it fixes failures.
- **Sampling settings.** Temperature and top-p do not change the number of tokens by design. They can change length indirectly, because a different wording can be longer.

**Quality guard.** Do not lower a cap or add a stop sequence to save tokens without running the full test set. Check for replies that stop at the limit and for valid replies that a stop sequence cut short. Track the valid-output rate, not only the average length. See [golden datasets](../09-evaluation-and-safety/03-golden-datasets.md).

## 6. Agentic twist
- **Tool loop.** Every model call in the loop has its own limit. A cap that suits the final answer can be too small for a tool call with long arguments. A reply that ends with stop reason `max_tokens` may hold half a tool call, and `malformed_tool_use` means the call itself may be invalid. Check the stop reason before you run any tool. See [output control](./output-control.md), [ReAct and the tool loop](../03-reasoning-and-acting/react-tool-loop.md) and [tool results and errors](../04-agentic-prompt-design/tool-results-pagination-errors.md).
- **Different settings per step.** Planning and drafting steps can use more variety. Extraction, routing and tool-argument steps usually want less. Set them per step, not once for the agent. See [routing](../03-reasoning-and-acting/routing.md) and [prompt chaining](../03-reasoning-and-acting/prompt-chaining.md).
- **Self-consistency.** Sampling several answers and voting needs some randomness. At the lowest temperature you may get the same answer every time, which defeats the point. See [self-consistency](../03-reasoning-and-acting/self-consistency.md).
- **Memory.** A summarizing step that gets a cap that is too low can drop facts without warning. Check the stop reason, and test that key facts survive. See [compaction and summarization](../05-context-engineering/compaction-summarization.md).
- **Multi-agent flows.** Give each worker its own caps. A worker that returns too much floods the next agent's context. See [multi-agent prompts](../04-agentic-prompt-design/multi-agent-prompts.md).
- **Security.** Caps and stop sequences limit length. They do not stop a model from following an instruction hidden in a tool result, because a short harmful reply is still harmful. Treat tool output as data and enforce permissions in code. See [prompt injection](../09-evaluation-and-safety/04-prompt-injection.md).
- **Actions.** Settings do not authorize anything. Require [human confirmation](../04-agentic-prompt-design/human-confirmation.md) in code before an action that changes money or data.

## 7. Framework snippets
**Runnable offline (I ran this with the standard library only, no AWS):** a small checker for an `inferenceConfig` dictionary, and a rule for what to do with each stop reason. The ranges come from the Converse API reference. The "not both" rule is the vendor advice from section 2, not a Converse rule.

```python
def check_inference_config(cfg: dict) -> list[str]:
    """Return problems found in a Converse inferenceConfig dict (ranges from the Converse API reference)."""
    problems = []
    if "temperature" in cfg and "topP" in cfg:
        problems.append("change temperature or topP, not both")
    for key in ("temperature", "topP"):
        if key in cfg and not 0 <= cfg[key] <= 1:
            problems.append(f"{key} must be between 0 and 1")
    if "maxTokens" in cfg and cfg["maxTokens"] < 1:
        problems.append("maxTokens must be at least 1")
    for seq in cfg.get("stopSequences", []):
        if not seq:
            problems.append("a stop sequence must have at least 1 character")
    return problems


def action_for(stop_reason: str) -> str:
    """Decide what the application does before it parses a reply."""
    if stop_reason == "max_tokens":
        return "truncated: raise maxTokens or shorten the output. Do not retry unchanged."
    if stop_reason == "malformed_tool_use":
        return "do not run the tool. Send an error back so the model can fix the call."
    return "ok to parse and validate"
```

Run on the bad and good settings from section 4 (with an empty stop sequence added to the bad one), it printed:

```text
bad : ['change temperature or topP, not both', 'a stop sequence must have at least 1 character']
good: []
max_tokens -> truncated: raise maxTokens or shorten the output. Do not retry unchanged.
malformed_tool_use -> do not run the tool. Send an error back so the model can fix the call.
end_turn -> ok to parse and validate
```

The checker cannot know that `}` is a bad stop sequence for nested JSON, or that 20 tokens is too small. Those need your measured test set.

**Illustrative only, not run in CI:** the Converse request fragment from the [Converse lesson](../07-aws/bedrock/01-converse-and-counttokens.md), with the settings from this lesson. `client`, `model_id` and the prompt values are supplied by the application. Check which fields your model accepts.

```python
request = {
    "modelId": model_id,  # load from application configuration
    "system": [{"text": system_prompt}],
    "messages": [{"role": "user", "content": [{"text": user_request}]}],
    "inferenceConfig": {"temperature": 0.2, "maxTokens": 300},
}
response = client.converse(**request)
```

**Illustrative only, not run in CI:** the frameworks. The framework guides in this library show `max_tokens` on the model object. Use their guides for any other setting, because argument names differ by package version.

```python
# Strands Agents (see the Strands guide)
from strands import Agent
from strands.models import BedrockModel

agent = Agent(model=BedrockModel(model_id=model_id, max_tokens=300), system_prompt=RULES_TEXT)
```

```python
# LangChain / LangGraph (see the LangGraph guide)
from langchain.agents import create_agent
from langchain_aws import ChatBedrockConverse

model = ChatBedrockConverse(model_id=model_id, max_tokens=300)
agent = create_agent(model=model, tools=tools, system_prompt=RULES_TEXT)
```

See the [Strands guide](../08-frameworks/strands/guide.md) and the [LangGraph guide](../08-frameworks/langgraph/guide.md), and verify against your pinned versions.

## 8. Pitfalls
- **Treating temperature 0 as a guarantee.** It lowers variety. It does not promise identical output, and some models do not accept an exact 0. Validate output in code.
- **Changing temperature and top-p together.** Vendor pages advise changing one, and some Claude models reject both. Pick one.
- **A cap copied from a chat demo.** A cap below the longest valid reply truncates it. Measure it.
- **A stop sequence that appears in valid output.** `}` cuts nested JSON short. Use text that cannot appear in a valid reply.
- **Retrying a truncated reply unchanged.** It fails again. Change the cap or the output size.
- **Tuning on one example.** The output varies, so use a labeled test set and several runs.
- **Assuming settings carry across models.** Ranges, defaults and supported fields differ between models and versions, and thinking settings are model-specific. Re-test after a model change.
- **Stacking step-by-step instructions on top of thinking.** It can duplicate the reasoning at extra output cost. See [chain of thought](../03-reasoning-and-acting/chain-of-thought.md).
- **Expecting settings to enforce safety or policy.** They shape output. Only code enforces limits.
- **Asking for hidden reasoning.** Do not ask the model to reveal private chain of thought. Ask for evidence and a short rationale.

## 9. Exercise and self-check quiz
**Exercise:** A support agent labels each message as `billing`, `returns`, `shipping` or `other`, and the reply is `{"category": "..."}`. Fill in the worksheet from section 3 for this classification task. Work out `maxTokens` from the reply, state which sampling setting you would test and why, decide on stop sequences and thinking, and say how you would check that your choices help.

<details>
<summary>Suggested solution</summary>

- **Sampling:** change temperature only, and try a low value and one or two slightly higher values. A label is a short, constrained answer, so low variety is the goal. Do not also change top-p.
- **maxTokens:** measure the longest valid reply on the test set. `{"category": "returns"}` is a handful of tokens, so a small cap with headroom works. Use `tools.tokens.approx_tokens` for a rough figure, then confirm with the usage in real responses. A cap this small turns a rambling reply into a visible `max_tokens` failure, which the application can detect.
- **Stop sequences:** none. The closing brace is part of the valid reply.
- **Thinking:** off, unless cases that need several rules fail without it. Record the evidence if you turn it on.
- **Check:** a labeled test set with every category, an ambiguous message and a message that fits none. For each setting, record accuracy, the valid-output rate and the number of replies that stopped at the limit. Run each setting several times, because the output varies. Choose the simplest setting that meets your target, and write down the re-test trigger.

</details>

**Quiz**
1. Your agent's tool call arguments sometimes arrive as half a JSON object. The prompt and the tool schema are fine. What do you check first, and what do you change?
2. A teammate sets `temperature` to 0 and removes the validation step because "the output is now deterministic". What is wrong with this, and what would you keep?
3. You add the stop sequence `"\n\n"` to end replies after the first paragraph. Users then report that bulleted answers contain only the first item. Why, and what do you do instead?

<details>
<summary>Answers</summary>

1. Check the stop reason. If it is `max_tokens`, the output cap is too low for the largest valid arguments, so raise it, based on measured argument sizes. Check the stop reason before parsing or running the tool, and do not retry with the same cap.
2. A low temperature makes output more repeatable, not guaranteed to be identical. The output can still vary, and it can still be invalid or wrong. Keep validation, retries with a limit and tests that do not require identical output.
3. A blank line also appears inside valid replies, between list items or paragraphs, so the stop sequence ends them early. Use a stop sequence that cannot appear in a valid reply, or ask for a single paragraph in the prompt and enforce the length in code.

</details>

## 10. Sources
- [Amazon Bedrock: InferenceConfiguration](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_InferenceConfiguration.html) - checked 2026-12-13. Used for: `maxTokens`, `stopSequences`, `temperature` and `topP`, their ranges, the model-specific defaults, and `additionalModelRequestFields` for other parameters.
- [Amazon Bedrock: Influence response generation with inference parameters](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-parameters.html) - checked 2026-12-13. Used for: the definitions of temperature, top-p, top-k and stop sequences, and the "horses, zebras, unicorns" example.
- [Amazon Bedrock: Anthropic Claude Messages request and response](https://docs.aws.amazon.com/bedrock/latest/userguide/model-parameters-anthropic-claude-messages-request-response.html) - checked 2026-12-13. Used for: the temperature and top-p defaults and ranges, the advice to change only one, and the warning for Claude Sonnet 4.5 and Haiku 4.5. This page documents the Claude generations named in it, and newer models may differ.
- [Amazon Nova: Complete request schema](https://docs.aws.amazon.com/nova/latest/userguide/complete-request-schema.html) - checked 2026-12-13. Used for: Nova ranges and defaults and the advice to change only one of temperature and top-p. This guide is the Nova Version 1 guide, per the [Nova prompting page](https://docs.aws.amazon.com/nova/latest/userguide/prompting.html) (checked 2026-12-13).
- [Amazon Nova 2: Extended thinking](https://docs.aws.amazon.com/nova/latest/nova2-userguide/extended-thinking.html) and [Core inference](https://docs.aws.amazon.com/nova/latest/nova2-userguide/core-inference.html) - checked 2026-12-13. Used for: `reasoningConfig` in `additionalModelRequestFields`, effort levels, the limits on sampling settings at effort high, and reasoning tokens billed as output.
- [Amazon Nova: Require structured output](https://docs.aws.amazon.com/nova/latest/userguide/prompting-structured-output.html) - checked 2026-12-13. Used for: the `temperature=0` recommendation for structured output and the note that output is not deterministic.
- [Amazon Bedrock: Prompt engineering concepts](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-engineering-guidelines.html) - checked 2026-12-13. Used for: the note that responses vary because generation is stochastic.
- [Anthropic: Claude prompting best practices](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices) - checked 2026-12-13. Used for: adaptive thinking on Claude 4.6 and later, and the `budget_tokens` rules.
- This library's [verification log](../reference/verification-log.md), [model reference](../reference/models.md) and [control output and thinking](../06-small-prompts-and-cost/e-output-and-thinking.md) (the 1,024-token minimum budget and output billing for thinking, from the AWS Claude model parameters page, checked on an earlier pass; not re-fetched in this revision).
- Concepts adapted from the course lessons on randomness in output and "What are large language models" in `learning materials/` (Coursera, Dr. Jules White). The worksheet, examples and wording here are original.
- [Strands Agents: Amazon Bedrock provider](https://strandsagents.com/latest/documentation/docs/user-guide/concepts/model-providers/amazon-bedrock/) and [LangChain agents](https://docs.langchain.com/oss/python/langchain/agents) - fetched 2026-12-13 (confirmed: `BedrockModel`, `cache_config`, `guardrail_latest_message`, and the note that Bedrock reserves input plus `max_tokens` against the quota; `create_agent` with the `model`, `tools` and `system_prompt` parameters; other claims on the page not individually re-checked).

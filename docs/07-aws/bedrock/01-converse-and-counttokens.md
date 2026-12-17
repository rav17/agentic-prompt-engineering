# Bedrock Converse and CountTokens

This lesson covers request shape and pre-flight token counting. It makes no AWS calls; code examples are illustrative unless run locally with credentials and explicitly opted-in live mode.

## 1. Why it matters for agents

**In one sentence:** put stable instructions in the system field, set an output cap, and use CountTokens to check the input against a budget before you call the model.

Bedrock Converse provides a common conversation shape for supported models, including system instructions, messages, tools and inference configuration. Agent prompts often contain context that is difficult to estimate by eye. CountTokens can report model-specific input tokens before inference, where the model and endpoint support it. Use both usage metadata and actual billing data to understand cost.

## 2. The technique

**At a glance.** This is the API every other lesson's requests go through. Each row links to the details below. The labels in the headings say which product a technique applies to ([key](../../reference/glossary.md#tags-used-in-the-lessons)).

| Topic | What to remember | What to do |
|---|---|---|
| [Converse request](#converse-request-shape) | One request shape for many models: `system`, `messages`, optional `toolConfig`, and `inferenceConfig` (`maxTokens`, temperature, top-p, stop sequences). | Keep stable text in `system`, set `maxTokens`, and read `usage` from every response. |
| [CountTokens](#counttokens-preflight) | Counts the input tokens a request would be billed for, free of charge. Needs `bedrock:CountTokens`; some cross-Region-only Claude models need `bedrock-mantle` instead. | Use it to get **real** counts before you optimize. |
| [Usage fields](#usage-fields-and-cost) | `inputTokens` excludes cached input. Total input = `inputTokens` + `cacheReadInputTokens` + `cacheWriteInputTokens`. | Sum all three, and price them with `tools/cost_model.py`. |


### <a id="converse-request-shape"></a>Lesson 1 — Converse request shape [Bedrock]

Build a request from stable system content, conversation messages, optional tool configuration and `inferenceConfig` fields such as `maxTokens`, temperature, top-p and stop sequences. Use model-supported fields and read the model-family guide. The response includes assistant output and usage fields; cache usage fields apply only when the model/request uses caching. See [Converse API](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html) (not re-fetched in this revision).

**Illustrative request fragment—not executed.** `client`, `model_id` and prompt values are application-provided; this documentation does not call Bedrock.

```python
request = {
    "modelId": model_id,
    "system": [{"text": system_prompt}],
    "messages": [
        {"role": "user", "content": [{"text": user_request}]},
    ],
    "inferenceConfig": {"maxTokens": output_limit},
}
response = client.converse(**request)
usage = response.get("usage", {})
```

### <a id="counttokens-preflight"></a>Lesson 2 — CountTokens pre-flight [Bedrock]

`CountTokens` estimates the tokens that would be charged for the same model input and does not incur a service charge. It requires `bedrock:CountTokens`; some Claude models available only through cross-Region inference do not support the runtime CountTokens endpoint and need Anthropic `count_tokens` through `bedrock-mantle`. The model tokenizer is model-specific. These details were confirmed in the [AWS CountTokens guide](https://docs.aws.amazon.com/bedrock/latest/userguide/count-tokens.html), fetched 2026-12-13. The guide also says the AWS SDKs do not expose a method for the `bedrock-mantle` call, so you send it as a SigV4-signed or API-key HTTP request.

**Illustrative live-service call—not executed.** It requires Bedrock credentials, permission and an eligible model/endpoint. No local fake implements this exact CountTokens request; offline estimation tests are in [test_token_budget.py](../../../tests/test_token_budget.py).

```python
result = client.count_tokens(
    modelId=model_id,
    input={"converse": {
        "system": [{"text": system_prompt}],
        "messages": messages,
    }},
)
print(result["inputTokens"])
```

### <a id="usage-fields-and-cost"></a>Lesson 3 — Read usage fields [Bedrock]

For Converse, use `usage.inputTokens`, `usage.outputTokens` and, when present, `usage.cacheReadInputTokens` / `usage.cacheWriteInputTokens`. Cached input is excluded from `inputTokens`; sum ordinary input plus read and write counts for total input tokens. The `TokenUsage` page ([fetched 2026-12-13](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_TokenUsage.html)) also lists an optional `cacheDetails` array that breaks cache writes down by TTL (1h before 5m). Map usage to the current model/Region rate with [`tools/cost_model.py`](../../../tools/cost_model.py), not a fixed price string.

**Illustrative usage-reading fragment—not run standalone or tested verbatim.** `response` must come from an application call. Related mocked Converse cache usage is covered by the [cache example test](../../../examples/m07_bedrock_prompt_caching/test_example.py) and [framework mock tests](../../../tests/test_framework_mocks.py); no live call is made.

**Trade-offs:** CountTokens applies to input, not future output usage; a `maxTokens` cap is not the eventual output count. Usage fields can vary by model API. Keep raw response metadata for auditing.

## 3. Template

**Illustrative preflight fragment—not executed.** It calls CountTokens only if an application supplies a supported client/model; no live AWS call is made here.

```python
request = {
    "modelId": model_id,  # load from application configuration
    "system": [{"text": stable_instructions}],
    "messages": current_messages,
    "inferenceConfig": {"maxTokens": measured_output_cap},
}
count = client.count_tokens(
    modelId=model_id,
    input={"converse": {"system": request["system"], "messages": request["messages"]}},
)
if count["inputTokens"] > configured_input_budget:
    raise ValueError("Request exceeds the configured input budget")
```

**Where this template sits in the full request:** the fragment is code and not prompt text. It shows the request your application builds: stable instructions in the system field, the conversation in messages, an output cap in inferenceConfig, and a CountTokens preflight on the same system and messages before the real call.

## 4. Bad → good

**Bad:** Estimate input from character count and assume the same ratio for every model.

**Good:** Use offline **approx.** counts while iterating; for eligible Bedrock requests, use the model-specific CountTokens API and compare with usage in the resulting response. Keep output limits and model quota behavior separate.

## 5. Token and cost impact

Use the repository's `tools/token_budget.py --live` only when `PEL_LIVE=1` is deliberately set, credentials are already available and the chosen model supports CountTokens. CountTokens is not an inference request; this content performs no live requests. For offline teaching, results are **approx.**; see [tool documentation](../../../tools/README.md) and [pricing snapshot](../../../tools/pricing.yaml).

## 6. Agentic twist

Count the full model-visible request for each node: system, tools, memory, history, retrieved passages and user input. An agent may make multiple Converse calls per user turn. Capture model ID and usage per call, then aggregate by complete task. Prompt caching has separate read/write counters; consult [the existing prompt-caching lesson](./02-prompt-caching.md).

## 7. Framework snippets

The framework snippets are illustrative, not standalone or tested as written; model/client variables are supplied by an application. No AWS request is made. Related offline framework behavior is covered in [test_framework_mocks.py](../../../tests/test_framework_mocks.py), and the raw mocked Converse path in [test_example.py](../../../examples/m07_bedrock_prompt_caching/test_example.py); neither validates these exact snippets.

**Strands — illustrative fragment, not tested as written**

```python
from strands import Agent
from strands.models import BedrockModel

agent = Agent(
    model=BedrockModel(model_id=model_id, max_tokens=output_limit),
    system_prompt=stable_instructions,
)
result = agent(user_request)
usage = result.metrics.accumulated_usage
```

**LangGraph / LangChain — illustrative fragment, not tested as written**

```python
from langchain_aws import ChatBedrockConverse
from langchain.agents import create_agent

model = ChatBedrockConverse(model_id=model_id, max_tokens=output_limit)
agent = create_agent(model, tools=tools, system_prompt=stable_instructions)
```

Read framework usage metadata from the returned result/callback and normalize it before calculating costs.

## 8. Pitfalls

- CountTokens is free but still requires IAM permission; not every model/API endpoint supports it.
- Do not assume character-based approximation is equivalent to model tokenization.
- Model and Region determine supported request features and quota behavior.
- `maxTokens` is a limit, not actual output tokens.
- Never infer price from a model name; use the current rate source.
- Do not run live AWS calls or create resources without approval; no live calls were made for this page.

## 9. Exercise and self-check quiz

**Exercise:** Take a mock Converse prompt with system text, tools and a few messages. Produce an offline section ledger, then list which fields you would collect from a live response without making one.

<details><summary>Solution</summary>

Run the prompt through `tools.token_budget.py` and label results **approx.**. For a live response, capture model ID, Region, input/output usage and cache read/write fields if present; for a separate preflight, pass the same Converse input to CountTokens if the model endpoint supports it.

</details>

**Quiz**

1. A Converse response reports `inputTokens` 120, `cacheReadInputTokens` 1,800 and `cacheWriteInputTokens` 0. How many input tokens did the request contain, and which rate applies to each part?
2. Your preflight check calls `count_tokens` for a Claude model and gets a validation error, although your IAM policy allows `bedrock:CountTokens`. What is the likely cause and what does AWS document as the alternative?
3. A preflight check passes a 3,000-token input under your budget, but the final bill is higher than the CountTokens estimate. Name a reason that is not a bug.

<details><summary>Answers</summary>

1. 1,920 input tokens (120 + 1,800 + 0), because cached tokens are excluded from `inputTokens`. The 120 are billed at the ordinary input rate and the 1,800 at the cache-read rate.
2. The model does not support CountTokens on `bedrock-runtime`, for example a Claude model offered only through cross-Region inference. AWS documents Anthropic's `count_tokens` on the `bedrock-mantle` endpoint, using the `bedrock-mantle:CountTokens` action.
3. CountTokens counts input only. Output tokens (and any thinking tokens) are billed on top, and an agent may make more than one call per task.

</details>

## 10. Sources

- [Amazon Bedrock CountTokens guide](https://docs.aws.amazon.com/bedrock/latest/userguide/count-tokens.html) — fetched 2026-12-13 (confirmed: no charge, model-specific, `bedrock:CountTokens`, `bedrock-mantle` alternative).
- [Amazon Bedrock TokenUsage](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_TokenUsage.html) — fetched 2026-12-13 (confirmed: usage and cache fields).
- [Amazon Bedrock Converse API](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html) — not re-fetched in this revision.
- [Amazon Bedrock CountTokens API](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_CountTokens.html) — not re-fetched in this revision.
- [Amazon Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) — fetched 2026-12-13 for the optimization and routing sections only.
- [Repository tools and pricing snapshot](../../../tools/README.md).


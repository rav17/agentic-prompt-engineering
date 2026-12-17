# Prompt caching on Amazon Bedrock

## 1. Why it matters for agents

**In one sentence:** keep tool definitions and system text stable and first, put a cache checkpoint after them, and verify cache reads and writes in the usage fields.

An agent often sends the same system instructions and tool schemas on every model call. Caching can reduce the cost of those repeated input tokens, especially in a multi-turn support session. It does not remove tokens from the request or guarantee a hit: design for stable prefixes, then measure cache reads and writes in actual responses. This lesson uses an original retail-support example and an offline fake so it can be run without AWS credentials.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Reuse an unchanged request prefix, in the order tools, system, messages, up to a cache checkpoint |
| Inputs | A stable prefix above the model minimum, and a model that supports caching |
| Output | Cache-read and cache-write usage in the response |
| Use when | A large prefix repeats across calls, as in a multi-turn support agent |
| Skip when | Prompts are short or mostly unique, or the prefix changes on each call |
| Cost shape | Cache writes and reads are priced differently from ordinary input, and hits are best-effort |

Prompt caching reuses an eligible, unchanged prefix of a request. With Bedrock Converse, organize content in the effective order `tools → system → messages`; keep reusable policy and tool schemas stable, and put per-request data in the latest user message. A cache checkpoint marks the prefix to retain. The minimum size and supported TTL depend on the model; a checkpoint below the minimum can be accepted without caching.

Use caching when a sufficiently large prefix repeats across requests. Avoid it for short, mostly unique prompts, or when changing the prefix on every call. Cache hits are best-effort in real service use and are server-local; cross-Region routing or expiry can lead to another write.

## 3. Template

**Illustrative request-building fragment—not standalone or tested verbatim.** The
offline implementation is in [`converse_raw.py`](../../../examples/m07_bedrock_prompt_caching/converse_raw.py).

```python
request = {
    "modelId": model_id,
    "toolConfig": {"tools": stable_tool_specs},
    "system": [
        {"text": stable_policy},
        {"cachePoint": {"type": "default"}},
    ],
    "messages": [{"role": "user", "content": [{"text": current_question}]}],
}
response = client.converse(**request)
usage = response["usage"]
```

Check the model's current cache minimum, fields and TTL before copying this pattern. For a one-hour checkpoint where supported, set `"ttl": "1h"`; longer TTL checkpoints must precede shorter-TTL checkpoints in the request.

**Where this template sits in the full request:** the fragment is code that shows where the prefix ends. The tool specs and the stable system text form the cached prefix, the checkpoint marks its end, and the current question goes in the final user message after it.

## 4. Bad → good

**Bad:** put a changing timestamp in the cached system prefix.

```text
<policy>Return unused items within 30 days.</policy>
Request timestamp: 2026-12-13T14:51:49Z
```

**Good:** leave the system policy and tool definitions unchanged; place timestamps, user IDs and current questions in the dynamic message or application data. A prefix edit changes its identity and can force a cache write instead of a read. Do not remove a policy rule just to save tokens; measure quality as well as input cost.

## 5. Token and cost impact

These numbers come from running `python -m examples.m07_bedrock_prompt_caching.converse_raw`. It sends three requests to an offline fake of the Bedrock runtime, so the counts are **approx.** (the library's character-based counter) and the cache behavior is simulated. They are a teaching example, not AWS tokenization or a bill.

| Request | No checkpoint | Stable cached prefix | Timestamp inside the prefix |
|---:|---|---|---|
| | `inputTokens` | `inputTokens` / write / read | `inputTokens` / write / read |
| 1 | 1,418 | 16 / 1,402 / 0 | 16 / 1,412 / 0 |
| 2 | 1,415 | 13 / 0 / 1,402 | 13 / 1,412 / 0 |
| 3 | 1,418 | 16 / 0 / 1,402 | 16 / 1,412 / 0 |
| **Total** | **4,251 input** | **45 input, 1,402 written, 2,804 read** | **45 input, 4,236 written, 0 read** |

What to notice:
- **The model reads about the same amount in every design.** Add `inputTokens`, cache writes and cache reads (the formula in the AWS docs) and the stable design gives 45 + 1,402 + 2,804 = 4,251, the same as no caching. Caching does not shrink the request. It moves tokens into different billing buckets.
- **Compare buckets, not totals.** Writes and reads have their own rates, and a write can cost more than ordinary input. In the stable design 1,402 tokens are written once and then read twice at the read rate. With a timestamp in the prefix, 4,236 tokens are written and none are ever read, which can cost more than not caching at all.
- **The one-line cause.** The timestamp changes the prefix on every request, so each request writes a new entry (1,412 tokens here, 10 more than 1,402 because of the timestamp lines).

Cache writes and reads have different rates. Look up the current rates on the [Amazon Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) page, and price your own usage fields with `tools.cost_model`, before you estimate a saving. The request-by-request output is also in [ledger.md](../../../examples/m07_bedrock_prompt_caching/ledger.md).

## 6. Agentic twist

Tool schemas are part of the reusable prefix and can be a large token cost even when a particular turn uses no tool. Keep the tool set and descriptions stable; do not personalize them per user. Keep retrieved memory and current-turn information out of a stable cached prefix unless you intend to invalidate it. If tools or system policy must change, expect downstream cached content to miss and re-measure.

The Acme Outdoor example also shows an intentional cache-breaker: a changing timestamp in the system prompt. In a real agent, put timestamps, retrieved records and per-user context in the changing message rather than the shared policy. Never let cache savings override authorization, privacy or safety requirements.

## 7. Framework snippets

The repository includes runnable offline versions:

```bash
python -m examples.m07_bedrock_prompt_caching.strands_agent
python -m examples.m07_bedrock_prompt_caching.langgraph_agent
```

The following framework snippets are illustrative configuration fragments, not standalone
programs or code tested verbatim. Their complete offline implementations are linked above.

**Strands**

```python
from strands.models.model import CacheConfig

agent = Agent(
    model=BedrockModel(model_id=model_id, cache_config=CacheConfig(strategy="auto")),
    system_prompt=stable_policy,
)
```

**LangGraph / LangChain `create_agent`**

```python
from langchain_aws.middleware.prompt_caching import BedrockPromptCachingMiddleware

agent = create_agent(
    model,
    system_prompt=stable_policy,
    middleware=[BedrockPromptCachingMiddleware()],
)
```

The framework APIs and their generated request shapes can change; use the pinned dependencies and tests in this repository, then inspect response usage. The complete versions are in the example's `strands_agent.py` and `langgraph_agent.py`.

## 8. Pitfalls

- **A checkpoint is not a guarantee of a cache hit.** Confirm the read/write counters in responses and traces.
- **Meet the model-specific cumulative minimum.** The count includes earlier tools, system blocks and messages. The current AWS table lists different minimums by model; for example, Claude Sonnet 5.5 is 512 tokens while some 4.x models require 4,096.
- **Keep all content before a checkpoint stable.** A timestamp, random ID, changing tool schema or user-specific instruction can break prefix reuse.
- **Mind expiry and locality.** A prefix used again within its TTL keeps being refreshed at no extra charge, so a prompt used more often than every 5 minutes stays warm on the 5-minute setting. A different server or Region may not have the same entry.
- **Compare rates, not just tokens.** Cache writes can cost more than standard input; reads are billed at a separate rate.
- **Batch inference does not support prompt caching.**
- **Never shrink away quality or safety rules.** Run the same task set against both prompt versions and track accuracy, tool choice and policy adherence.

## 9. Exercise and self-check

**Exercise:** Run `converse_raw`, then edit the example so a per-turn value appears in the latest user message rather than the cached system prefix. Compare the three usage counters for each turn.

<details>
<summary>Solution</summary>

Keep the system string byte-for-byte stable and set the current question (including any request timestamp needed by the task) in the latest user message. The first call should write the eligible prefix; a later call may report a cache read. The offline fake should show the deterministic pattern, while live Bedrock may vary because caching is best-effort.
</details>

**Quiz**

1. You add a cache checkpoint after a 400-token system prompt on a model whose minimum is 512 tokens. The response shows no cache writes and no cache reads. Is something broken?
2. A teammate adds today's date to the top of the cached system prompt. Cache reads drop to zero and cost goes up. Why, and where should the date go?
3. Your application builds a different tool list for each user, ahead of a cached system prompt. What happens to the cache?

<details>
<summary>Answers</summary>

1. Probably not. The minimum is measured on the whole cumulative prefix (tools, system and messages together). A checkpoint below the minimum can be accepted without caching anything. Check the model's current minimum, and either make the stable prefix larger with content that is genuinely needed, or accept that this prompt is too small to cache.
2. The date changes the prefix on every request, so each request misses and writes a new entry, as in the timestamp column above. Writes can cost more than ordinary input, so this can be worse than no caching. Keep the system prompt and tools byte-for-byte stable and put the date in the latest user message.
3. Changing the tools invalidates the system and message caches that come after them. Keep one stable tool set for all users, and enforce per-user access in the tools, not by changing their definitions.

</details>
## 10. Sources

- [Amazon Bedrock prompt caching](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html) — verified 2026-12-13.
- [Strands Bedrock prompt-caching guide](https://strandsagents.com/docs/user-guide/sdk/model-providers/amazon-bedrock-prompt-caching/) — verified 2026-12-13.
- [LangChain AWS middleware guide](https://docs.langchain.com/oss/python/integrations/middleware/aws) and [API reference](https://reference.langchain.com/python/langchain-aws/middleware/prompt_caching/BedrockPromptCachingMiddleware) — docs checked 2026-12-13; API used by the pinned `langchain-aws` version was also verified locally by `tests/test_framework_mocks.py` on 2026-12-12.
- [Amazon Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) — see the live regional/model rates; the repository's downloaded snapshot is dated in `tools/pricing.yaml`.

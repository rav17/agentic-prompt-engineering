# B. Reuse instead of resend

## 1. Why it matters for agents

**In one sentence:** keep a stable prefix first and per-request text last so Bedrock can reuse the prefix, and check the cache read and write fields to see whether reuse really happened.

Agents repeatedly send stable policy, tool definitions and sometimes the same answerable request. Reuse can lower the amount of work repeated at the model, but caches have eligibility, privacy, invalidation and freshness boundaries. A cache entry is not conversation state: it neither stores a transcript for the application nor restores an agent session. Inspect actual cache usage and application behavior before treating reuse as effective.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Techniques 7 and 8: Bedrock prompt caching for a stable prefix, and client-side or semantic response caching for requests that repeat |
| Inputs | A stable prefix above the model cache minimum, or a request that really repeats |
| Output | Cache-read usage in place of ordinary input, or a stored answer |
| Use when | A large prefix or an identical request repeats across calls |
| Skip when | Prompts are short or unique, or a stored answer could be stale or private |
| Cost shape | Cache writes and reads are priced differently from ordinary input; hits are best-effort |

### <a id="technique-7-bedrock-prompt-caching"></a>Technique 7 — Bedrock prompt caching [Bedrock] [Strands] [LangGraph]

**What / how:** Keep stable reusable content first and dynamic content last. With Bedrock Converse, cacheable input is ordered `tools → system → messages`; place explicit `cachePoint` blocks only after an eligible cumulative prefix, or use a framework's supported automatic strategy. Bedrock documents a model-specific checkpoint minimum ranging from **512 to 4,096 tokens**, and a below-minimum checkpoint does not cache even though inference can succeed. Check the current model row; never use one universal threshold. Explicit-capable models have a maximum of **four checkpoints**. Many models support a **5-minute** TTL and some Claude models support **1 hour**; TTL resets on a successful cache hit. When checkpoints use different TTLs, longer-lived checkpoints must precede shorter-lived ones. All options depend on model/API. (AWS [cache rules and model table](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html), checked 2026-12-13.)

**Effect / measurement:** The desired effect is a change from ordinary input tokens to cache-write and cache-read usage on repeated prefixes. Compare `inputTokens`, `cacheReadInputTokens` and `cacheWriteInputTokens`; total input is their sum, with `inputTokens` excluding cached tokens. Cache writes can have a higher rate than standard input; cache reads use another rate. Calculate the whole session with the current price snapshot. The [offline example ledger](../../examples/m07_bedrock_prompt_caching/ledger.md) is a generated **approx.** simulation, not live service evidence.

**Trade-offs:** Explicit or implicit cache eligibility does not guarantee a hit. Prefix edits invalidate reuse; entries are server-local, can expire and cross-Region routing can increase writes. Batch inference does not support prompt caching. Longer-lived caching changes billing; check each model's supported TTL and rate.

**Illustrative usage fragment — not run standalone or tested as written.** `response` must come from an application request; this code makes no AWS call. The offline cache test exercises a mocked Converse flow: [example test](../../examples/m07_bedrock_prompt_caching/test_example.py) and [framework mock tests](../../tests/test_framework_mocks.py).

```python
usage = response["usage"]
uncached = usage["inputTokens"]
cache_reads = usage.get("cacheReadInputTokens", 0)
cache_writes = usage.get("cacheWriteInputTokens", 0)
total_input = uncached + cache_reads + cache_writes
```

Strands usage can be read from `result.metrics.accumulated_usage`; LangChain exposes cache counters in `AIMessage.usage_metadata["input_token_details"]` for supported integrations. The [Bedrock prompt caching lesson](../07-aws/bedrock/02-prompt-caching.md) has offline framework examples you can run.

**Quality guard:** None for answer quality: a cache hit returns the same model output for the same prefix. Guard the cost instead: check `cacheReadInputTokens` in usage (`examples/m07_bedrock_prompt_caching` tests) and that no per-user text sits before the cache point.

### <a id="technique-8-application-response-caching"></a>Technique 8 — Client-side or semantic response caching [LangGraph] [Any]

**What / how:** Cache a prior result in the application for requests whose answer remains valid and whose authorization scope is identical. Exact-key caching is appropriate only for stable repeated inputs; semantic caching requires a similarity threshold and a revalidation policy. LangGraph integrations include cache backends such as Valkey, but choose the current integration/API rather than copying an unverified example.

**Effect / measurement:** Record cache lookup cost, exact/semantic hit ratio, avoided model calls, refreshes, stale-answer incidents and end-to-end latency. Evaluate both hits and misses against the same answer-quality policy.

**Trade-offs:** Cache keys must include the model/prompt version and all answer-affecting data such as tenant, permissions and freshness version. Semantic similarity is not authorization or factual equivalence. Invalidate sensitive and mutable results; do not cache tool side effects as if they were answers.

**Runnable:** [`examples/m07_response_caching`](../../examples/m07_response_caching/README.md) applies these rules: scope-bound exact and semantic caching, a number guard, and a threshold sweep on a labelled set that counts false hits. It also includes break-even arithmetic for both prompt caching and response caching.

**Quality guard:** Sweep the similarity threshold on labelled question pairs with the number guard on (`examples/m07_response_caching`); keep only a threshold with zero wrong answers served, and scope the cache by tenant.

## 3. Template

```text
Stable prefix:
  {{shared_policy}}
  {{stable_tool_definitions}}
  {{versioned_reference_material}}
Cache only the stable prefix that meets this model's current requirements.
Per request:
  {{current_user_request}}
  {{freshness_or_authorization_context}}
```

**Where this template sits in the full request:** the block orders the request for reuse: tool definitions first, then the system prompt with the stable policy, then the messages. A cache checkpoint goes only after the stable part, and per-request text goes last. Changing anything before the checkpoint breaks the match.

## 4. Bad → good

**Bad:** Put the current date, actor identifier and retrieved customer record in a shared system prefix.

**Good:** Keep shared policy/tool schemas stable; pass identity through a trusted, authorized application field and current request data outside the reusable prefix. Cache only the exact stable portion.

Do not delete an authorization rule to make a prefix reusable. If a personalized instruction is required, keep it dynamic and accept a cache miss rather than sharing it across users.

## 5. Token and cost impact

The committed example's request-by-request **approx.** counts and simulated cache behavior are in [`examples/m07_bedrock_prompt_caching/ledger.md`](../../examples/m07_bedrock_prompt_caching/ledger.md). Use [`tools/token_budget.py`](../../tools/token_budget.py) to compare section sizes, then feed observed usage fields to [`tools/cost_model.py`](../../tools/cost_model.py) and the committed [`tools/pricing.yaml`](../../tools/pricing.yaml). These tools do not establish live hit rates. Do not compare only cached-token counts: include cache writes, ordinary input, outputs and all requests in the session.

## 6. Agentic twist

Cache stable tool schemas and policy, not private conversation state. The cache may make repeated inference cheaper without persisting user-visible messages, tool results, memory records or session state. Use an application checkpointer/session store or AgentCore Memory for persistence; see [memory vs prompt caching](../07-aws/agentcore-memory/01-memory-fundamentals-and-retrieval.md#prompt-caching-is-not-conversation-persistence).

## 7. Framework snippets

**Snippet status:** Both fragments are illustrative, depend on application-supplied values and are not tested verbatim; they make no AWS calls. Related runnable offline cache coverage is in the [Strands/LangChain mock tests](../../tests/test_framework_mocks.py) and [Converse cache example test](../../examples/m07_bedrock_prompt_caching/test_example.py); those exercise equivalent cache paths, not these exact fragments. The [Bedrock prompt caching lesson](../07-aws/bedrock/02-prompt-caching.md) has offline framework examples you can run.

**Strands — illustrative fragment, not tested as written**

```python
from strands import Agent
from strands.models import BedrockModel
from strands.models.model import CacheConfig

model = BedrockModel(model_id=model_id, cache_config=CacheConfig(strategy="auto"))
agent = Agent(model=model, system_prompt=stable_system_prompt)
```

**LangGraph / LangChain — illustrative fragment, not tested as written**

```python
from langchain.agents import create_agent
from langchain_aws.middleware.prompt_caching import BedrockPromptCachingMiddleware

agent = create_agent(
    model,
    tools=tools,
    system_prompt=stable_system_prompt,
    middleware=[BedrockPromptCachingMiddleware()],
)
```

Framework-generated cache placement depends on package versions and model/API support. Verify the pinned package behavior and inspect usage instead of assuming these snippets guarantee a cache hit.

## 8. Pitfalls

- Minimums vary by model; the official table has values from 512 to 4,096 tokens and different TTL/checkpoint support (AWS prompt-caching page, checked 2026-12-13).
- TTL resets on a successful hit; put longer-TTL checkpoints before shorter-TTL checkpoints.
- A cache point below the cumulative minimum succeeds but does not cache; counting only the local section is insufficient.
- Dynamic tools or system changes may invalidate downstream cache prefixes.
- A read/write counter is evidence of cache usage; a cache configuration alone is not.
- Cache sharing must not cross tenant or authorization boundaries.
- Prompt caching is not conversation persistence or a durable storage service.

## 9. Exercise and self-check quiz

**Exercise:** Inspect an agent request with stable policy and changing ticket data. Mark the intended stable prefix, then compare the offline cache simulation and a non-cached baseline using the existing example. Do not run live AWS calls.

<details><summary>Solution</summary>

Keep stable tool definitions and policy before the checkpoint. Move ticket IDs, timestamps and retrieved records to dynamic request content. Compare all three input usage buckets, total session tokens and eval outcomes. The offline fake provides deterministic behavior only; it does not prove a real Bedrock hit ratio.

</details>

**Quiz**

1. Every response shows `cacheWriteInputTokens` and none ever shows `cacheReadInputTokens`. Give two likely causes.
2. To save money, a team wants one cached prefix shared by all tenants, with each tenant's own instructions inside it. What is wrong with this?
3. Prompt caching is enabled, yet after the process restarts the agent has forgotten the conversation. Why, and what should hold the conversation?

<details>
<summary>Answers</summary>

1. The prefix changes between requests, for example a timestamp, a user ID or a per-user tool list sits before the checkpoint. Or the requests are further apart than the cache lifetime, or they reach a different server or Region that has no matching entry. Check that everything before the checkpoint is byte-for-byte identical, and look at the gaps between requests.
2. A shared prefix must not carry anything tenant-specific, and cache sharing must not cross tenant or authorization boundaries. Keep the shared policy and tool definitions in the cached prefix, pass tenant-specific data in the dynamic part of the request, and accept a cache miss for it. Never delete an authorization rule to make a prefix reusable.
3. A cache holds an eligible prefix for reuse. It is not conversation state, and it does not restore a session. Keep the conversation in an application checkpointer or session store, or in AgentCore Memory.

</details>
## 10. Sources

- [Amazon Bedrock prompt caching](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html) — checked 2026-12-13.
- [Strands Bedrock prompt-caching guide](https://strandsagents.com/docs/user-guide/sdk/model-providers/amazon-bedrock-prompt-caching/) — checked 2026-12-13.
- [LangChain AWS middleware guide](https://docs.langchain.com/oss/python/integrations/middleware/aws) — checked 2026-12-13.
- [Amazon Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) — pricing snapshot available in `tools/pricing.yaml`; page checked 2026-12-13.


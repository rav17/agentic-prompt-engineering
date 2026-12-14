# Response caching: exact and semantic, and when caching pays

Prompt caching makes a model call cheaper. A **response cache** skips the call by reusing an earlier answer. The saving is bigger, and so is the risk: a wrong reuse gives a real user the wrong answer. This example measures both sides on a labelled workload, where every question records which answer is correct.

| File | What it does |
|---|---|
| `cache.py` | `ResponseCache`: exact match first, then semantic match inside one scope (model, prompt version, tenant, data version), with a threshold, a time-to-live and a number guard. `cacheable()` refuses live data, actions and user-specific questions. `HashingEmbedder` (offline) and `BedrockEmbedder` (Titan Text Embeddings V2, live). |
| `break_even.py` | How many uses a prompt-cache prefix needs to pay off, from `tools/pricing.yaml`; the hit rate a response cache needs; the net saving once false hits are counted. |
| `demo.py` | Runs the workload with no cache, exact only, and semantic caches at several thresholds, with and without the number guard. |

## Run from the repository root

```bash
python -m examples.m07_response_caching.demo
python -m pytest examples/m07_response_caching -q
```

## Expected output (offline)

```text
Setting                            Model calls  Exact  Semantic  Guarded  False hits  Cost vs none
no cache                                    10      0         0        0           0            0%
exact only                                   9      1         0        0           0          -11%
semantic 0.95 + number guard                 9      1         0        0           0          -11%
semantic 0.85 + number guard                 8      1         1        1           0          -22%
semantic 0.85, no number guard               7      1         2        0           1          -32%
semantic 0.80 + number guard                 6      1         3        1           1          -43%
semantic 0.75 + number guard                 5      1         4        1           2          -53%
```

Followed by the false hits. For example, at 0.80 "Do bookings **below** 3000 USD need approval?" is answered with the "above 3000" answer. The output then shows the break-even figures (for the main model, a cached prefix pays off from its second use within the TTL).

## What the numbers show

* **A cheaper setting can be a worse one.** Each lower threshold saves more calls and serves more wrong answers. Choose the threshold from a labelled set, never by feel.
* **Wording similarity is not meaning.** On this embedder, "above **2000**" scores higher against "above 3000" than a true paraphrase does. The number guard catches that case. "**below** 3000" has the same numbers, so only a strict threshold stops it. A real embedding model scores differently, so repeat the sweep with it.
* **Scope is a safety rule, not an optimization.** Tenant B's identical question still reaches the model. So does the live status query.
* **False hits dominate the economics.** With 40% hits and 2% false hits, where each false hit costs as much as 500 model calls, the cache *loses* money. A support ticket or a wrong booking decision costs far more than a model call.

## When not to use a response cache

* Live or per-user data: request status, availability, balances.
* Any action or tool side effect: never replay a booking.
* Low repetition: lookups cost on every request, and hits must pay for them.
* Answers that depend on data you can't version: without a data version in the scope, you can't invalidate stale answers.

Use **prompt caching** instead when the questions differ but the long prefix (system prompt, tool schemas) is shared. See [`examples/m07_bedrock_prompt_caching`](../m07_bedrock_prompt_caching/README.md).

## Limits of the offline run

Answers are scripted, token counts are approximate, and `HashingEmbedder` compares character trigrams, not meaning. `BedrockEmbedder` request and response shapes are checked with botocore `Stubber`, but it has not been run live. The embedding price is not in `tools/pricing.yaml`, so the break-even functions take the lookup cost as an input.

Lesson: [B. Reuse instead of resend](../../docs/06-small-prompts-and-cost/b-reuse.md), technique 8.

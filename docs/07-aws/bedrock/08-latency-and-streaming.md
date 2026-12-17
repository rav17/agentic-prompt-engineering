# Latency and streaming: time to first token in an agent

## 1. Why it matters for agents

**In one sentence:** measure time to first token and total time on your own model, stream only validated final answers, and change one latency lever at a time.

A chat prompt makes one model call. An agent makes several, one after another, and each waits for the one before it. The person feels the sum, plus a tool call between each pair. Cost and latency often move together, but they are not the same: a change that saves tokens can leave the wait unchanged, and a faster tier can cost more. This lesson separates the two numbers a person feels, shows the levers AWS provides, and shows how to measure before you tune.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Measure Converse latency, stream with ConverseStream and try one lever at a time: fewer calls, shorter prompts, tiers |
| Inputs | A latency budget for the flow and its steps in order |
| Output | Measured time to first token and total time for each change |
| Use when | People wait on a multi-call agent |
| Skip when | The flow is a batch job nobody waits on |
| Cost shape | A faster tier can cost more, and streaming changes what people see early, not when the model finishes |

**Two numbers.** Time to first token (TTFT) is how long before anything appears. Total time is how long until the reply is finished. As a rule of thumb, a longer prompt raises TTFT because the model reads the input before it writes, and a longer answer raises total time because each token takes time. Measure both on your model instead of assuming the size of either effect. Streaming changes what the person sees early. It does not make the model finish sooner.

**Measure first.** Converse returns `metrics.latencyMs`. ConverseStream sends events as they are produced: `contentBlockDelta` for text, `messageStop` for the stop reason and a final `metadata` event with `usage` and `metrics.latencyMs`. `latencyMs` is the service's figure for the call. This lesson measures TTFT on the client, from the moment you send the request to the first content event ([ConverseStream reference](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_ConverseStream.html)). `examples/m11_latency/stream_timing.py` does it with an injectable clock.

**The levers, in the order to try them.** Do the first ones before you pay for a faster tier.

| Lever | What it changes | How |
|---|---|---|
| Fewer model calls | Total time of the whole request | Replace a model step with code when no judgement is needed. The capstone answers a status question with no model call. |
| Shorter input | TTFT on each call | Send less context; keep stable text first. See [context budget](../../05-context-engineering/context-budget.md). |
| Prompt caching | TTFT on repeated prefixes | Bedrock describes caching as a way to reduce latency and input cost for long, repeated prefixes. It is not guaranteed: check the cache fields in the response. See [prompt caching](./02-prompt-caching.md). |
| Shorter output | Total time | A length rule in the prompt and a sensible `maxTokens`. Reasoning tokens are generated before the answer and add time, so check thinking settings. |
| A smaller model for easy steps | Both | Route classification and extraction to a small model if your golden set passes. See [model choice](../../06-small-prompts-and-cost/d-model-choice.md). |
| Streaming the final answer | What the person sees early | `ConverseStream`, with permission `bedrock:InvokeModelWithResponseStream`. |
| Independent tool calls in parallel | Total time of a tool step | Run read-only calls that do not depend on each other at the same time. |
| Latency-optimized inference | Both, on a few models | Set `performanceConfig.latency` to `optimized`. AWS lists it as a preview for a short list of models (Amazon Nova Pro, Claude 3.5 Haiku and Llama 3.1 on cross-Region profiles when the page was fetched). Requests over the quota fall back to standard. Check the current model list. |
| Service tier | Priority, and cost | Set `serviceTier` to `{"type": "priority"}` for the fastest responses at a price premium, `default` for standard, or `flex` for workloads that tolerate longer waits at a discount (`reserved` is a separate capacity contract). AWS names agentic workflows and evaluations as flex candidates. The on-demand quota is shared across priority, default and flex. |

**Use streaming when** a person watches the reply and it is long enough to read as it arrives.
**Do not stream** a result that code must validate before anyone sees it: a JSON object, a booking, a refusal decision. Wait for the whole answer, validate it, then show it.

## 3. Template

Write a latency budget before you tune anything:

```text
Flow: {{flow_name}}   Who waits: {{person_or_service}}
Budget: first text within {{ttft_seconds}} s; finished within {{total_seconds}} s; measured at p{{percentile}}
Steps, in order: {{step: model_or_tool, expected_seconds}}
Streamed to the person: {{final_answer_only}}   Not streamed: {{validated_outputs}}
Levers tried, with the measured change: {{lever: seconds_saved}}
Tier: {{standard_priority_or_flex}} because {{reason}}
```

**Where this template sits in the full request:** the budget is a design record and not prompt text. It lists the steps and levers for one flow. What it changes lives in request fields such as the tier and the output cap, in the number of calls your loop makes, and in which text is streamed to the person.

## 4. Bad → good

**Bad:** The team sees a slow agent and switches every call to the priority tier. The bill rises. The wait barely changes, because the agent makes five sequential model calls and two of them are for steps code could do.

**Good:**

1. Time one request end to end and list its steps, as in the snippet below.
2. Remove or merge steps: use code for the routing that needs no judgement, and drop a model step whose output code replaces anyway.
3. Shorten what remains: a stable prefix first, a length rule, a smaller model for the easy steps.
4. Stream the final text.
5. Only then compare a faster tier, with a measurement before and after.

**What changed:** each change was measured, the cheapest lever came first, and the tier was a last step with evidence.

## 5. Token and cost impact

Latency levers have different cost effects:

| Lever | Cost effect |
|---|---|
| Fewer calls, shorter input and output, a smaller model | Lowers cost and latency together |
| Prompt caching | Lowers cost when it hits. A cache write can cost more than a normal input token, so check the cache fields. |
| Streaming | No change in tokens. Your application holds a connection open for longer. |
| Priority tier | Raises cost for lower latency. |
| Flex tier | Lowers cost for higher latency. |
| Latency-optimized inference | Can have its own price. See the [pricing page](https://aws.amazon.com/bedrock/pricing/). |

This lesson quotes no prices. Measure with real usage fields, and set a latency budget next to the cost ceiling from the [customer cost estimate](../../06-small-prompts-and-cost/customer-cost-estimate.md).

## 6. Agentic twist

- **Serial chains add up.** The capstone's submit path runs a classify call, an extract call, a plan call and a report call, with three tool calls between the plan and the report. The offline demo shows 4 model calls and 5 Gateway calls for one request and its approval. Each is a round trip. Ask of every step: does a model need to do this?
- **The plan call is a candidate to remove.** In the capstone, code checks the model's plan and replaces it with the default when it is wrong, so the call buys little. Test whether the golden set still passes without it before you drop it.
- **Independent reads can overlap.** `check_availability`, `search_flights` and `search_hotels` do not depend on each other, so they can run at once. The capstone runs them in order because its trajectory check and its call counter expect that order; changing it means changing both.
- **Stream only what is safe.** Stream the final natural-language summary. Do not stream tool results or text that might contain injected instructions straight to a user interface.
- **Approval waits are not model latency.** A pending booking can wait days. Keep that wait out of any budget for the model, and keep the state outside the session, as the capstone does.
- **Cold starts.** A new Runtime session starts a new environment, so reusing a session ID within its idle window avoids that cost. See [Runtime cost and lifecycle](../agentcore-runtime/01-runtime-cost-and-lifecycle.md).

## 7. Framework snippets

**Runnable offline:** time a stream and check it against a budget. The pacing is scripted on a fake clock, so the numbers show how the function works and are not a measurement of any model.

```python
from examples.m11_latency.stream_timing import check_budget, compare_waits, scripted_stream, time_stream
from tools.mocks import FakeClock

clock = FakeClock()
answer = "Booking proposed: 1 welder, Pune to Houston, 4 nights, 1810 USD. A coordinator must approve."
events = scripted_stream(
    answer, chunk_chars=12, clock=clock, first_token_s=0.8, seconds_per_chunk=0.05, output_tokens=24
)
timing = time_stream(events, clock)  # use time.perf_counter and a real stream to measure for real
print("scripted pacing: first text", timing.ttft_s, "s, done", round(timing.total_s, 2), "s")
print(compare_waits(timing))
print(check_budget(timing, max_ttft_s=0.5, max_total_s=2.0))
```

It printed `scripted pacing: first text 0.8 s, done 1.2 s`, then the two waits (`0.8` streaming and `1.2` not), a saving of `0.4`, and `['time to first token 0.80s is over 0.50s']`.

**Runnable offline:** count the sequential steps in one capstone request, as step 1 of the "bad to good" list.

```python
from capstone.aws.demo import run

result = run("strands")
print("model calls:", result["approve"]["model_calls"])
print("gateway calls:", result["gateway_calls"])
```

It printed `model calls: 4` and `gateway calls: ['check_availability', 'search_flights', 'search_hotels', 'book_travel', 'book_travel']`.

**Illustrative only, not run against AWS:** streaming with each framework, and from a Runtime entry point. Strands' `stream_async` and LangGraph's `stream_mode="messages"` were run offline against the fake client and yield text chunks; the Runtime SDK handles an async generator as a streamed response. Check the SDK documentation for the event format you must handle.

```python
# Strands: events with a "data" key carry text
async for event in agent.stream_async(prompt):
    if "data" in event:
        yield event["data"]

# LangGraph / LangChain: message chunks as the model produces them
for chunk, _metadata in graph.stream(inputs, config, stream_mode="messages"):
    print(chunk.text, end="")


# AgentCore Runtime entry point
@app.entrypoint
async def invoke(payload, context):
    async for event in agent.stream_async(payload["prompt"]):
        if "data" in event:
            yield event["data"]
```

In this repository live mode refuses streaming calls, because their token usage cannot be metered by `tools/live_budget.py`. Test streaming offline, and time a live stream with your own client in a sandbox account.

## 8. Pitfalls

- **Tuning before measuring.** Without a baseline you cannot tell a gain from noise. Measure p50 and p95 over many requests, not one.
- **Mistaking streaming for speed.** The total time is the same. Only the first text arrives sooner.
- **Streaming output that code must validate.** A half-finished JSON object is not usable.
- **Buying a tier to hide a design problem.** Five serial calls stay five calls on any tier.
- **Reading quota as capacity.** The priority, default and flex tiers share one on-demand quota. Heavy flex traffic can use up the room your priority traffic needs.
- **Trusting a preview.** Latency-optimized inference is documented as a preview for a short list of models. Check availability and behavior before you depend on it.
- **Parallel calls that break a counter or an order.** Check that call caps, audit logs and trajectory checks are safe for concurrent calls first.
- **Forgetting the client.** A slow network, a large image or a slow database can cost more than the model. Time the whole path.

## 9. Exercise and self-check quiz

**Exercise:** Take the capstone request from the second snippet. List its steps in order and mark each as model or tool. Choose two changes that cut the wait without lowering quality, say how you would measure each and what would make you reject it.

<details>
<summary>Suggested solution</summary>

* **Steps:** classify (model), extract (model), plan (model), `check_availability`, `search_flights`, `search_hotels` (tools), report (model); then a second `book_travel` after approval.
* **Change 1:** drop the plan call and use the default plan. Measure p50 and p95 total time and the golden-set pass rate before and after. Reject it if a case that relied on a corrected plan now fails.
* **Change 2:** run the three read-only tools at once. Measure the tool-phase time. Reject it if the call cap or the trajectory score breaks, or if the tools rate-limit under concurrency.
* Optional: route classify to a small model, and reject it if classification accuracy on your golden set drops.

</details>

**Quiz**

1. Your reply takes 6 seconds. After you turn on streaming, the first text appears at 1.5 seconds and the last at 6 seconds. Did streaming make the model faster?
2. A step produces a JSON booking that code must validate. Should you stream it to the user?
3. Your flow is a nightly batch of 5,000 evaluation runs with no person waiting. Which service tier is worth testing first, and what do you check?

<details>
<summary>Answers</summary>

1. No. The total is unchanged at 6 seconds. The person sees text at 1.5 seconds instead of 6, so it feels faster for a reply someone reads as it arrives.
2. No. Wait for the whole output, validate it, then show the result. A partial object cannot be checked and could show a booking that later fails validation.
3. The flex tier. AWS describes it as a discount for workloads that tolerate longer processing and names evaluations and agentic workflows. Check that the model supports it, that jobs finish within your window, and what share of your shared on-demand quota the batch uses.

</details>

## 10. Sources

- [ConverseStream](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_ConverseStream.html) and [ConverseStreamMetrics](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_ConverseStreamMetrics.html) - fetched 2026-12-17 (confirmed: the event types, the final `metadata` event with `usage` and `metrics.latencyMs`, the `performanceConfig` and `serviceTier` request fields, the `bedrock:InvokeModelWithResponseStream` permission).
- [ConverseMetrics](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_ConverseMetrics.html) - fetched 2026-12-17 (confirmed: `latencyMs` in a non-streaming response).
- [Optimize model inference for latency](https://docs.aws.amazon.com/bedrock/latest/userguide/latency-optimized-inference.html) - fetched 2026-12-17 (confirmed: preview status, the `performanceConfig.latency` setting, the model list on the page, fallback to standard over quota). Model support changes; re-check before use.
- [Service tiers for optimizing performance and cost](https://docs.aws.amazon.com/bedrock/latest/userguide/service-tiers-inference.html) - fetched 2026-12-17 (confirmed: the four tiers, `service_tier` values, the shared on-demand quota, and the `ServiceTier` and `ResolvedServiceTier` metrics).
- [Prompt caching for faster model inference](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html) - fetched 2026-12-17 (confirmed: caching reduces latency and input cost for repeated prefixes, with no guarantee of a hit).
- Strands `Agent.stream_async` and LangChain `stream_mode="messages"` - run offline against the fake client on 2026-12-17; the `BedrockAgentCoreApp` handling of async generators was confirmed by reading the installed `bedrock-agentcore` 1.30.0 source, not by a deployed call.

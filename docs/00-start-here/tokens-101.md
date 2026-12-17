# Tokens 101: what enters the bill

## 1. Why it matters for agents

**In one sentence:** a call is billed for the whole request it carries, so count input, output, cache reads and cache writes per call and look for the part that repeats or grows.

You pay for, and are limited by, the tokens a model reads and writes. The message a person types is a small part of that. In the worked example below, a user types three short messages (24 tokens, approx.) and the model reads 1,850 input tokens across 5 calls. An agent builder who only looks at the chat window will optimize the wrong thing.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | A per-call ledger of input, output, cache read and cache write tokens |
| Inputs | One captured agent run and a counting method labeled approx. or real |
| Output | Input per call, the fixed share of all input and the largest growing part |
| Use when | You are about to optimize cost or latency |
| Skip when | You make one short call; a one-line count is enough |
| Cost shape | Fixed parts are re-sent on every call, so their share grows with the number of calls |

Start with four ideas.

**A token is a piece of text, not a word.** A model splits text into tokens: whole short words, parts of long words, punctuation, chunks of numbers. A common rule of thumb for English is about 4 characters per token. Code, numbers, URLs and other languages often split differently. Each model family has its own tokenizer, so the same text can have different counts on different models. AWS says this about its token-counting API: counting is model-specific, and the count returned matches what would be charged for the same input ([count tokens](https://docs.aws.amazon.com/bedrock/latest/userguide/count-tokens.html), fetched 2026-12-13). This library's offline counter uses the 4-characters rule plus 3 tokens of overhead per message, and labels every result **approx.**

**Four numbers describe one call.**

| Number | What it is | Bedrock Converse field |
|---|---|---|
| Input | Everything you send: system prompt, tool definitions, conversation, tool results, new message | `usage.inputTokens` |
| Output | What the model writes back, including the text of a tool call | `usage.outputTokens` |
| Cache read | Input served from a cache of an earlier identical prefix | `usage.cacheReadInputTokens` |
| Cache write | Input stored in the cache for later calls | `usage.cacheWriteInputTokens` |

When caching is used, `inputTokens` leaves out the cached part. Total input is the sum of the three input numbers. Input, cache reads and cache writes can have different prices, so track them separately. See [Converse and CountTokens](../07-aws/bedrock/01-converse-and-counttokens.md) and [prompt caching](../07-aws/bedrock/02-prompt-caching.md).

**The model does not remember. Your application resends.** With the Converse API you pass the conversation in the `messages` field on every call, and the system prompt and tool definitions go along with it. Agent frameworks do this for you, which is why it is easy to miss. The consequence is the main idea of this lesson: **a call costs the whole request, not the new message.**

**Context is limited, and more is not always better.** Each model can handle a limited amount of text per request. Anthropic's engineering team also describes a quality effect: as the amount of text in context grows, a model's ability to recall details from it can fall, so context should be treated as a finite resource ([Anthropic, fetched 2026-12-13](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents)). See [context is a budget](../05-context-engineering/context-budget.md).

**Three ways to get a count**

| Method | Real or approx. | Needs AWS? |
|---|---|---|
| `tools.tokens.approx_tokens` and `tools.token_budget` | approx. | No |
| `CountTokens` API on the model you will use | real for that model, input only | Yes. AWS states it incurs no charge, and it needs `bedrock:CountTokens` permission |
| `usage` in the response of a real call | real, input and output | Yes, and the call is billed |

**A count is not a cost.** To get money you also need the model, the Region, the pricing tier, how the cache was used, and current prices. This library keeps prices in `tools/pricing.yaml` and never in lesson text. See [pricing sources](../reference/pricing-sources.md).

## 3. Template
Use this worksheet for any agent. Fill it from one captured request, once at the start and again after each change.

```text
Agent: {{agent_name}}     Model: {{model_name}}     Counting method: {{approx_or_real}}
Model calls per user task: {{calls_per_task}}

Per call:
| Call | What arrived | Input tokens | Output tokens | Running input total |
|------|--------------|-------------:|--------------:|--------------------:|
| 1    | {{event_1}}  | {{in_1}}     | {{out_1}}     | {{total_1}}         |
| 2    | {{event_2}}  | {{in_2}}     | {{out_2}}     | {{total_2}}         |

Fixed part (sent every call): system {{system_tokens}} + tools {{tool_tokens}} = {{fixed_tokens}}
Fixed part share of all input: {{fixed_tokens}} x {{calls_per_task}} / {{total_input}} = {{fixed_share}}
Largest growing part: {{history_or_tool_results}}
First change to try: {{one_change}}   Quality check that must still pass: {{quality_check}}
```

Notes on the placeholders:
- `{{approx_or_real}}`: write which one. Never mix them in one table.
- `{{calls_per_task}}`: count model calls, not user messages. A tool call is a model call.
- `{{fixed_share}}`: a high share points to the system prompt and tool definitions. A growing share of history points to trimming or summarizing.
- `{{quality_check}}`: decide it before you change anything.

**Where this template sits in the full request:** the worksheet is not prompt text and never goes to the model. You fill it from the usage fields of each response or from tools.token_budget, and it describes the request your application already sends.

## 4. Bad -> good
**Bad (a common mental model):**
```text
The user typed 24 tokens across the conversation, so this is a cheap conversation.
```

**Good (look at what was actually sent).** A small support agent for a camping shop has a system prompt, two tools, and three user messages. One answer needs the order tool, one needs the policy tool. The table comes from the [runnable example](../../examples/m00_request_anatomy/README.md), with the model's replies scripted.

| Call | What arrived | Input (approx.) | Output (approx.) | Running input total |
|---:|---|---:|---:|---:|
| 1 | User asks about an order | 275 | 9 | 275 |
| 2 | Order tool result arrives | 321 | 19 | 596 |
| 3 | User asks about returns | 358 | 11 | 954 |
| 4 | Policy tool result arrives | 433 | 19 | 1,387 |
| 5 | User says "Thanks, that's all." | 463 | 4 | 1,850 |

**What changed in the picture:**
- Five model calls, not three, because each tool use is another call.
- The fixed part (system prompt 132 + tool definitions 133 = 265 tokens) is 96% of call 1 and still 57% of call 5.
- The final "Thanks" message is 8 tokens of new text, yet call 5 sends 463 input tokens. That is more than the policy call before it, because the whole conversation travels with it.
- The user typed 24 tokens of text in total. The model read 1,850.

## 5. Token and cost impact
These counts come from `tools.tokens` (offline **approx.**). No model or price is assumed, so there are no dollar figures here.

| Measure | Value (approx.) |
|---|---:|
| Input tokens over 5 calls | 1,850 |
| Output tokens over 5 calls (scripted replies) | 62 |
| Fixed part (system + tools) | 265 |
| Fixed part sent 5 times | 1,325 (72% of all input) |
| Text the user typed | 24 |

Costs scale like this. For each kind of token, `cost = tokens x rate`, and you add the kinds together. With the usual structure of a tool loop, input is repeated and output is not, so input is often the larger count even when each output token is priced higher. Check the rates in [pricing sources](../reference/pricing-sources.md) and do not assume.

What a change is worth, in this example: removing 40 tokens from the system prompt saves 40 x 5 = 200 input tokens, about 11% of 1,850, because every call carries it. Removing 40 tokens from the middle of the conversation saves less, because it only appears in later calls. The fixed part is stable, which makes it the natural candidate for caching.

**Quality guard.** A smaller count only helps if answers stay right. Before and after any trimming, run the same set of questions and compare accuracy, tool choice and refusals. See [golden datasets](../09-evaluation-and-safety/03-golden-datasets.md).

## 6. Agentic twist
- **Tool loops multiply calls.** One user message that needs two tools means three model calls. Each call resends everything before it.
- **Tool results stay in history.** The 61-token policy result at call 4 becomes part of the 190-token history at call 5. Long tool results are re-sent on every later call. See [tool results](../04-agentic-prompt-design/tool-results-pagination-errors.md).
- **Memory adds to the fixed or the growing part.** Retrieved memories placed in the request count on every call they appear in. See [structured notes and memory](../05-context-engineering/structured-notes-memory.md).
- **Multi-agent flows.** Each agent has its own fixed part, and a hand-off passes tokens from one to the next. See [multi-agent prompts](../04-agentic-prompt-design/multi-agent-prompts.md).
- **Caching targets the fixed part.** A stable prefix (tools, then system prompt) can be cached where the model supports it, but a hit is not guaranteed. Anything that changes per call, such as a timestamp, must not go in that prefix.
- **Tool results are data.** A large tool result is also a place where hidden instructions can arrive. Treat it as evidence, not as a command. See [prompt injection](../09-evaluation-and-safety/04-prompt-injection.md).

## 7. Framework snippets
**Runnable offline (I ran this from the repository root):** print the input size of each call in the example conversation.

```python
from examples.m00_request_anatomy.request_anatomy import conversation_calls

running = 0
for call in conversation_calls():
    running += call.input_tokens
    print(call.number, call.input_tokens, running)
```

It printed `1 275 275`, `2 321 596`, `3 358 954`, `4 433 1387` and `5 463 1850`, which matches the table above.

**Runnable offline:** turn Converse `usage` numbers into total input. The `usage` dictionary here is hand-written to show the shape, not output from a real call.

```python
def total_input_tokens(usage: dict[str, int]) -> int:
    """inputTokens leaves out cached tokens, so add the cache read and write counts."""
    return (
        usage.get("inputTokens", 0)
        + usage.get("cacheReadInputTokens", 0)
        + usage.get("cacheWriteInputTokens", 0)
    )


usage = {"inputTokens": 40, "outputTokens": 12, "cacheReadInputTokens": 400, "cacheWriteInputTokens": 0}
print(total_input_tokens(usage))
```

It printed `440`.

**Illustrative only, not run in CI:** where each framework reports usage. Setup, model configuration and credentials are omitted. Field locations follow the [Strands guide](../08-frameworks/strands/guide.md) and [LangGraph guide](../08-frameworks/langgraph/guide.md); confirm them against your pinned versions.

```python
# Strands Agents
result = agent("Where is my order A-1042?")
print(result.metrics.accumulated_usage)
```

```python
# LangChain / LangGraph: usage is on each AIMessage
reply = model.invoke(messages)
print(reply.usage_metadata)
```

## 8. Pitfalls
- **Counting only the visible message.** The system prompt, tools and history are the larger part.
- **Counting user messages, not model calls.** A tool call is another call.
- **Treating an approximation as a bill.** Use `CountTokens` or response `usage` for real numbers, and current rates for money.
- **Mixing approximate and real counts in one table.** Label which is which.
- **Forgetting output.** Long answers, long tool-call arguments and thinking all cost output tokens.
- **Trimming first and measuring later.** Capture a baseline request first, or you will not know whether a change helped.
- **Cutting what the model needs.** A shorter prompt that drops a rule can raise errors, which costs more than it saved.
- **Putting changing text in a cacheable prefix.** A timestamp near the top defeats caching.

## 9. Exercise and self-check quiz
**Exercise:** Run `python -m examples.m00_request_anatomy.request_anatomy`. Then edit `SYSTEM` in the example to remove one rule. Predict the new total before you run it, then run it. Explain any difference between your prediction and the result.

<details>
<summary>Suggested solution</summary>

Removing rule 3 ("Answer in at most 3 sentences...") takes out 21 tokens (approx.). Every call carries the system prompt, so each of the 5 calls drops by 21 and the total drops by 105, from 1,850 to 1,745. I measured this on the example. Your number will differ if you remove a different rule, and can be off by a token or two because the counter rounds each text block up. If the difference is much larger, you probably also removed text that appears elsewhere, or changed the number of calls. The point is that a change to the fixed part is multiplied by the number of calls, while a change to one message is not.

Also check what the cut cost you. Rule 3 limits answer length, so removing it can lengthen every reply, which raises output tokens. Count both.

</details>

**Quiz**
1. An agent's average user message is 20 tokens, yet the provider reports about 1,500 input tokens per call. Name three things that could account for the difference.
2. A tool result of 300 tokens arrives with call 2 of a 6-call task and stays in the history. A teammate proposes cutting it to nothing. Roughly how many input tokens would that save, and why is the answer not 300?
3. Your usage report shows `inputTokens: 50` and `cacheReadInputTokens: 900`. A colleague says the request had 50 input tokens. What is wrong with that, and what is the total?

<details>
<summary>Answers</summary>

1. The system prompt, the tool definitions, earlier conversation turns, earlier tool results and any retrieved memory or documents sent with each call.
2. About 1,500 input tokens (300 tokens x the 5 calls that carry it, calls 2 to 6). It is not 300 because the result is part of the input of its own call and is then resent on every later call. It would not change call 1. In practice you would keep a short preview and an id, not nothing.
3. `inputTokens` leaves out cached input. The total is 50 + 900 = 950 input tokens, plus any cache-write tokens. The cached part may be billed at a different rate, so keep the numbers separate.

</details>

## 10. Sources
- [Amazon Bedrock: count tokens](https://docs.aws.amazon.com/bedrock/latest/userguide/count-tokens.html) - fetched 2026-12-13. Used for: CountTokens incurs no charge, counting is model-specific, and the returned count matches what would be charged.
- [Amazon Bedrock: conversation inference (Converse)](https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference.html) - fetched 2026-12-13. Used for: the `messages` array carrying the conversation, and the `usage` fields `inputTokens`, `outputTokens` and `totalTokens`.
- [Anthropic: Effective context engineering for AI agents](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents) - fetched 2026-12-13. Used for: context as a finite resource and recall falling as context grows.
- This library's [verification log](../reference/verification-log.md) for the cache fields (`inputTokens` excludes cached tokens; three billing rates), checked on 2026-12-12, and [Converse and CountTokens](../07-aws/bedrock/01-converse-and-counttokens.md).
- [Strands Agents: Amazon Bedrock provider](https://strandsagents.com/latest/documentation/docs/user-guide/concepts/model-providers/amazon-bedrock/) and [LangChain agents](https://docs.langchain.com/oss/python/langchain/agents) - fetched 2026-12-13 (confirmed: `BedrockModel`, `cache_config`, `guardrail_latest_message`, and the note that Bedrock reserves input plus `max_tokens` against the quota; `create_agent` with the `model`, `tools` and `system_prompt` parameters; other claims on the page not individually re-checked).

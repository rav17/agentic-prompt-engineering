# Context is a budget: measure it by section

## 1. Why it matters for agents

**In one sentence:** fill in a per-section token worksheet before the agent runs, find the largest section and the biggest jump, and give every section an owner and a lever.

An agent does not send one prompt. It sends a request on every step of its loop, and each request carries the system prompt, the tool schemas, the memory, the whole history so far, anything retrieved, and the newest message. The newest message is usually the smallest part. If you only look at the question the user typed, you will miss the section that actually drives size, speed and cost, and you will not see the step where the request grows past what the model handles well.

A context budget is a table that lists every section, what it costs per call, and how much room is left. You fill it in before the agent runs, and you check it against real usage after.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | A ledger of system, tools, memory, history, retrieved, user and output tokens for each call |
| Inputs | A captured request or a spec, and an input budget per call |
| Output | Headroom, the largest section, the biggest jump and a lever per section |
| Use when | An agent has tools, runs many steps or keeps memory |
| Skip when | The agent makes one short call; a single `approx_tokens` check is enough |
| Cost shape | Counts are approx. offline; confirm important numbers with CountTokens |

Treat the model's input as a fixed amount of space that you allocate. The course material makes the same point about prompt size: every model has a limit, so you act as an editor who decides what earns a place. In an agent, that editing is repeated on every call.

**The sections to track** (they match the sections in `tools/token_budget.py`):

| Section | Changes between calls? | Typical owner |
|---|---|---|
| `system` | No | You (policy, rules, role) |
| `tools` | Rarely | You (one schema per tool) |
| `memory` | Per user or per turn | Memory retrieval |
| `history` | Grows every call | The loop |
| `retrieved` | Per question | RAG or a search tool |
| `user` | Every call | The user, or a tool result |
| `output` | Every call | The model (reserve room for it) |

**Three questions the budget answers**

1. **Which section is largest right now?** That is where a saving is possible.
2. **Which sections repeat on every call?** Those are paid again on each step. They are candidates for [prompt caching](../07-aws/bedrock/02-prompt-caching.md) if they are stable.
3. **Which step makes the biggest jump?** Large tool results and big retrievals show up as one sudden step, not as slow growth.

**Use it when** an agent has tools, runs more than a few steps, or keeps memory. **Skip the detailed ledger when** you have a single short call. Then the one-line `approx_tokens` check is enough.

Counts here come from an offline estimate (about 4 characters per token). They are good for comparing sections and spotting jumps. They are not exact for any model. When the number matters, count with the model's own tokenizer or the Converse `CountTokens` operation, as described in [Converse and CountTokens](../07-aws/bedrock/01-converse-and-counttokens.md), and compare the two.

## 3. Template
Copy this worksheet into the design doc of an agent. Fill it in once from a captured request, then again after each change.

```text
Agent: {{agent_name}}      Model: {{model_id}}      Context limit: {{context_limit_tokens}}
Planned calls per task: {{calls_per_task}}        Budget for input per call: {{input_budget_tokens}}

| Section   | Tokens (approx.) | Repeats every call? | Can it be cached? | Lever if too large |
|-----------|-----------------:|---------------------|-------------------|--------------------|
| system    | {{n}}            | {{yes/no}}          | {{yes/no}}        | {{lever}}          |
| tools     | {{n}}            | {{yes/no}}          | {{yes/no}}        | {{lever}}          |
| memory    | {{n}}            | {{yes/no}}          | {{yes/no}}        | {{lever}}          |
| history   | {{n}}            | grows               | no                | {{lever}}          |
| retrieved | {{n}}            | {{yes/no}}          | {{yes/no}}        | {{lever}}          |
| user      | {{n}}            | no                  | no                | {{lever}}          |
| input total | {{sum}}        |                     |                   |                    |
| output reserved | {{max_output_tokens}} |             |                   |                    |

Headroom = {{context_limit_tokens}} - input total - output reserved = {{headroom}}
Largest section: {{section}}        Biggest single jump: call {{k}} (+{{n}})
Largest tool result allowed: {{max_tool_result_tokens}}
Quality check that must still pass after any cut: {{golden_set_name}}
```

Notes on the placeholders:
- `{{input_budget_tokens}}`: pick a number below the model's real limit, so there is room for the output and for a surprise tool result. A budget that equals the limit is not a budget.
- `{{max_tool_result_tokens}}`: set this in the tool, not in the prompt. A tool that can return any amount will eventually return too much.
- `{{lever}}`: write the lever in the table (cap it, cache it, retrieve it later, compact it, move it to a worker). An empty cell means nobody owns that section.
- `{{golden_set_name}}`: every cut needs a test that proves nothing needed was lost. See [golden datasets](../09-evaluation-and-safety/03-golden-datasets.md).

**Where this template sits in the full request:** the worksheet is a design document and not prompt text. The ledger it records comes from the real request your application sends: system and tools form the stable prefix, while memory, history, retrieved text and the user message form the part that changes. Put the budget and the tool-result cap in code next to the loop.

## 4. Bad -> good
**Bad:** a design note written from the user's side only.

```text
Refund requests are one or two lines long, so every call is cheap. No budget needed.
```

This note sees only the `user` row. It cannot predict that one order lookup will push a call from about 500 tokens to about 2,500.

**Good:** the worksheet, filled in for the support agent in the [runnable example](../../examples/m05_context_budget/README.md) (counts are real output of that script, **approx.**):

```text
Agent: order-support     Context limit: {{from your model card}}     Planned calls per task: 10
Budget for input per call: 2,500

| Section   | Call 1 | Call 3 | Call 4 | Call 10 | Repeats? | Lever |
|-----------|-------:|-------:|-------:|--------:|----------|-------|
| system    | 119    | 119    | 119    | 119     | yes      | keep short, cache if long enough |
| tools     | 285    | 285    | 285    | 285     | yes      | keep three tools, short descriptions |
| history   | 0      | 110    | 2,100  | 2,365   | grows    | compact or offload tool results |
| user      | 34     | 1,943  | 11     | 12      | no       | cap the tool result size |
| input total | 438  | 2,457  | 2,515  | 2,781   |          | |

Largest section: tools at call 1, the pending tool result at call 3, history from call 4.
Biggest single jump: call 3 (+1,961).
Call 4 is over the 2,500 budget by 15, call 10 by 281.
```

**Illustrative reading of the worksheet** (hand-written, not model output):
- The first two calls are small, so average cost per call tells you nothing. The risk sits in one step.
- The tool result enters as the `user` section at call 3, then moves into `history` and stays there for the other seven calls.
- The fix belongs to the tool result (cap it or return an index), not to the system prompt, which is only 119 tokens.

**What changed:**
- The bad note predicts size from the latest message. The worksheet measures every section and shows that history, not the question, takes 83% of the input at call 4.
- The worksheet names a lever per section and a test, so the next person knows what to try and how to check it.
- The jump at call 3 becomes a design input ("cap tool results") and not a surprise in production.

## 5. Token and cost impact
All numbers below were produced by `python -m examples.m05_context_budget.context_budget` and by `python -c` calls into that module, which use `tools.token_budget.ledger_from_spec`. They are offline **approx.** counts (about 4 characters per token), not a bill. No model price is assumed.

**Per-call input growth.** One system prompt, three tool schemas, ten user turns, one 58-line tool result at call 3.

| Call | system | tools | history | pending user | Input total |
|---:|---:|---:|---:|---:|---:|
| 1 | 119 | 285 | 0 | 34 | 438 |
| 2 | 119 | 285 | 67 | 25 | 496 |
| 3 | 119 | 285 | 110 | 1,943 | 2,457 |
| 4 | 119 | 285 | 2,100 | 11 | 2,515 |
| 5 | 119 | 285 | 2,144 | 11 | 2,559 |
| 6 | 119 | 285 | 2,178 | 19 | 2,601 |
| 7 | 119 | 285 | 2,246 | 15 | 2,665 |
| 8 | 119 | 285 | 2,284 | 24 | 2,712 |
| 9 | 119 | 285 | 2,327 | 12 | 2,743 |
| 10 | 119 | 285 | 2,365 | 12 | 2,781 |

What the table shows:
- Session input is **21,967** tokens (approx.) for ten calls, though the user's nine typed messages total only about 136 tokens (approx.).
- The stable part (system and tools, 404 tokens) is sent ten times, 4,040 tokens in all. That is 18% of the session, so it is a smaller target than it looks.
- One tool result (1,940 tokens) is paid for in calls 3 through 10, eight calls in all. Its first appearance is the `user` row at call 3. After that it sits in `history`.
- The jump into call 3 is +1,961. Every other step adds between 31 and 64 tokens.

**Prompt caching check.** The stable prefix here is 404 tokens. `tools/token_budget.py` assumes a 512-token minimum cacheable prefix by default (`DEFAULT_MIN_CACHE_TOKENS`), so under that assumption this prefix is too small to cache. Look up the minimum for your model before you plan around caching.

**Quality guard.** Do not accept a smaller budget until a test proves the agent still does the task. For this agent, replay a golden conversation and assert that the final answer still names order B-7731, the amount, and the original-payment-method rule.

## 6. Agentic twist
- **Budget per call, not per task.** The loop grows the request each step, so check headroom before every call. A task that starts at 438 tokens can reach a limit at step 30.
- **Enforce limits in code.** The tool truncates its own output. The loop compacts or stops when `headroom < 0`. A sentence in the prompt asking the model to "be brief" does not control input size.
- **Log the ledger.** Record the per-section tokens for every call in your traces. Compare the estimate with the usage that the model response reports (see the framework snippets).
- **Memory has two budgets.** With [AgentCore Memory](../07-aws/agentcore-memory/01-memory-fundamentals-and-retrieval.md), short-term events hold the raw history and long-term records are retrieved into the `memory` section. Count what you retrieve, not what is stored. See [AgentCore Memory in module 06](../06-small-prompts-and-cost/f-agentcore-memory.md).
- **Multi-agent flows add budgets.** Each worker has its own ledger. A lead agent that receives five worker reports of 1,500 tokens each has 7,500 tokens of `history` before it writes a word. See [multi-agent prompts](../04-agentic-prompt-design/multi-agent-prompts.md).
- **Tool results are data.** A large result is also an attack surface. Cap it, and do not let text inside it change your rules. See [prompt injection](../09-evaluation-and-safety/04-prompt-injection.md).

## 7. Framework snippets
**Runnable offline:** [`examples/m05_context_budget`](../../examples/m05_context_budget/README.md) builds a request spec for each call, reuses `tools.token_budget`, flags the largest section and prints headroom. I ran it and its six tests.

```bash
python -m examples.m05_context_budget.context_budget
python -m pytest examples/m05_context_budget -q
```

The core is small. `build_spec` is in the example. `ledger_from_spec` comes from `tools.token_budget`.

```python
from examples.m05_context_budget.context_budget import call_ledger, format_ledger

ledger = call_ledger(4)            # the ledger for model call 4
print(format_ledger(ledger, budget=2500))   # flags "largest" and prints headroom
```

In `format_ledger`, the `budget` is the total you allow for input plus the reserved output, so headroom is `budget - input - output`.

For a spec file, the library CLI does the same and exits with code 1 when the input is over budget. I ran it on the caching example spec with `--budget 100` and it printed `over budget` and exited with code 1.

```bash
python -m tools.token_budget examples/m07_bedrock_prompt_caching/spec.yaml --budget 100
```

**Illustrative only, not run in CI:** compare your estimate with the usage your framework reports. Setup, model and credentials are omitted. Field locations follow the repository framework guides, so confirm them against your pinned versions.

```python
# Strands Agents: per-run usage, including cache fields (see the Strands guide)
usage = result.metrics.accumulated_usage

# LangChain / LangGraph: usage on the AI message (see the LangGraph guide)
usage = ai_message.usage_metadata
```

Log `usage` next to your estimated ledger. If the two differ a lot, trust the usage and adjust the estimate. See the [Strands guide](../08-frameworks/strands/guide.md) and the [LangGraph guide](../08-frameworks/langgraph/guide.md).

## 8. Pitfalls
- **Budgeting the visible prompt only.** Tool schemas, memory and history are the usual bulk. Count every section.
- **Treating the estimate as exact.** The offline count is about 4 characters per token. Code, JSON and non-English text often count differently. Check against real usage.
- **Budget equal to the limit.** Leave room for the output and for one larger tool result than you expected.
- **Cutting without a test.** Smaller is only better if the agent still gets the answer right. Keep a golden set.
- **Prompt rules are not security.** Enforce size caps and permissions in the application and in each tool.

## 9. Exercise and self-check quiz
**Exercise:** Run the example. Then change `submit_refund` so its description is 40 words longer (edit `TOOLS` in `context_budget.py`) and rerun. Report how many tokens per call and per ten-call session the change adds. Then decide whether it is worth it, and write down the test you would run.

<details>
<summary>Suggested solution</summary>

Forty words are roughly 55 to 65 tokens (approx.), and the tool schema is sent on every call. When I tested a 33-word addition, it added 46 tokens to every call and 460 to the ten-call session, so expect roughly 550 to 650 for 40 words. The tests in the example still pass, because they check structure and not exact counts.

Whether it is worth it depends on behavior. If the extra text fixes real wrong-tool errors (for example calling `submit_refund` before confirmation), it can pay for itself. If it only restates the name of the tool, drop it. Test with a golden set that includes a case where the customer has not yet confirmed, and assert that the agent asks for confirmation instead of calling the tool. Compare tool-call accuracy and total tokens before and after.

</details>

**Quiz**
1. A teammate says: "The user's message is 12 tokens, so the call costs about 12 tokens." Using the table in section 5, name two sections that make this wrong at call 10.
2. Your agent's input is 2,100 tokens at call 5 and 2,140 at call 6, but 4,900 at call 7. What is the first thing you check, and where would you fix it?
3. A colleague proposes to raise the input budget to the full context limit "to be safe". Give two reasons this is not safe.

<details>
<summary>Answers</summary>

1. `history` (2,365) and `tools` (285) or `system` (119). All three are re-sent on call 10. Together they are 2,769 of the 2,781 input tokens.
2. Check what arrived in call 7: a large tool result or retrieval. The jump has the same shape as call 3 in the example. Fix it in the tool (cap size, return an index or a preview), not in the system prompt.
3. There is no room left for the output, and a single larger tool result pushes the request over the limit. Also, very long inputs can make the model less reliable at using the relevant part, so a budget below the limit is a quality choice as well as a cost choice.

</details>

## 10. Sources
- Concept adapted from the course material on prompt size limits and on introducing new information (Coursera, Dr. Jules White), in `learning materials/` (Module 2). The ledger, scenario and wording here are original.
- [Anthropic: Effective context engineering for AI agents](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents) - fetched and checked 2026-12-13. Used for the framing of context as a limited resource and for the guidance to keep context informative and small.
- [Amazon Bedrock: count tokens](https://docs.aws.amazon.com/bedrock/latest/userguide/count-tokens.html) - fetched 2026-12-13 (confirmed: that CountTokens incurs no charge and that counting is model-specific; other claims on the page not individually re-checked).
- [Amazon Bedrock: prompt caching](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html) - fetched 2026-12-13 (confirmed: the `tools`, `system`, `messages` order, `cachePoint`, the `inputTokens` formula and automatic caching; other claims on the page not individually re-checked).
- Repository code: [`tools/token_budget.py`](../../tools/token_budget.py), [`tools/tokens.py`](../../tools/tokens.py).

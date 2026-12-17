# Error recovery and stopping rules

## 1. Why it matters for agents

**In one sentence:** let code retry transient failures and enforce hard limits, let the model fix only fixable errors, and make every stop end with a plain report.

A tool loop that cannot stop is the most expensive bug an agent can have. Each extra iteration is another model call that re-sends the system prompt, the tool definitions and the whole growing transcript. A model that is told "keep trying until it works" will often repeat the same failing call, or try increasingly odd variations of it. Good recovery has two sides. The model needs clear errors so it can fix what is fixable. The application needs hard limits so that what is not fixable ends quickly, safely and with an honest report.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Failure types mapped to who handles them, plus limits in code (iteration cap, retry budget, repeated-call detector) |
| Inputs | Error types, the limits and an escalation target |
| Output | A corrected call, a bounded stop and a report of what was and was not done |
| Use when | Every loop that calls tools |
| Skip when | Never skip the limits; keep only the prompt part short |
| Cost shape | A runaway loop costs more than linearly, because every call resends the growing transcript |

Sort failures by what should happen next. Then enforce the limits in code, and use the prompt to steer the model within them.

| Failure type | Example | Who handles it | What happens |
|---|---|---|---|
| **Transient** | Timeout, throttle, 503 | The application | Retry in code with backoff and a budget. The model never sees the first failures. |
| **Bad input** | Wrong ID format, unknown status | The model | Return a steering error. The model corrects the call. |
| **Not found or empty** | No such order | The model, then the user | Say what was not found. Ask the user to confirm the input. |
| **Blocked** | Needs confirmation, no permission | The application, then the user | Stop retrying. Report that the action is waiting or not allowed. |
| **Persistent** | Retries exhausted, tool down | The application | Stop and escalate with a partial report. |

**Stopping rules** are limits in code that end the loop whatever the model does:

| Rule | What it catches | Where it runs |
|---|---|---|
| Iteration cap | Any loop that does not finish | Loop |
| Retry budget with backoff | Transient errors | Tool wrapper |
| Repeated-call detector | The same call with the same arguments, again and again | Loop |
| Token, time or cost budget | Slow or expensive runs | Loop or framework |
| Blocked-call rule | Retrying a call that needs approval | Gate (see [human confirmation](./human-confirmation.md)) |

Three details tend to matter:
- **Retry only what is safe to repeat.** A read or an idempotent write can be retried. A call that sends an email or charges a card must not be retried blindly, because the first attempt may have succeeded before the timeout. Use an idempotency key or check the state first.
- **Warn before stopping.** The first repeat of an identical call gets a message that tells the model to change the arguments or answer. A second repeat ends the loop. The warning costs no tool call, and it gives a confused model a chance to recover.
- **Stop with a report, not a shrug.** The final message says why it stopped, what was done, what was not done and what a person should do next. It does not claim success.

**Use it** in every loop that calls tools.
**Keep the prompt part short.** Models follow "stop after 2 failures" most of the time, not all of the time. The code guarantees it.

## 3. Template
**System prompt block:**

```text
# When something goes wrong
- If a result starts with "error:", read it. If it says how to fix the call, make one corrected call.
- Do not repeat a call with the same arguments. If you did, change them or give your final answer.
- If a tool is unavailable or the same kind of error happens {{max_same_errors}} times, stop calling tools.
- Do not try another tool to get around a block or a missing permission.
- When you stop without finishing, reply in this form:
  Stopped: {{reason_in_plain_words}}
  Done: {{what_succeeded}}
  Not done: {{what_did_not_happen}}
  Suggested next step: {{who_should_do_what}}
- Use at most {{max_tool_calls}} tool calls.
```

**Limits table** (decide these before you write the prompt):

```text
max_iterations: {{n}}            # hard stop for the whole loop
max_attempts per tool call: {{n}}  # retries for transient errors only
base_delay_seconds: {{n}}         # doubles each retry: n, 2n, 4n
repeat_warn_at / repeat_stop_at: {{2}} / {{3}}  # identical call counts
on_stop: {{escalation_target}}    # person, queue or fallback agent
```

**Error message** (from [tool results and errors](./tool-results-pagination-errors.md)):

```text
error: {{what_was_wrong, with the value received}}. {{what_a_valid_call_looks_like}}. {{next_step}}
```

Notes on the placeholders:
- `{{max_tool_calls}}` in the prompt and `max_iterations` in the code should be the same number or the code limit should be slightly higher. Prefer a code limit that is not hit in normal runs.
- `{{max_same_errors}}`: 2 or 3 is usual. Tune it against your test cases.
- `{{escalation_target}}`: decide who receives a stopped run, or stopped runs vanish.
- Choose `max_iterations` from your longest legitimate task plus some headroom. Look at traces, not guesses.

**Where this template sits in the full request:** the recovery block is a section of the system prompt, after the procedure and before the output rules, and the limits table is code next to the loop. The model sees only the effects of those limits: steering error results and stop warnings. Keep the call cap in the prompt equal to or lower than the cap in code.

## 4. Bad -> good
**Bad:**
```text
Keep trying until you get the answer. Never give up. If a tool fails, try again or try something else.
```
This encourages loops, blind retries and workarounds around blocks. It has no limit and no stop report.

**Good (the template, filled in for an invoice agent):**
```text
# When something goes wrong
- If a result starts with "error:", read it. If it says how to fix the call, make one corrected call.
- Do not repeat a call with the same arguments. If you did, change them or give your final answer.
- If a tool is unavailable or the same kind of error happens 2 times, stop calling tools.
- Do not try another tool to get around a block or a missing permission.
- When you stop without finishing, reply in this form:
  Stopped: <reason in plain words>
  Done: <what succeeded>
  Not done: <what did not happen>
  Suggested next step: <who should do what>
- Use at most 6 tool calls.
```

Limits in code: `max_iterations=6`, `max_attempts=3`, `base_delay=0.5` (so delays of 0.5 s and then 1.0 s), repeat warn at 2 and stop at 3.

This is **real** output from the [runnable example](../../examples/m04_error_recovery/README.md), with a scripted model standing in for the LLM. The first call has a malformed ID, the error says how to fix it, and the second call works:

```text
error: invoice_id must look like 'INV-204', got '204'
INV-204: total 120.00, paid
status=final answer='Invoice INV-204 is paid.' tool_calls=2
```

**Illustrative stop report** (hand-written to show the shape; not output from a real model). The invoice service returns timeouts on all 3 attempts:

```text
Stopped: the invoice service did not respond after 3 attempts.
Done: nothing was changed.
Not done: I could not read invoice INV-204.
Suggested next step: try again in a few minutes, or ask the finance team to check the invoice service.
```

**What changed:**
- Transient failures are retried by the application with backoff, and the retry count is capped. The model does not spend calls on them.
- A fixable error gets one corrected call. A repeated identical call gets a warning and then a stop.
- The prompt says what to do when blocked, and forbids workarounds.
- The final message is a report, so a person can pick up where the agent stopped.

## 5. Token and cost impact
Counts use `tools.tokens.approx_tokens` (offline **approx.**, about 4 characters per token). They are not a bill, and no model or price is assumed.

| Text | Tokens (approx.) |
|---|---:|
| Bad: three-sentence prompt | 26 |
| Good: recovery block | 153 |

**A loop's input grows faster than its length.** Each call re-sends the stable prefix and everything so far. If the stable prefix is `S` tokens and each iteration adds `r` tokens (a call and its result), then the input tokens summed over `n` model calls are `n x S + r x n(n-1)/2`. Using the recovery block above as `S` (153) and one failed call plus its steering error as `r` (22), the formula gives:

| Loop length | Input tokens summed over the run (approx.) |
|---|---:|
| 6 calls (the cap above) | 1,248 |
| 25 calls (a loop with no sensible cap) | 10,425 |

The 25-call loop uses about 8.4 times the input of the 6-call loop, from a formula with the assumptions stated above. A real run also has a system prompt, tools and a user message, so real numbers are larger. The point is the shape: the cost of a runaway loop is more than linear.

**Retries in code are cheaper than retries by the model.** A code-level retry of a timeout re-runs the tool and adds nothing to the transcript. A model-level retry is a whole extra model call with the full context. This is why transient errors belong in the wrapper.

**Quality guard.** A cap that is too low truncates valid tasks. Before lowering `max_iterations`, check the longest successful trace in your test set and keep headroom. Also test that the agent still stops cleanly with a useful report when a tool is down. See [golden datasets](../09-evaluation-and-safety/03-golden-datasets.md).

## 6. Agentic twist
- **Tool loop.** These controls wrap the loop from [the ReAct tool loop](../03-reasoning-and-acting/react-tool-loop.md). The iteration cap is the same idea; the retry wrapper and repeated-call detector are the additions. Steering errors come from [tool results and errors](./tool-results-pagination-errors.md).
- **Memory.** Do not write "tool X is broken" or a failed result into long-term memory as a fact. It may be a temporary outage, and a wrong note will mislead later runs. Keep failure details in the trace, not in memory. See [memory poisoning](../09-evaluation-and-safety/05-memory-poisoning.md).
- **Multi-agent.** A worker that fails returns `status: "unknown"` with what is missing. The coordinator reports it. It should not call the worker again without a limit. Cap total worker calls. See [multi-agent prompts](./multi-agent-prompts.md).
- **Security.** An error message can leak internals if you pass raw exceptions. Write the messages yourself. Never retry around a block: a permission error is a decision, and a model that tries another tool to get the same effect is bypassing a control. Keep permissions and confirmations in code. See [human confirmation](./human-confirmation.md) and [guardrails and least privilege](../09-evaluation-and-safety/06-guardrails-and-least-privilege.md).
- **Idempotency.** For writes that may be retried, send an idempotency key (a unique ID for the request) so a repeat does not act twice, if the service supports it. Otherwise check state before retrying.
- **Frameworks.** The Strands and LangGraph guides both say to cap iterations, tool calls, output tokens and time. The LangGraph guide lists `ModelCallLimitMiddleware` for model calls. Verify the exact signature in your pinned version.

## 7. Framework snippets
**Runnable offline:** [`examples/m04_error_recovery`](../../examples/m04_error_recovery/README.md). No AWS, no framework, and no real sleeping.

```bash
python -m examples.m04_error_recovery.recovery
python -m pytest examples/m04_error_recovery -q
```

The retry wrapper retries only `TransientError`, doubles the delay each time, and stops at the attempt budget:

```python
def call_with_retry(fn, max_attempts=3, base_delay=0.5, sleep=lambda _seconds: None):
    last = None
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except TransientError as exc:
            last = exc
            if attempt < max_attempts:
                sleep(base_delay * 2 ** (attempt - 1))
    raise RetriesExhausted(max_attempts, last)
```

The loop in `run_guarded` asks a `RepeatedCallDetector` about each call before running it. The first identical call runs. The second gets "you already called this, change the arguments or give your final answer" without running the tool. The third stops the loop with `status="repeated_call"`.

I ran the example's tests (9 passed). They check delays of 0.5 and 1.0 seconds, the attempt budget, that a bad-input error is not retried, the warn-then-stop sequence, the iteration cap, an unavailable tool and an unknown tool. In real code, pass `time.sleep` as `sleep` and add jitter.

**Illustrative only, not run in CI:** the frameworks run the tool loop for you, so you add the limits around it. Setup and model configuration are omitted.

```python
# Strands Agents: recovery rules go in the prompt, limits go in code or configuration.
from strands import Agent

agent = Agent(system_prompt=SYSTEM_PROMPT_WITH_RECOVERY_BLOCK, tools=[get_invoice])
```

```python
# LangChain / LangGraph
from langchain.agents import create_agent

agent = create_agent(model=model, tools=[get_invoice], system_prompt=SYSTEM_PROMPT_WITH_RECOVERY_BLOCK)
```

Put the retry wrapper inside each tool function, so a transient failure is retried before the framework sees it. For loop limits, see the [Strands guide](../08-frameworks/strands/guide.md) and [LangGraph guide](../08-frameworks/langgraph/guide.md), and check the current framework documentation for the exact limit settings in your pinned version.

## 8. Pitfalls
- **"Never give up" in the prompt.** It works against stopping.
- **Retrying everything.** A bad-input error will fail identically every time. Retry transient errors only.
- **Retrying a write without an idempotency key.** The first attempt may have worked.
- **No jitter in real systems.** Many clients retrying on the same schedule can overload a recovering service.
- **Prompt-only limits.** "At most 6 calls" is a request. Count in code.
- **A cap with no report.** The run ends and the user sees nothing. Return the stop report.
- **Workarounds around blocks.** Tell the model not to use another tool to get the same effect, and check that no second tool allows it.
- **Identical-call detection that ignores argument order.** Normalize arguments (the example sorts keys) before comparing.
- **Loops of slightly different calls.** The repeated-call detector will not see a model that changes one character each time. The iteration cap is the backstop.
- **Raw exceptions in results.** They can leak paths, hosts and secrets.

## 9. Exercise and self-check quiz
**Exercise:** In `examples/m04_error_recovery/recovery.py`, add a token-style budget: `run_guarded` should accept `max_result_chars` and stop with `status="budget"` once the total length of all tool results exceeds it. Write a test with a tool that returns 400 characters per call and a budget of 1,000.

<details>
<summary>Suggested solution</summary>

Track `used = 0`. After each successful tool call, add `len(result)` to `used`. If `used > max_result_chars`, append `"stopped: result budget exceeded"` to the log and return `Outcome("budget", None, executed, log)`. With 400 characters per call and a budget of 1,000, the third call (1,200 characters) trips the limit. The test uses a scripted model that calls the tool with a different argument each time (so the repeated-call detector does not trigger), then asserts `outcome.status == "budget"` and `outcome.tool_calls == 3`. Characters are a rough stand-in for tokens. In real code, count tokens with your tokenizer or the framework's usage data.

</details>

**Quiz**
1. A tool times out. The agent calls it again with the same arguments six times and then answers "I could not find the data". Which controls were missing, and where should each live?
2. A `send_email` call times out after the mail server accepted the message. Your wrapper retries it twice. What went wrong, and what would you do differently?
3. Your cap is 6 iterations. A user's valid request needs 8 tool calls. Raising the cap to 50 fixes it. What is the better fix, and what should you check first?

<details>
<summary>Answers</summary>

1. A code-level retry with backoff and a budget (in the tool wrapper) so the model does not spend calls on timeouts, a repeated-call detector and an iteration cap (in the loop), and a stop report so the answer says the service did not respond instead of "could not find the data". The last answer is wrong: it reports a tool failure as missing data.
2. The first attempt probably succeeded, so the retries sent duplicates. Do not retry non-idempotent actions blindly. Use an idempotency key if the service supports one, or check whether the message was sent before retrying. Gate the tool with confirmation as well.
3. First check the traces to see whether the 8 calls are all needed, or whether some are wasted (overlapping tools, small pages, repeated reads). Fixing tool design (a combined tool, a bigger page) often shortens the run. If the work is legitimate, raise the cap to the longest legitimate run plus headroom (for example 10 or 12), not 50, and keep the repeated-call detector.

</details>

## 10. Sources
- [Anthropic: Writing effective tools for agents](https://www.anthropic.com/research/writing-tools-for-agents) - checked 2026-12-13 (fetched this revision). Basis for returning helpful, actionable errors in place of opaque codes, and for noting that redundant tool calls and invalid-parameter errors in traces point to tool design issues. Paraphrased.
- [ReAct: Synergizing Reasoning and Acting in Language Models (Yao et al.)](https://arxiv.org/abs/2210.03629) - fetched 2026-12-13 (confirmed: the abstract; other claims on the page not individually re-checked).
- [Strands guide](../08-frameworks/strands/guide.md) and [LangGraph and LangChain guide](../08-frameworks/langgraph/guide.md) in this repository, for the advice to cap iterations, tool calls, output tokens and time, and for `ModelCallLimitMiddleware`.
- [LangChain agents](https://docs.langchain.com/oss/python/langchain/agents) - fetched 2026-12-13 (confirmed: `create_agent` with the `model`, `tools` and `system_prompt` parameters; other claims on the page not individually re-checked).
- [Strands Agents: Amazon Bedrock provider](https://strandsagents.com/latest/documentation/docs/user-guide/concepts/model-providers/amazon-bedrock/) - fetched 2026-12-13 (confirmed: `BedrockModel`, `cache_config`, `guardrail_latest_message`, and the note that Bedrock reserves input plus `max_tokens` against the quota; other claims on the page not individually re-checked).
- Course context: the ReAct template in `learning materials/` (Coursera, Dr. Jules White) is the loop these limits wrap. The templates, examples and wording here are original.

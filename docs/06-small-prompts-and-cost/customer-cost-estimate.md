# From prompt size to a customer cost estimate

**Read first:** [Measure, decide, and protect quality](./measurement-and-decision.md). This lesson builds on Techniques [7 (caching)](./b-reuse.md#technique-7-bedrock-prompt-caching), [9 (trim history)](./c-context-hygiene.md#technique-9-trim-conversation-history), [21 (output length)](./e-output-and-thinking.md#technique-21-constrain-output-shape-and-length), [27 (memory retrieval)](./f-agentcore-memory.md#technique-27-tune-memory-retrieval), [30 (event batching)](./f-agentcore-memory.md#technique-30-batch-events-and-set-expiry) and [34–36 (Runtime)](./g-agentcore-runtime.md#technique-34-profile-runtime-consumption).

## 1. Why it matters for agents

**In one sentence:** price the outcome the customer pays for, model one conversation turn by turn, and give a low, expected and high monthly range with enforced ceilings.

Customers rarely reject an AI application because one prompt is long. They reject it when one of these happens:

1. **The cost per resolved case is higher than the case is worth.** This often happens because the prompt, history, tools and output are larger than the task needs.
2. **The bill doesn't match the estimate.** The estimate priced one model call. The agent in production made several calls per turn, re-sent a growing history, retrieved memory every turn and kept a Runtime session open.
3. **Nobody can say what the worst month will cost.** No ceiling is enforced, so finance can't approve an open-ended risk.

Prompt size feeds into all three. This lesson turns per-turn token counts into four things a customer can approve:

- a cost per conversation;
- a low, expected and high monthly range;
- a hard ceiling enforced in code;
- a one-page estimate.

The AWS Well-Architected Generative AI Lens sets the same goals:

- [GENCOST05-BP01](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/gencost05-bp01.html) states the desired outcome as "Maximum costs for an agent's runtime can be predicted based on the implemented stopping conditions".
- [GENCOST03-BP02](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/gencost03-bp02.html) recommends a response-length limit and a minimal response scheme.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Cost per resolved outcome, a turn-by-turn input model with history growth and a monthly range |
| Inputs | Volumes, turns, calls per turn, token sizes, a price snapshot and the non-model service usage |
| Output | A one-page estimate with low, expected and high cases and per-conversation ceilings |
| Use when | A customer asks what the agent will cost |
| Skip when | You only need the token count of one prompt |
| Cost shape | Failed attempts and retries count in the numerator; service charges beyond the model are added separately |

### Step 1: Price the unit the customer pays for

Customers pay for outcomes such as a resolved ticket, a completed booking or a finished report. They don't pay for tokens.

```text
cost per resolved outcome = total monthly cost / outcomes resolved that month
```

Put failed attempts, retries, abandoned conversations and escalations in the **numerator**. Count only resolved outcomes in the **denominator**. A cheaper prompt that resolves fewer cases can cost more per outcome.

### Step 2: Model one conversation turn by turn

For turn `n` of a conversation with `T` turns, when retrieved context from older turns is removed from history after the invocation, the input sent to the model is:

```text
input(n) = P + C + U + min(n - 1, K) x (U + O + m)

P = stable prefix: tool definitions + system prompt (cacheable)
C = per-turn context: retrieved memory + retrieved documents
U = user message (including its message overhead)
O = model output
m = overhead of one assistant message in history
K = turns kept in history (K = T for full history)
```

You write the stable instructions once in code, but the framework sends them on each model call. The AgentCore Memory Strands session manager inserts retrieved context into the latest user message; by default that message stays in conversation history. If you retrieve fresh context every turn without cleanup, include older context in the history term:

```text
input(n) = P + C_n + U_n + sum(U_i + C_i + O_i + m)
           for i = max(1, n - K) ... n - 1
```

The customer-cost examples below assume the retrieved block is removed after each complete invocation, so it remains available throughout a tool loop but is not repeated in later turns. See the [Strands guide's cleanup hook](../08-frameworks/strands/guide.md#memory-and-persistence). If you retain memory in history, measure its per-turn size and use the expanded formula instead.

Each turn is billed as:

```text
(input(n) - P) x input rate  +  P x prefix rate  +  O x output rate
```

The prefix rate depends on caching:

- **Turn 1 with caching:** the cache-write rate.
- **Later turns with caching:** the cache-read rate, if the cache is hit within its TTL.
- **No caching:** the ordinary input rate.

The rates live in [`tools/pricing.yaml`](../../tools/pricing.yaml), not in prose.

Two consequences follow:

- **Full history grows faster than linearly.** Each turn re-sends every earlier turn, so total input over `T` turns grows with roughly `T²`. Doubling the turns more than doubles the cost.
- **A window bounds growth.** With a history window `K`, the input stops growing after turn `K + 1`, and total cost grows linearly.

Agents add a multiplier. If one turn makes three model calls (for example, call → tool → call → tool → call), the context is sent three times, and the tool results join the history.

### Step 3: Add the parts that aren't tokens

**AgentCore Memory** charges for:

- short-term events, with each event metered at a 12 KB minimum and a 64 KB maximum;
- short-term reads;
- long-term records stored;
- long-term retrieval requests.

The Strands integration's retrieval behavior matters for cost. In bedrock-agentcore 1.30.0, `AgentCoreMemorySessionManager` retrieves long-term memory on **every user message**, with **one retrieval call per configured namespace**. The `relevance_score` filter runs after retrieval, so filtered-out records were still retrieved and billed (introspected 2026-12-13; see the [verification log](../reference/verification-log.md#customer-cost-estimate-2026-12-13)).

**AgentCore Runtime** bills per second:

- **CPU** is not billed during I/O wait.
- **Memory** is billed for the whole session, including idle time, until the session ends. On v2, idle memory is reclaimed after 120 seconds.

**Not modeled here** (list these in the estimate):

- CloudWatch, observability and log storage;
- Guardrails;
- Knowledge Bases and vector storage;
- Gateway;
- model use billed by memory strategies that use overrides;
- ECR or S3 code storage;
- data transfer;
- human review.

### Step 4: Project a range, not a point

```text
monthly cost = conversations/month x cost per conversation(turns, calls per turn)
```

Use three scenarios:

- **Low:** a quiet month with short chats.
- **Expected:** the volume and length you plan for.
- **High:** a busy month with long chats.

Show how the cost changes with turns per conversation, because turns are what the customer's users control.

### Step 5: Enforce a ceiling in code

**A prompt is not a cost control.** "Be brief" and "stop after three tool calls" are guidance, and the model doesn't count its own tokens. Enforce limits outside the model:

| Control | What it bounds | Strands | LangChain / LangGraph |
|---|---|---|---|
| Output cap | Output tokens per call | `BedrockModel(max_tokens=...)` | `ChatBedrockConverse(max_tokens=...)` |
| Model calls per turn | Tool loops | Hook that sets `cancel` on `BeforeModelCallEvent` | `ModelCallLimitMiddleware(run_limit=...)` |
| Tool calls per turn | Runaway tool use | `BeforeToolCallEvent.cancel_tool` | `ToolCallLimitMiddleware(run_limit=...)` |
| Conversation length | Long chats | Hook that counts `BeforeInvocationEvent` | `ModelCallLimitMiddleware(thread_limit=...)` with a checkpointer (counts calls, not turns) |
| Input size | Pasted documents, outlier requests | Hook that checks `projected_input_tokens` (an estimate; may be `None`) | `@before_model` guard with `count_tokens_approximately` |
| History | Growth per turn | `SlidingWindowConversationManager` or `context_manager` | Trimming or summarization middleware ([Technique 9](./c-context-hygiene.md#technique-9-trim-conversation-history)) |
| Session lifetime | Idle Runtime memory | `idleRuntimeSessionTimeout`, `maxLifetime`, `stop_runtime_session` ([Technique 35](./g-agentcore-runtime.md#technique-35-bound-runtime-session-lifetime)) | Same |

The token ceiling for one conversation is:

```text
max cost per conversation =
    max_turns x max_model_calls x (max_input_tokens x input rate + max_tokens x output rate)
```

Compute it with the tool (see [section 5.4](#54-the-ceiling-and-the-backstop)).

Then add **account-level backstops**. They catch the total and stop a disaster. They don't limit an individual conversation.

**AWS Budgets AI cost budget** ([AI cost budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/create-ai-cost-budget.html), [blocking Bedrock](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-action-block-bedrock.html)):

- **Coverage:** tracks token-priced Amazon Bedrock inference within minutes of usage. Provisioned Throughput and Guardrails aren't tracked.
- **Periods:** Daily, Weekly or Monthly.
- **Alerts:** email alerts arrive in a daily summary at 9:00 UTC. Add an Amazon SNS topic to get each alert as it fires.
- **Blocking:** at 100%, it can block new Bedrock requests (`bedrock:InvokeModel*` including Converse and ConverseStream, `bedrock:CreateModelInvocationJob` and `bedrock-mantle:CreateInference`).
- **Blocking requirements:** an account-level budget created from the Organizations management account, with SCPs enabled, **All models** selected and no filter other than linked accounts.
- **What blocking doesn't do:**
  - It doesn't apply to the management account.
  - It doesn't stop work that's already running.
  - It stops **all** new Bedrock inference in the covered accounts, which is an outage. Treat it as a last-resort kill switch.
- **Per-user and per-group AI budgets** are in preview and only send alerts.

**Standard cost budget for AgentCore Memory and Runtime.** The AI cost budget doesn't cover these. Standard [AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html) data updates up to three times a day, so this is a slow signal.

**Application inference profiles with tags**, for attributing cost per tenant or per application. Create one with `CreateInferenceProfile` (`inferenceProfileName`, `modelSource` and optional `tags`), and use the returned ARN as the model ID ([create an application inference profile](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-create.html)). See [Technique 38](./g-agentcore-runtime.md#technique-38-observe-and-allocate-costs).

**[Cost Anomaly Detection](https://docs.aws.amazon.com/cost-management/latest/userguide/manage-ad.html)** catches surprises, but slowly:

- it runs about three times a day;
- it can take up to 24 hours to detect an anomaly;
- it needs 10 days of history for a new service.

### Step 6: Write the one-page estimate

Use the template below. Every number comes from a tool run and is labeled **approx.** or **real**. The prices are dated, and the exclusions are listed.

## 3. Template

```markdown
# Cost estimate: {{agent_name}}
Prices: {{price_snapshot_date}}, {{region}}, model {{model_id}}. Token counts: {{approx_or_real}}.

Unit of value: one {{outcome}} (for example, a resolved support conversation).
Value or current cost of one {{outcome}}: {{value_per_outcome}} (from the customer).

| Assumption | Low | Expected | High | Source |
|---|---:|---:|---:|---|
| Conversations per month | {{low_volume}} | {{expected_volume}} | {{high_volume}} | {{volume_source}} |
| Turns per conversation (avg) | {{low_turns}} | {{expected_turns}} | {{high_turns}} | {{turns_source}} |
| Model calls per turn (avg) | {{calls_per_turn}} | | | traces |
| Input / output tokens per call | {{input_tokens}} / {{output_tokens}} | | | tools/token_budget.py or CountTokens |
| Cache hit assumption | {{cache_assumption}} | | | cache usage fields |
| Memory events / retrievals per conversation | {{events}} / {{retrievals}} | | | integration behavior |
| Runtime CPU seconds / memory segments per session | {{runtime_profile}} | | | Runtime observability |

| Monthly cost | Low | Expected | High |
|---|---:|---:|---:|
| Bedrock tokens | | | |
| AgentCore Memory | | | |
| AgentCore Runtime | | | |
| **Total** | | | |
| **Cost per resolved {{outcome}}** | | | |

Ceiling per conversation (enforced in code): {{max_turns}} turns x {{max_model_calls}} calls
x ({{max_input_tokens}} input + {{max_tokens}} output tokens) = {{ceiling_per_conversation}}.
Account backstop: AWS Budgets AI cost budget {{budget_amount}} per {{period}};
alerts at {{alert_thresholds}}; blocking {{on_or_off}}.
Not included: {{exclusions}}.
Re-check prices and usage by: {{recheck_date}}.
```

**Where this template sits in the full request:** the estimate is a document and not prompt text. Its inputs come from the ledger tools (token_budget and cost_model) and from traces of real calls, and the ceilings it names are enforced in code around the agent loop, not by asking the model to stay cheap.

## 4. Bad → good

**Bad estimate:**

> "Our system prompt is about 600 tokens and replies are short, so each request costs a fraction of a cent. The agent will cost almost nothing."

This prices one call, not a conversation. It ignores history growth, tool loops, memory retrieval and Runtime. It gives no volume range, no ceiling, no price date and no exclusions. The customer's first bill disproves it.

**Good estimate**, using the numbers produced in section 5:

> "A 10-turn support conversation costs about $0.0156 (approx.) for Bedrock tokens, AgentCore Memory and Runtime combined, using prices from the 2026-12-12 snapshot in us-east-1. Each conversation is capped at 12 turns, 3 model calls per turn, 1,500 input tokens and 300 output tokens per call. That caps the token cost of a single conversation at $0.216, about 28.5 times the expected token cost. An AWS Budgets AI cost budget alerts at 80% and blocks Bedrock at 100% of the monthly limit. Not included: observability, Guardrails, Knowledge Bases, data transfer and human review. We will re-check prices and usage after the first month."

The good version names the unit, the scenario, the components, the price date, the ceiling, the backstop and the exclusions. A finance reviewer can approve it.

## 5. Token and cost impact

All results below are **approx.** They use offline character-based token counts, scripted model outputs and the dated [pricing snapshot](../../tools/pricing.yaml) (retrieved 2026-12-12, us-east-1, `global.anthropic.claude-sonnet-5-5`). They were run on 2026-12-13. No AWS call was made.

### 5.1 One call per item: ticket triage

The [ticket triage eval](../../evals/README.md) compares a verbose and a compact prompt over 8 cases:

```bash
python -m evals.run_evals evals/prompts/ticket_verbose.md evals/prompts/ticket_compact.md
```

```text
Mode: **offline replay** - token counts **approx.**

| Variant | System prompt tokens | Input tokens (all cases) | Pass rate | Est. cost | vs first |
|---|---:|---:|---:|---:|---:|
| ticket_verbose | 425 | 3,543 | 88% | $0.008056 | +0% |
| ticket_compact | 126 | 1,151 | 100% | $0.003182 | -61% |

- ticket_verbose / t08: urgency='medium', expected 'low'
```

The runner also reports output usage. The verbose prompt produced 97 output tokens over the 8 cases and the compact prompt 88. That gives these per-ticket averages:

| Prompt | Input per ticket | Output per ticket |
|---|---:|---:|
| Verbose | 443 (3,543 / 8, rounded) | 12 (97 / 8, rounded) |
| Compact | 144 (1,151 / 8, rounded) | 11 (88 / 8) |

These averages were priced at three monthly volumes:

```bash
python -m tools.cost_model bedrock --model global.anthropic.claude-sonnet-5-5 --input 144 --output 11 --calls 100000
```

```text
| claude-sonnet-5-5 (global) x 100000 call(s) | USD |
|---|---:|
| input | 28.800000 |
| output | 11.000000 |
| **total** | **39.800000** |
```

| Tickets per month | Verbose prompt | Compact prompt |
|---:|---:|---:|
| 20,000 | $20.12 | $7.96 |
| 100,000 | $100.60 | $39.80 |
| 250,000 | $251.50 | $99.50 |

Each cell is the `total` from the same command with `--calls` set to the volume. The verbose rows use `--input 443 --output 12`.

**Cost per correct triage** uses Step 1 on the eval output. The verbose prompt costs $0.008056 for 7 correct results, or $0.001151 per correct triage. The compact prompt costs $0.003182 for 8, or $0.000398. The pass rates come from **scripted** outputs, so this shows the arithmetic, not real model quality. Use a live, approved eval before quoting a customer.

**Why shrinking was the lever here:** the compact system prompt is 126 tokens, below the 512-token cache minimum for Claude Sonnet 5.5. Caching can't help a prompt that small. Making it smaller and constraining the output to a short JSON label (Techniques [1–6](./a-write-less.md) and [21](./e-output-and-thinking.md#technique-21-constrain-output-shape-and-length)) is what cut the cost.

### 5.2 Multi-turn conversation: retail support

Section sizes come from the [retail case study ledger](../10-case-studies/01-retail-support.md#4-token-ledger) (**approx.**):

| | Naive | Optimized |
|---|---:|---:|
| System | 479 | 487 |
| Tools | 70 | 56 |
| Memory + retrieved | 44 + 43 | 14 + 15 |
| User | 14 | 14 |
| Output | 80 | 32 |

Note that the optimized prompt keeps the full policy. It saves on tools, memory, retrieval and output.

**Assumptions:**

- History grows by one user message and one assistant message per past turn.
- AgentCore Memory retrieval runs each user turn. The estimates assume a post-invocation cleanup hook removes the injected block from history; without it, old context remains in the history and its tokens recur on later calls.
- With caching, only the tools and system prefix is cached: one cache write per conversation, then cache reads. This assumes every later turn hits the cache within the TTL, which isn't guaranteed.

Save this as `conversation_cost.py` in the repository root and run `python conversation_cost.py`. It was run offline as written on 2026-12-13; it is not part of the automated test suite.

```python
from tools.cost_model import bedrock_cost

MODEL = "global.anthropic.claude-sonnet-5-5"  # price lookup key in tools/pricing.yaml, not a deployment setting
MSG_OVERHEAD = 3  # approx. tokens per assistant message in history; user sizes already include theirs


def conversation_cost(prefix, context, user, output, turns, *, cached=False, keep_turns=None):
    """Bedrock cost of one conversation. History grows by one user + one assistant message per turn."""
    total, inputs = 0.0, []
    for n in range(turns):
        past = n if keep_turns is None else min(n, keep_turns)
        fresh = context + user + past * (user + output + MSG_OVERHEAD)
        if cached:
            bucket = "cache_write" if n == 0 else "cache_read"
            usage = {"input": fresh, "output": output, bucket: prefix}
        else:
            usage = {"input": prefix + fresh, "output": output}
        inputs.append(prefix + fresh)
        total += bedrock_cost(MODEL, usage)["total"]
    return total, inputs[0], inputs[-1]


# Approx. section sizes from the retail case-study ledger (prefix = system + tools).
naive = dict(prefix=479 + 70, context=44 + 43, user=14, output=80)
optimized = dict(prefix=487 + 56, context=14 + 15, user=14, output=32)
lean = dict(cached=True, keep_turns=2)

designs = {
    "A. Naive retail prompt, full history": (naive, {}),
    "B. Optimized retail prompt, full history": (optimized, {}),
    "C. B + cached tools/system prefix": (optimized, {"cached": True}),
    "D. C + keep only the last 2 turns": (optimized, lean),
}
print("| Design (10 turns) | Turn 1 input | Turn 10 input | Per conversation | Per 50,000 conversations |")
print("|---|---:|---:|---:|---:|")
for name, (sizes, options) in designs.items():
    cost, first, last = conversation_cost(**sizes, turns=10, **options)
    print(f"| {name} | {first:,} | {last:,} | ${cost:.6f} | ${cost * 50_000:,.2f} |")

print("\n| Turns per conversation | B. Optimized, full history | D. Optimized, cached, last 2 turns |")
print("|---:|---:|---:|")
for turns in (4, 10, 12, 20):
    full = conversation_cost(**optimized, turns=turns)[0]
    small = conversation_cost(**optimized, turns=turns, **lean)[0]
    print(f"| {turns} | ${full:.6f} | ${small:.6f} |")

scenarios = {
    "Low": (20_000, 4),
    "Expected": (50_000, 10),
    "High": (150_000, 20),
    "High, capped at 12 turns": (150_000, 12),
}
print("\n| Scenario (design D) | Conversations / month | Avg turns | Bedrock tokens / month |")
print("|---|---:|---:|---:|")
for name, (volume, turns) in scenarios.items():
    cost = conversation_cost(**optimized, turns=turns, **lean)[0]
    print(f"| {name} | {volume:,} | {turns} | ${cost * volume:,.2f} |")
```

Output:

| Design (10 turns) | Turn 1 input | Turn 10 input | Per conversation | Per 50,000 conversations |
|---|---:|---:|---:|---:|
| A. Naive retail prompt, full history | 650 | 1,523 | $0.029730 | $1,486.50 |
| B. Optimized retail prompt, full history | 586 | 1,027 | $0.019330 | $966.50 |
| C. B + cached tools/system prefix | 586 | 1,027 | $0.010316 | $515.81 |
| D. C + keep only the last 2 turns | 586 | 684 | $0.007572 | $378.61 |

| Turns per conversation | B. Optimized, full history | D. Optimized, cached, last 2 turns |
|---:|---:|---:|
| 4 | $0.006556 | $0.003634 |
| 10 | $0.019330 | $0.007572 |
| 12 | $0.024372 | $0.008885 |
| 20 | $0.048460 | $0.014135 |

| Scenario (design D) | Conversations / month | Avg turns | Bedrock tokens / month |
|---|---:|---:|---:|
| Low | 20,000 | 4 | $72.69 |
| Expected | 50,000 | 10 | $378.61 |
| High | 150,000 | 20 | $2,120.28 |
| High, capped at 12 turns | 150,000 | 12 | $1,332.72 |

**How to read it:**

- **Each step pays for itself.**
  - A → B (smaller tools, scoped memory and retrieval, JSON output) cuts the cost per conversation by 35%.
  - B → C (cache reads on the 543-token prefix) cuts another 47%.
  - C → D (two-turn window) cuts another 27%.
  - A → D is −75%.
- **The cache only just qualifies.** The 543-token prefix is an **approx.** count barely above the 512-token minimum. Confirm with CountTokens and the cache usage fields before you rely on it. On a model with a 1,024-token minimum, this prefix would not be cached.
- **Full history punishes long chats.** With full history (B), 20 turns cost 7.4 times as much as 4 turns, for 5 times the turns. With a window (D), the ratio drops to 3.9.
- **A turn cap bounds the high scenario.** Capping the high scenario at 12 turns cuts its monthly token cost by 37%.
- **Output matters more once input is lean.** Output is 42% of design D's cost, up from 27% in design A. Output caps and short output formats (Technique 21) are now a large lever.

### 5.3 Memory and Runtime

**Assumptions:** 50,000 conversations × 10 turns per month, one memory namespace, 50,000 long-term records stored and about 300 bytes per message. The tool applies the 12 KB minimum per event.

```bash
python -m tools.cost_model memory --events 1000000 --avg-event-bytes 300 --ltm-records 50000 --ltm-retrievals 500000
python -m tools.cost_model memory --events 100000 --avg-event-bytes 1500 --ltm-records 50000 --ltm-retrievals 500000
python -m tools.cost_model memory --events 100000 --avg-event-bytes 1500 --ltm-records 50000 --ltm-retrievals 50000
```

| AgentCore Memory (monthly), USD | One event per message, retrieval every turn | 10 messages per event, retrieval every turn | 10 messages per event, retrieval once per conversation |
|---|---:|---:|---:|
| stm_ingest | 12.000000 | 1.200000 | 1.200000 |
| stm_read | 2.400000 | 0.240000 | 0.240000 |
| stm_storage | 0.030000 | 0.015000 | 0.015000 |
| ltm_storage | 37.500000 | 37.500000 | 37.500000 |
| ltm_retrieval | 250.000000 | 250.000000 | 25.000000 |
| **total** | **301.930000** | **288.955000** | **63.955000** |

The long-term retrieval count drives this bill. Batching events (Technique 30) saves about $13. Retrieving once per conversation instead of every turn saves $225 (Technique 27).

Retrieving once per conversation is reasonable because:

- long-term extraction is asynchronous, so new facts from the current session usually aren't retrievable mid-conversation;
- the conversation's own history already carries them.

The trade-off is that a later question on a different topic won't trigger a fresh search. Measure recall on your eval set before you change it. To retrieve once, do the retrieval at conversation start or through an on-demand tool, rather than relying on automatic per-message retrieval.

**Runtime:** the AgentCore pricing page's example session is an **assumption** here, not a measurement:

- a 10-minute session;
- 60 seconds of active CPU at 1 vCPU;
- 1 GB for 300 seconds, 2 GB for 150 seconds and 2.5 GB for 150 seconds.

Replace it with your own profile from Runtime observability (Technique 34).

```bash
python -m tools.cost_model runtime --cpu-seconds 60 --vcpu 1 --memory "300x1,150x2,150x2.5" --sessions 50000
```

```text
| AgentCore Runtime consumption_v2_arm x 50000 session(s) | USD |
|---|---:|
| cpu | 106.333333 |
| memory | 228.854167 |
| **total** | **335.187500** |
```

### 5.4 The whole bill, the ceiling and the backstop

**Expected month (50,000 conversations × 10 turns):** each row is the sum of the tool outputs above. Totals are summed before rounding.

| Design | Bedrock tokens | AgentCore Memory | AgentCore Runtime | Total / month | Per conversation | Token share |
|---|---:|---:|---:|---:|---:|---:|
| Naive: A, one event per message, retrieval every turn | $1,486.50 | $301.93 | $335.19 | $2,123.62 | $0.042472 | 70% |
| D, batched events, retrieval every turn | $378.61 | $288.96 | $335.19 | $1,002.75 | $0.020055 | 38% |
| D, batched events, retrieval once per conversation | $378.61 | $63.96 | $335.19 | $777.75 | $0.015555 | 49% |

**What this teaches:**

- **The prompt work matters most at the start.** The naive design's tokens alone ($1,486.50) cost more than the whole optimized bill ($777.75).
- **After the prompt is lean, tokens are under half the bill.** The next levers are how often memory is retrieved and how long Runtime sessions stay open.
- **A tokens-only quote would understate the optimized bill by about half.**

<a id="54-the-ceiling-and-the-backstop"></a>**The ceiling.** Assume the caps from section 7: 12 turns, 3 model calls per turn, 1,500 input tokens and 300 output tokens per call. The worst-case token cost of one conversation, with no cache hits, is:

```bash
python -m tools.cost_model bedrock --model global.anthropic.claude-sonnet-5-5 --input 1500 --output 300 --calls 36
```

```text
| claude-sonnet-5-5 (global) x 36 call(s) | USD |
|---|---:|
| input | 0.108000 |
| output | 0.108000 |
| **total** | **0.216000** |
```

That is about 28.5 times design D's expected token cost of $0.007572. **A ceiling bounds the tail; it is not the expected cost.** If 150,000 conversations a month all hit the ceiling, Bedrock tokens alone would cost $32,400.00 (the same command with `--calls 5400000`).

The per-conversation caps stop a single runaway conversation. The AWS Budgets AI cost budget stops a runaway month. If the customer can't accept the worst case, tighten the caps (for example, 2 calls per turn or 1,000 input tokens) and re-check task quality.

## 6. Agentic twist

- **Calls per turn multiply everything.** A three-call tool loop sends the context three times and adds tool results to the history. Measure calls per turn from traces; don't assume one.
- **Retries re-send the full input.** Throttling retries, validation retries and "try again" loops are billed. Count them in the numerator.
- **Sub-agents each pay for their own prefix.** Each agent needs its own cache-eligible prefix, or it pays the full input rate.
- **Framework events trigger memory retrieval, not your prompt.** Read the integration's behavior. A second namespace doubles retrieval calls.
- **Runtime bills wall-clock memory.** A user who leaves a chat open keeps memory billed until it is reclaimed or the session times out. Stop sessions when the work is done.
- **The ceiling must sit outside the model.** The model can't reliably count its own tokens or calls. Hooks, middleware, `max_tokens` and budgets can.
- **In-memory counters reset.** A counter held in an agent object resets when the Runtime session ends. Persist it with the session state if the cap must survive a new session.

## 7. Framework snippets

**Snippet status:** Both snippets were **verified offline ad hoc on 2026-12-13** with the pinned versions (strands-agents 1.69.0, langchain 1.6.0, langgraph 1.3.3). The verification run replaced the Bedrock model with the repository's `FakeBedrockRuntime` helpers in [`tools/mocks/frameworks.py`](../../tools/mocks/frameworks.py) (`strands_bedrock_model(fake, max_tokens=300)` and `langchain_bedrock_chat(fake, max_tokens=300)`). These snippets are not part of the automated test suite. No AWS call was made.

**Strands: a cost-ceiling hook**

```python
from strands import Agent, tool
from strands.agent.conversation_manager import SlidingWindowConversationManager
from strands.hooks import BeforeInvocationEvent, BeforeModelCallEvent, HookProvider, HookRegistry
from strands.models import BedrockModel

from tools.live import model_id  # PEL_MODEL_ID from your environment or .env


class CostCeiling(HookProvider):
    """Stop work that would exceed this conversation's turn, call or input-token budget."""

    def __init__(self, max_turns: int, max_model_calls: int, max_input_tokens: int) -> None:
        self.max_turns = max_turns
        self.max_model_calls = max_model_calls
        self.max_input_tokens = max_input_tokens
        self.turns = 0
        self.calls = 0

    def register_hooks(self, registry: HookRegistry, **kwargs) -> None:
        registry.add_callback(BeforeInvocationEvent, self._start_turn)
        registry.add_callback(BeforeModelCallEvent, self._check_call)

    def _start_turn(self, event: BeforeInvocationEvent) -> None:
        self.turns += 1
        self.calls = 0

    def _check_call(self, event: BeforeModelCallEvent) -> None:
        self.calls += 1
        projected = event.projected_input_tokens  # an estimate; None if estimation failed
        if self.turns > self.max_turns:
            event.cancel = "This chat has reached its limit. A person will follow up."
        elif self.calls > self.max_model_calls:
            event.cancel = "I could not finish this step. A person will follow up."
        elif projected is not None and projected > self.max_input_tokens:
            event.cancel = "This request is too large. A person will follow up."


@tool
def order_status(order_id: str) -> str:
    """Look up an order's status.

    Args:
        order_id: The order ID.
    """
    return f"Order {order_id}: processing"


agent = Agent(
    model=BedrockModel(model_id=model_id(), max_tokens=300),
    system_prompt="You answer order questions.",
    tools=[order_status],
    conversation_manager=SlidingWindowConversationManager(window_size=4),
    hooks=[CostCeiling(max_turns=12, max_model_calls=3, max_input_tokens=1500)],
)
```

The offline checks printed the following. Each run used a different fake model:

- one that requests the tool forever;
- one with three text replies;
- one with a 10-token input budget.

```text
=== Strands 1: tool loop, max_model_calls=3 ===
stop_reason: end_turn | text: I could not finish this step. A person will follow up. | model calls: 3
=== Strands 2: max_turns=2, three user turns ===
turn text: Shipped.
turn text: Tomorrow.
turn text: This chat has reached its limit. A person will follow up.
model calls: 2
=== Strands 3: max_input_tokens=10 ===
text: This request is too large. A person will follow up. | model calls: 0
```

A cancelled call never reaches the model, so it isn't billed. The agent returns the cancel message as its reply with `stop_reason` `end_turn`.

Three details to know:

- **`projected_input_tokens` is an estimate.** It is computed by the agent loop, is `None` if estimation fails, and `cancel` is the event's only writable field.
- **`window_size` counts messages, not turns.** Tool-use and tool-result messages count too.
- **The `turns` counter lives in memory.** It resets with a new agent object.

**LangChain / LangGraph: limit middleware and an input guard**

```python
from langchain.agents import create_agent
from langchain.agents.middleware import (
    AgentState,
    ModelCallLimitMiddleware,
    ToolCallLimitMiddleware,
    before_model,
)
from langchain_aws import ChatBedrockConverse
from langchain_core.messages import AIMessage
from langchain_core.messages.utils import count_tokens_approximately
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

from tools.live import model_id  # PEL_MODEL_ID from your environment or .env

MAX_MESSAGE_TOKENS = 1500  # approx.; counts messages only, not the system prompt or tool specs


@before_model(can_jump_to=["end"])
def input_token_guard(state: AgentState, runtime) -> dict | None:
    if count_tokens_approximately(state["messages"]) > MAX_MESSAGE_TOKENS:
        return {
            "messages": [AIMessage("This request is too large. A person will follow up.")],
            "jump_to": "end",
        }
    return None


@tool
def order_status(order_id: str) -> str:
    """Look up an order's status."""
    return f"Order {order_id}: processing"


agent = create_agent(
    ChatBedrockConverse(model_id=model_id(), max_tokens=300),
    tools=[order_status],
    system_prompt="You answer order questions.",
    middleware=[
        input_token_guard,
        ModelCallLimitMiddleware(thread_limit=36, run_limit=3, exit_behavior="end"),
        ToolCallLimitMiddleware(run_limit=2, exit_behavior="continue"),
    ],
    checkpointer=InMemorySaver(),  # thread_limit counts calls across turns of one thread
)
```

The offline checks printed the following. These are selected lines, quoted exactly; the tool-use messages before them, with random IDs, are omitted. Run 2 isn't shown. It used an input limit of 10 and the 9-token message was under it, so the guard correctly let the call through. The check with a lower limit follows below.

```text
=== LangChain 1: tool loop ===
  ToolMessage | Tool call limit exceeded. Do not make additional tool calls.
  AIMessage | Model call limits exceeded: run limit (3/3)
model calls: 3
=== LangChain 3: thread_limit=2 across turns ===
turn last: Shipped.
turn last: Tomorrow.
turn last: Model call limits exceeded: thread limit (2/2)
model calls: 2
```

The input guard was checked with a limit of 5. `count_tokens_approximately` gave 9 for the user message "Where is order A-1?", so the guard ended the run with 0 model calls:

```text
approx tokens of user msg: 9
last: This request is too large. A person will follow up. | model calls: 0
```

A few points about these snippets:

- **`thread_limit=36` is 12 turns × 3 calls.** It counts model calls in a thread, not turns, and it needs a checkpointer. Use `AgentCoreMemorySaver` (see the [LangGraph guide](../08-frameworks/langgraph/guide.md)) or another durable checkpointer in production, not `InMemorySaver`.
- **Pair the input guard with history trimming** ([Technique 9](./c-context-hygiene.md#technique-9-trim-conversation-history)). Otherwise ordinary history growth will eventually trip it.
- **The guard counts messages only.** The system prompt and tool specs are a fixed size, so subtract them from your per-call input budget.

## 8. Pitfalls

- **Quoting the first turn.** Turn 1 is the cheapest turn of a full-history conversation. Quote the whole conversation.
- **Quoting tokens only.** In the optimized design, memory and Runtime are over half the bill.
- **Assuming cache hits.** The model assumes every later turn hits the cache within the TTL. Idle users, prefix edits, tool changes and cross-Region routing cause misses or extra writes. Check `cacheReadInputTokens` and `cacheWriteInputTokens` in real usage.
- **Treating approx. as billing.** Approximate counts near a threshold, such as a 543-token prefix against a 512-token cache minimum, can fall on either side of it. Use CountTokens, which is free, for real counts.
- **Forgetting calls per turn and retries.** Use traces to measure them, and add them to the numerator.
- **Ignoring output.** In a lean design, output can be 40% or more of the token cost. Cap it with `max_tokens` and a short format.
- **Using a prompt as a limit.** "Be concise" and "use at most 3 tools" are not enforced. Use code limits and budgets.
- **Treating the budget block as a per-conversation limit.** It's account-wide, it stops all new Bedrock inference in the covered accounts, and it doesn't cover AgentCore.
- **Using stale prices.** Prices change. Date every estimate and refresh [`tools/pricing.yaml`](../../tools/pricing.yaml) before quoting.
- **Leaving out exclusions.** Observability, Guardrails, Knowledge Bases, Gateway, override-strategy model use, code storage, data transfer and human review can be material. List what you didn't model.
- **Promising quality from scripted evals.** Pass rates from offline replay test the harness, not the model.

## 9. Exercise and self-check quiz

**Exercise:**

1. In `conversation_cost.py`, change design D to keep the last 4 turns (`keep_turns=4`).
2. What do one 10-turn conversation and 50,000 conversations cost?
3. How much more is that than the 2-turn window, and how would you decide whether it's worth it?
4. Then fill in the one-page template for the low, expected and high scenarios. Use batched memory with one retrieval per conversation, the Runtime assumption and the ceiling from section 5.4.

<details><summary>Solution</summary>

With `lean = dict(cached=True, keep_turns=4)`, row D of the first table changes to turn-10 input **782**, **$0.008846** per conversation and **$442.31** per 50,000 conversations. The same values come from calling `conversation_cost(**optimized, turns=10, cached=True, keep_turns=4)` directly (run on 2026-12-13).

- **Cost:** keeping 4 turns costs $0.008846 per conversation and $442.31 per 50,000 conversations.
- **Difference:** that is about 17% more than the 2-turn window, and turn-10 input rises from 684 to 782 tokens (**approx.**).
- **Decision:** keep the longer window only if a same-model eval shows it resolves enough extra conversations to lower the cost per *resolved* conversation.
- **One-pager:** state the volumes and turns as assumptions, take each cost from a tool output, list the exclusions and date the prices.

</details>

**Quiz**

1. With full history, why does a 20-turn conversation cost more than five times a 4-turn one?
2. Your system prompt says "Keep answers under 100 words and stop after 3 tool calls." Is that a cost ceiling?
3. An AWS Budgets AI cost budget blocks Bedrock at 100% of its limit. Which costs in this lesson does it not stop, and why is it a last resort?

<details><summary>Answers</summary>

1. Each turn re-sends every earlier turn, so total input grows roughly with the square of the number of turns. In the run, design B's 20-turn cost was 7.4 times its 4-turn cost.
2. No. It is guidance that the model may not follow. Enforce `max_tokens`, model- and tool-call limits, turn caps and input checks in code, and add a budget as an account-level backstop.
3. It doesn't cover AgentCore Memory or Runtime. It doesn't track Guardrails or Provisioned Throughput. It doesn't block the management account, and it doesn't stop work that's already running. It's a last resort because it blocks all new Bedrock inference in the covered accounts, which is an outage for every application there.

</details>

## 10. Sources

- [AWS Well-Architected Generative AI Lens: GENCOST05-BP01 Create stopping conditions](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/gencost05-bp01.html), checked 2026-12-13.
- [AWS Well-Architected Generative AI Lens: GENCOST03-BP02 Control model response length](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/gencost03-bp02.html), checked 2026-12-13.
- [Managing your costs with AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html), checked 2026-12-13.
- [Creating an AI cost budget](https://docs.aws.amazon.com/cost-management/latest/userguide/create-ai-cost-budget.html), checked 2026-12-13.
- [Blocking Amazon Bedrock usage with an AI budget](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-action-block-bedrock.html), checked 2026-12-13.
- [AWS Cost Anomaly Detection](https://docs.aws.amazon.com/cost-management/latest/userguide/manage-ad.html), checked 2026-12-13.
- [Create an application inference profile](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-create.html), checked 2026-12-13.
- [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/) and [Amazon Bedrock pricing](https://aws.amazon.com/bedrock/pricing/), checked 2026-12-13. Rates come from the [pricing snapshot](../../tools/pricing.yaml), retrieved 2026-12-12.
- [Amazon Bedrock prompt caching](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html), checked 2026-12-13.
- [LangChain built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in), checked 2026-12-13.
- Package behavior (Strands hooks, LangChain limit middleware, AgentCore Memory retrieval): introspected and run offline on 2026-12-13. See the [verification log](../reference/verification-log.md#customer-cost-estimate-2026-12-13).

# IT helpdesk ticket triage

## 1. Scenario

An internal helpdesk classifies incoming tickets, routes routine requests, and sends ambiguous or high-impact issues to a human. The output is consumed by a workflow, so invalid prose is a reliability and cost problem. All names, tickets and policies are synthetic.

## 2. Naive baseline

The baseline gives one model a verbose list of every category, asks for an explanation plus a recommendation, and accepts loosely formatted text. All requests use the same model and output cap, even when a ticket is an obvious password reset. See the [baseline prompt](../../evals/prompts/case_studies/helpdesk_naive.md) and [ledger spec](../../examples/case_studies/helpdesk_naive.yaml).

## 3. Optimized design

**At a glance:**

| Aspect | In this case study |
|---|---|
| Focus | Structured output and routing for ticket triage |
| Baseline problem | Asks for a full explanation with every classification, so replies are far longer than the three fields code reads, and shows no examples |
| Optimized design | Closed category and priority values, a needs_human flag, three boundary examples and an output cap that fits the schema |
| Safeguards outside the prompt | Deterministic escalation for access and security incidents; schema validation before routing |
| Ledger and cost | Input 248 to 198 tokens and output 180 to 48 (approx., one turn) |
| Evidence | Offline replay checks the output shape only; router overhead is not modeled |

Use a concise category contract and a Pydantic/JSON schema for `category`, `priority` and `needs_human`. Route routine, low-risk tickets to a suitable smaller model and reserve a stronger model for ambiguous cases; keep a deterministic escalation path for access/security incidents. Use the three canonical examples only to clarify category boundaries. Set an output cap that fits the schema, not a prose explanation.

See the [optimized prompt](../../evals/prompts/case_studies/helpdesk_optimized.md) and [ledger spec](../../examples/case_studies/helpdesk_optimized.yaml). The single-turn ledger does not model router overhead or estimate a routed workload.

### The two prompts

These are the system prompts behind the ledger and the offline evaluation, copied from the files so you can compare them.

**Naive** (`evals/prompts/case_studies/helpdesk_naive.md`):

```text
You are the IT service desk ticket classification assistant. Read every ticket carefully and decide the best category and priority. The category may be access, security, hardware, software, network, or other. Decide whether the ticket is urgent, normal, or low priority. If the ticket is confusing, uncertain, or could affect security, a human should review it. Explain your reasoning fully so the person receiving the ticket understands the classification. Always return a JSON object with category, priority, and needs_human fields. Do not include a greeting.
```

**Optimized** (`evals/prompts/case_studies/helpdesk_optimized.md`):

```text
Classify the ticket as access|security|hardware|software|network|other. Return JSON only: {"category":"...","priority":"urgent|normal|low","needs_human":true|false}. Escalate security or ambiguous cases. Do not include explanation text.

Examples:
- "Can't sign in after reset" -> {"category":"access","priority":"urgent","needs_human":false}
- "Suspicious link asks for credentials" -> {"category":"security","priority":"urgent","needs_human":true}
- "Laptop fan is noisy" -> {"category":"hardware","priority":"normal","needs_human":false}
```

What to notice:

- The naive prompt asks the model to "explain your reasoning fully". That is why its expected output is 180 tokens against 48 for a JSON-only reply.
- The optimized prompt replaces explanation with three short examples that show where the category boundaries are (access, security and hardware).

### Prompt techniques used and why

Token figures come from the ledger below. They are approximate counts for one representative turn.

| Technique | How the optimized prompt applies it | Why it was chosen | Effect on each turn |
|---|---|---|---|
| Structured output with fixed values | JSON with allowed values for `category`, `priority` and `needs_human`; "Do not include explanation text." | A workflow consumes the result, and nobody reads an explanation | Output 180 to 48 |
| Few-shot boundary examples | Three short examples for access, security and hardware tickets | Categories overlap. Examples show the boundaries in fewer tokens than extra rules | The system section is still smaller (141 to 136), even with examples |
| Escalation rule | "Escalate security or ambiguous cases." through `needs_human` | Security and unclear tickets need a person | Safety rule; it does not reduce tokens |
| No conversation history | Each ticket is classified on its own | Earlier tickets do not help classify this one | History 40 to 0 |
| Model routing, outside the prompt | Routine tickets go to a smaller model, and ambiguous ones go to a stronger model | Most tickets are easy, so a stronger model for all of them can be wasteful | Not in the one-turn ledger. Measure router overhead and misroutes |

## 4. Token ledger

Counts are **approx.**, generated from the paired specs with `tools.token_budget`. They measure one representative request, not the whole team's traffic.

| Section | Naive, one turn | Optimized, one turn |
|---|---:|---:|
| system | 141 | 136 |
| tools | 48 | 43 |
| memory | 0 | 0 |
| history | 40 | 0 |
| retrieved | 0 | 0 |
| user | 19 | 19 |
| **input total** | **248** | **198** |
| output (expected) | 180 | 48 |

Run `python -m tools.token_budget examples/case_studies/helpdesk_naive.yaml` and the optimized spec. The representative ledger isolates prompt/output changes; model routing and retries must be measured from actual call counts.

## 5. Cost formula

These figures use the price snapshot dated 2026-12-12 (us-east-1) in `tools/pricing.yaml`. Prices change, so rerun the command before you quote a figure to anyone. A test fails if this page and the snapshot date disagree.

For the representative single call, the snapshot-based **approx.** Bedrock estimate is **$0.002296** naive and **$0.000876** optimized. Reproduce with `tools.token_budget`; it uses the configured default model, not the two-model routing design. For deployment, calculate each route as `input × p_input + output × p_output` using its `tools/pricing.yaml` rates, then sum router, easy-ticket, hard-ticket and retry calls. An output cap is only a maximum, not actual output usage; the illustrative token delta is not a blended workload saving.

## 6. Offline evaluation

The [synthetic triage fixture](../../evals/datasets/case_studies/helpdesk.jsonl) replays **3/3 passing cases for both variants** (100% each), checking category, priority, valid structured fields and escalation behavior. The fake returns the same expected outputs for both prompts. This is a scripted output-contract check, not model-quality or routing evidence.

```bash
python -m evals.run_evals evals/prompts/case_studies/helpdesk_naive.md evals/prompts/case_studies/helpdesk_optimized.md --dataset evals/datasets/case_studies/helpdesk.jsonl --min-pass-rate 1.0
```

## 7. Framework implementation

Implement conditional routing as an explicit LangGraph branch and validate the final Pydantic schema before dispatch. The [LangGraph guide](../08-frameworks/langgraph/guide.md) covers state and routing; the [Strands guide](../08-frameworks/strands/guide.md) covers structured output and tools. The repository's shared [framework mock tests](../../tests/test_framework_mocks.py) are runnable examples of the integrations, not this helpdesk workflow.

## 8. Lessons and safeguards

- Route using a stable, machine-checkable contract; do not make high-impact decisions from a free-form explanation.
- Preserve a human escalation route for security, access and uncertain cases.
- Choose models with held-out task evaluations, not price labels alone.
- Count schema tokens and repair attempts; structured output is not automatically cheaper.

## 9. Exercise

Add a ticket that mentions both a password reset and an unexpected charge. Decide whether to route it to one category, split it, or escalate, and add a machine-checkable expected result.

<details>
<summary>Suggested answer</summary>

Do not silently discard either issue. Use the organization's documented precedence or split into two linked tickets; if that rule is absent, mark the case ambiguous and request human review. Add the policy decision to the golden set before changing the prompt.
</details>

## 10. Sources

- [Strands structured output](https://strandsagents.com/docs/user-guide/sdk/agents/structured-output/) - not re-fetched in this revision.
- [LangChain agents and response formats](https://docs.langchain.com/oss/python/langchain/agents) - fetched 2026-12-13 (confirmed: `create_agent` with the `model`, `tools` and `system_prompt` parameters; `response_format` is on the separate structured-output page, which was also fetched).
- [Bedrock model pricing](https://aws.amazon.com/bedrock/pricing/) - not re-fetched in this revision.
- [Repository evaluation guide](../09-evaluation-and-safety/02-regression-and-ab.md)


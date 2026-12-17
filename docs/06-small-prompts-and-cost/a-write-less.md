# A. Write less: reduce prompt text

## 1. Why it matters for agents

**In one sentence:** cut repeated or vague instruction text only when a golden set shows the agent still behaves, because shorter prompts save tokens on every call but can hide a needed rule.

Agent instructions and tool policies are often sent repeatedly, so duplicated or vague text compounds across a run. Removing words is useful only when the agent still follows the intended behavior. Prefer concise, atomic instructions with explicit outputs over elaborate rules that try to enumerate every case. The techniques below state a measurable hypothesis; they do not claim a universal percentage saving.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Techniques 1 to 6: short atomic instructions, rule versus example, reference by ID, remove filler, Bedrock Prompt Optimization and proportionate emphasis, each with a measurable hypothesis |
| Inputs | The current system prompt and tool text, and a golden set |
| Output | A shorter prompt with the same pass rate and no new lint warnings |
| Use when | Instructions are duplicated, vague or re-sent on many calls |
| Skip when | A cut would drop a safety rule or an exception that your tests rely on |
| Cost shape | Saves input tokens on every call; no percentage saving is assumed |

### <a id="technique-1-short-atomic-instructions"></a>Technique 1 — Short, atomic instructions [Any]

**What / how:** Give one action per instruction, order the steps, specify the output and explain why a constraint exists when that helps the model generalize. Keep the instruction at the right altitude: concrete enough to guide an action, not brittle pseudo-code.

**Effect / measurement:** Expect fewer instruction tokens only if redundant phrasing is removed. Count the system and tool sections with `tools/token_budget.py`; compare completion, tool choice and constraints on the same eval set. No improvement is asserted until that test is run.

**Trade-offs:** Over-compression can hide precedence, safety requirements or edge cases. Add a rule only for an observed failure and keep it if it fixes that failure without regressions.

**Quality guard:** Keep the shorter instructions only if the golden set with `evals/run_evals.py --min-pass-rate` passes at the old rate and `tools/prompt_lint.py` reports no new warnings.

### <a id="technique-2-instructions-or-few-shot-examples"></a>Technique 2 — Instructions or few-shot examples [Any]

**What / how:** Compare a concise rule with a small, diverse set of original examples. Keep examples when they demonstrate a pattern that is hard to state; drop them when a short rule performs as well. Choose whichever representation is shorter and equally accurate for the target task.

**Effect / measurement:** Measure full prompt tokens, not characters, and score held-out edge cases. Claude prompting guidance recommends diverse examples but that is vendor guidance, not a measured saving for this library. Record model-specific results rather than assuming a preferred format transfers.

**Trade-offs:** Examples can anchor behavior too narrowly or leak labels into output. Instructions can be ambiguous and lengthy. Avoid turning a handful of examples into an exhaustive catalog.

**Quality guard:** Run the zero/one/few-shot comparison (`examples/m03_shot_count`) on held-out edge cases; keep the shorter form only if its pass rate is at least the longer one's.

### <a id="technique-3-reference-by-id-and-retrieve-just-in-time"></a>Technique 3 — Reference by ID and retrieve just in time [Any]

**What / how:** Supply a stable document, record or ticket identifier and call a retrieval tool for the relevant passage instead of pasting the whole source into every model call.

**Effect / measurement:** Compare inline tokens against retrieved passage tokens plus retrieval/model overhead. Measure retrieval recall, latency and the number of source facts that reach the final answer.

**Trade-offs:** An ID alone is not useful unless the agent can resolve it. Retrieval can miss, return stale data or add another call. Enforce authorization in the retrieval layer; never let a model-supplied ID bypass access control.

**Quality guard:** Check that every fact the answer needs is still retrieved (`examples/m05_jit_retrieval` tests) and that an ID for another caller's record is refused.

### <a id="technique-4-remove-filler-and-duplicate-context"></a>Technique 4 — Remove filler and duplicate context [Bedrock]

**What / how:** Remove repeated task statements, politeness filler and pasted data that is already available through a trusted application variable or retrieval path. Use versioned Prompt Management variables for values that change between invocations; keep stable instructions and changing values conceptually separate.

**Effect / measurement:** Compare CountTokens or the local **approx.** ledger before and after; verify placeholder resolution and task output. A template variable is not inherently cheaper if its value is still sent in full.

**Trade-offs:** Do not remove context needed to interpret a value. Prompt Management stores/version-controls reusable prompts but does not make variable content free. Source: [Prompt management](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-management.html), not re-fetched in this revision.

**Quality guard:** Compare the token ledger before and after (`tools/token_budget.py`) and re-run the golden set with `evals/run_evals.py --min-pass-rate`; a lower count with a lower pass rate is a regression.

### <a id="technique-5-bedrock-prompt-optimization"></a>Technique 5 — Bedrock Prompt Optimization [Bedrock]

**What / how:** Treat Bedrock simple Prompt Optimization as a heuristic rewrite of one short prompt for one model, not an automatic production deployment. AWS says it works best for prompts of approximately **1,000 tokens or less** and does not use evaluation data; it documents supported model/Region combinations. Compare the original with the optimized variant, preserve required constraints, and check eligibility before invoking it. AWS also documents a separate **Advanced Prompt Optimization**, which uses evaluation data and can target several models. It is a different, iterative service operation, and its token use follows the formulas on the Bedrock pricing page. (AWS [Optimize a prompt](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-management-optimize.html), fetched 2026-12-13.)

**Effect / measurement:** Count both prompts with the model's tokenizer, run the same golden eval, and record the optimization operation's cost and latency separately. AWS's pricing page says simple optimization is billed on the input prompt tokens plus the resulting optimized prompt tokens, so a rewrite that makes the prompt longer also costs more to produce. The rate is kept in the [open-questions log](../reference/open-questions.md#not-verified-in-research) with its fetch date, not in this lesson. This page does not claim that optimization shortens a prompt or improves quality.

**Trade-offs:** The output may change intent, add verbosity or omit safety requirements. Support varies by model and Region: the eligibility table on the AWS page lists specific model IDs, and many have no single-Region support, so read the current table rather than assuming broad availability.

**Quality guard:** Treat the optimized prompt as a new variant: A/B it against the current prompt (`examples/m09_evaluation/ab_runner.py`) on the golden set with `evals/run_evals.py --min-pass-rate`, and adopt it only if quality holds.

### <a id="technique-6-use-emphasis-proportionately"></a>Technique 6 — Use emphasis proportionately [Any]

**What / how:** Reserve capitalized emphasis for truly hard constraints. State the reason and expected action in ordinary language. Avoid duplicating an instruction in a policy, tool description and user message unless the different contexts require it.

**Effect / measurement:** Measure unnecessary tool calls, refusal/over-trigger rates and eval pass rate, along with prompt tokens. The expected effect is fewer accidental activations or conflicts, not a guaranteed reduction in token count.

**Trade-offs:** Do not soften a genuine safety or authorization boundary. AWS Nova guidance and Anthropic model guidance differ on emphasis; follow the chosen model family's current prompt guide and verify behavior.

**Quality guard:** Keep the safety and precedence cases in the golden set; removing emphasis must not lower their pass rate. `tools/prompt_lint.py` flags shouting and stacked emphasis.

### Original example

**Before**

```text
CRITICAL: You MUST carefully, thoroughly, and completely inspect every record.
Please make sure you never forget to be concise. Return the result.
```

**After**

```text
Review the supplied records for overdue invoices. Return JSON with `invoice_ids`
and `count`. Include only records whose due date precedes the supplied date.
```

The revised version removes repeated exhortation and specifies an inclusion test and output. It is not necessarily correct for every task; test boundary dates and malformed records.

## 3. Template

```text
Task: {{task}}
Use {{source_or_tool}} to obtain only the information needed for the task.
Apply these constraints: {{constraints}}
Return {{format}} with no unrelated material.
If required information is absent, state what is missing rather than guessing.
```

**Where this template sits in the full request:** the block is a compact task instruction. It belongs in the system prompt, where it is sent on every call, so keep it byte-stable. The source or tool result it refers to arrives later in the transcript, and the user message carries only the current request.

## 4. Bad → good

Use the example above as the transformation pattern: remove duplicated emphasis; retain scope, decision rule and output contract. A prompt lint warning is a review signal, not proof the text is unnecessary. For each edit, record the old/new token counts and the eval cases that exercise the removed wording.

## 5. Token and cost impact

There is no committed ledger for these six prompt rewrites, so no saving is claimed. Generate a prompt-section ledger with [`tools/token_budget.py`](../../tools/token_budget.py); for real Bedrock tokenization use its opt-in CountTokens mode only when credentials and permission are already available. Compare the complete prompt, including tools and any new retrieval/optimization call. Keep estimates labeled **approx.** and use [`tools/pricing.yaml`](../../tools/pricing.yaml) only through [`tools/cost_model.py`](../../tools/cost_model.py).

## 6. Agentic twist

Agent loops resend stable system and tool instructions while changing user state. Removing true duplication can therefore matter on each model call, but an instruction omitted from an agent's later tool step may change control behavior. Store policy in the right stable layer and pass request-specific data through explicit variables or tool inputs.

## 7. Framework snippets

**Snippet status:** Both fragments are illustrative and not tested verbatim; their model, tools and prompt setup are application-provided, and they make no AWS calls. There is no corresponding runnable prompt example in the repository; [offline framework mock tests](../../tests/test_framework_mocks.py) cover selected cache/Memory integrations, not these prompts.

**Strands — illustrative fragment, not tested as written**

```python
from strands import Agent

agent = Agent(system_prompt=(
    "Find overdue invoices using the invoice lookup tool. "
    "Return invoice IDs and count; do not infer missing dates."
))
```

**LangGraph / LangChain — illustrative fragment, not tested as written**

```python
from langchain.agents import create_agent

agent = create_agent(model, tools=[lookup_invoices], system_prompt=(
    "Find overdue invoices using the invoice lookup tool. "
    "Return invoice IDs and count; do not infer missing dates."
))
```

## 8. Pitfalls

- Prompt compression is not permission to remove security, privacy, authorization or uncertainty handling.
- Few-shot examples may be task data, not general instructions; test dissimilar cases.
- Variable substitution does not reduce tokens unless it avoids resending content.
- Simple Prompt Optimization is billed per token on both the input and the rewritten prompt; do not assume it is free.
- Vendor prompting recommendations are hypotheses to validate for the selected model and task.

## 9. Exercise and self-check quiz

**Exercise:** Rewrite a repetitive shipping-status prompt into an atomic instruction, a JSON output contract and an explicit fallback for missing tracking data. Compare it with the original on known delivered, delayed and unknown tracking cases.

<details><summary>Solution</summary>

Use the carrier lookup tool for the supplied tracking ID. Return JSON with `status`, `last_update` and `source`. If the carrier has no matching record, set `status` to `unknown`; do not infer delivery. Compare both prompts with the same cases and report the full input-token and quality results.

</details>

**Quiz**

1. Your prompt has three few-shot examples (about 300 tokens). A one-sentence rule scores the same on your golden set, including edge cases. Which do you keep, and what would change your mind?
2. A teammate moves a 2,000-token policy into a Prompt Management variable and says input tokens will drop. Is that right?
3. Prompt Optimization returns a prompt that is 40% shorter. It drops "never refund orders over the limit without approval". What went wrong in your process, and how do you catch it next time?

<details><summary>Answers</summary>

1. Keep the rule and drop the examples. Bring examples back if a new failure appears that the rule does not cover, such as a dissimilar edge case.
2. No. If the variable is filled with the same 2,000 tokens, the model still receives them. Savings come only from not sending the content, for example by retrieving a passage instead.
3. The optimized text was accepted without a regression check. Keep the safety rules as eval cases (a refund over the limit must be escalated) and run the golden set on every rewrite before adopting it.

</details>

## 10. Sources

- [Amazon Bedrock Prompt optimization](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-management-optimize.html) — fetched 2026-12-13 (confirmed: about 1k-token guidance, no evaluation data, Advanced Prompt Optimization exists, per-model eligibility table).
- [Amazon Bedrock pricing, Prompt Optimization section](https://aws.amazon.com/bedrock/pricing/) — fetched 2026-12-13 (confirmed: simple optimizer billed on input plus optimized tokens).
- [Amazon Bedrock Prompt management](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-management.html) — not re-fetched in this revision.
- [Claude prompting best practices](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices) — not re-fetched in this revision; vendor guidance.
- [AWS Prescriptive Guidance: prompt engineering best practices](https://docs.aws.amazon.com/prescriptive-guidance/latest/llm-prompt-engineering-best-practices/best-practices.html) — not re-fetched in this revision.
- [Repository verification log](../reference/verification-log.md) — package/model facts and prior checks.


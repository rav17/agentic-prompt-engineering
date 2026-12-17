# Insurance-claims document agent

## 1. Scenario

A claims examiner assistant extracts evidence from a long, synthetic claim packet and prepares a cited summary for a licensed reviewer. It must distinguish document facts from user assertions and must not approve or deny a claim. This is an information-assistance workflow, not insurance advice or an automated adjudicator.

## 2. Naive baseline

The baseline pastes the full document and full conversation before the question, returns an unstructured narrative, and forwards every page of tool output to the next model call. It may repeat the whole claim packet during each subtask. See the [baseline prompt](../../evals/prompts/case_studies/claims_naive.md) and [ledger spec](../../examples/case_studies/claims_naive.yaml).

## 3. Optimized design

**At a glance:**

| Aspect | In this case study |
|---|---|
| Focus | Evidence extraction from long documents for a licensed reviewer |
| Baseline problem | Pastes the whole packet and chat, then infers what likely happened |
| Optimized design | Verbatim quotes with page or ID, a bounded evidence object passed to synthesis, and an explicit missing status |
| Safeguards outside the prompt | A licensed reviewer decides coverage; decision_made stays false |
| Ledger and cost | System 113 to 65 tokens and output 300 to 80 (approx., one turn) |
| Evidence | Offline replay checks the output shape only; it does not measure extraction recall |

Place the document or retrieved evidence before the final question. Anthropic's prompting guide advises this order for long inputs (about 20,000 tokens or more) and reports better quality in its own tests, which is a vendor claim. The fixture here is a short excerpt, so the ledger below shows no effect from ordering. Extract only relevant, verbatim quotations with page/section identifiers, then pass a bounded evidence object to an isolated synthesis subgraph. Summarize older discussion into a provenance-bearing note; keep the source documents retrievable by identifier. Make missing evidence explicit, and gate all coverage decisions to a human reviewer.

See the [optimized prompt](../../evals/prompts/case_studies/claims_optimized.md) and [ledger spec](../../examples/case_studies/claims_optimized.yaml).

### The two prompts

These are the system prompts behind the ledger and the offline evaluation, copied from the files so you can compare them.

**Naive** (`evals/prompts/case_studies/claims_naive.md`):

```text
You help an insurance claims examiner review documents. Read the entire claim packet and conversation, identify all facts that could be relevant, and explain what they mean. Include the most important quotes if possible. If something is missing, use your best judgment to infer what likely happened. Return a JSON object with status, quote, source, and decision_made fields. Do not make a final coverage decision, but provide a useful recommendation.
```

**Optimized** (`evals/prompts/case_studies/claims_optimized.md`):

```text
Extract only supported evidence. Return JSON: {"status":"evidence_found|missing","quote":"verbatim or empty","source":"page/id or unknown","decision_made":false}. Do not infer facts or decide coverage. Keep the quote bounded and retain its source identifier.
```

What to notice:

- The naive prompt says to "use your best judgment to infer what likely happened". That invites invented evidence. The optimized prompt says "Do not infer facts".
- Both prompts say not to decide coverage, but the naive one also asks for "a useful recommendation", which pulls the other way. The optimized prompt fixes `decision_made` to `false`.

### Prompt techniques used and why

Token figures come from the ledger below. They are approximate counts for one representative turn.

| Technique | How the optimized prompt applies it | Why it was chosen | Effect on each turn |
|---|---|---|---|
| Short, atomic instructions | Four short sentences state the task, output contract and limits | A long narrative instruction adds tokens without adding rules | System 113 to 65 |
| Evidence extraction with quotes | "Extract only supported evidence" with a verbatim `quote` and a `source` | Reviewers need facts they can trace to a page or ID | Retrieved text 39 to 20 |
| Prompt chaining and isolation | Extraction is a separate step. Synthesis receives only the bounded evidence object | The steps need different contracts, and the full packet does not need to pass through every step | History 43 to 22 |
| Structured session note | Older discussion is summarized into a note that keeps its sources | Keeps decisions and provenance without replaying the conversation | Adds about 16 memory tokens while reducing history |
| Abstention | `missing` status; "Do not infer facts" | Missing evidence must be visible, not filled in | A short answer when evidence is absent |
| Decision boundary | `"decision_made": false`; "Do not ... decide coverage" | Coverage decisions belong to a licensed reviewer | Safety rule; it does not reduce tokens |
| Short structured output | Fixed JSON with a bounded quote | A narrative answer is long and hard to check | Output 300 to 80 |

## 4. Token ledger

Counts are **approx.**, generated from the paired specs with `tools.token_budget`. The fixture uses a representative excerpt, not a full policy or claim file.

| Section | Naive, one turn | Optimized, one turn |
|---|---:|---:|
| system | 113 | 65 |
| tools | 46 | 51 |
| memory | 0 | 16 |
| history | 43 | 22 |
| retrieved | 39 | 20 |
| user | 18 | 18 |
| **input total** | **259** | **192** |
| output (expected) | 300 | 80 |

Regenerate with `python -m tools.token_budget examples/case_studies/claims_naive.yaml` and the optimized spec. Count every extraction, synthesis and retry call; this table measures one representative request only.

## 5. Cost formula

These figures use the price snapshot dated 2026-12-12 (us-east-1) in `tools/pricing.yaml`. Prices change, so rerun the command before you quote a figure to anyone. A test fails if this page and the snapshot date disagree.

For the representative single call, the snapshot-based **approx.** Bedrock estimate is **$0.003518** naive and **$0.001184** optimized. This uses the configured default model and excludes retrieval, document storage, Runtime, Memory, and the extra extraction/synthesis calls a real flow may need. Sum all actual Bedrock calls as `input × p_input + output × p_output`, applying cache read/write rates only when the service reports them. The one-call difference is not a total-workflow saving claim.

## 6. Offline evaluation

The [synthetic claims fixture](../../evals/datasets/case_studies/claims.jsonl) replays **3/3 passing cases for both variants** (100% each). It checks that quoted facts retain their source location, unsupported conclusions are absent, and missing evidence is reported. The same reference outputs are replayed for both prompts; this checks the harness/output contract only, not extraction recall or claim accuracy.

```bash
python -m evals.run_evals evals/prompts/case_studies/claims_naive.md evals/prompts/case_studies/claims_optimized.md --dataset evals/datasets/case_studies/claims.jsonl --min-pass-rate 1.0
```

## 7. Framework implementation

Use LangGraph for a private-state extraction subgraph followed by a bounded synthesis node; persist only the approved summary and source identifiers. A Strands implementation can delegate extraction to a focused sub-agent, but must keep evidence and reviewer authority explicit. See the [LangGraph guide](../08-frameworks/langgraph/guide.md), [Strands guide](../08-frameworks/strands/guide.md), and [context isolation technique](../06-small-prompts-and-cost/c-context-hygiene.md#technique-13-isolate-subtasks-with-subagents). No end-to-end claims application is included.

## 8. Lessons and safeguards

- Preserve quote text and provenance through compression; a summary is not a substitute for evidence.
- Tool truncation must retain relevant citations and flag omitted content.
- Treat scanned documents, metadata and tool results as untrusted input.
- Do not infer eligibility or make a coverage decision; require an authorized reviewer.

## 9. Exercise

The retrieved excerpt contains a date but no proof of the reported damage. Write the evidence object the extraction step should return and the safest final status.

<details>
<summary>Suggested answer</summary>

Return the dated quote with its page/source identifier, mark damage evidence as missing, and state that the packet is insufficient for a coverage conclusion. Route to a reviewer; do not infer the missing fact from the user's claim.
</details>

## 10. Sources

- [Knowledge Bases query configuration](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-test-config.html) - fetched 2026-12-13 (confirmed: up to five results by default, and `numberOfResults` sets the maximum).
- [LangGraph subgraphs](https://docs.langchain.com/oss/python/langgraph/use-subgraphs) - not re-fetched in this revision.
- [NIST AI Risk Management Framework](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf) - not re-fetched in this revision.


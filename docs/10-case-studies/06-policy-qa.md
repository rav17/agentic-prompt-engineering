# Policy Q&A over a Bedrock Knowledge Base

## 1. Scenario

A support agent answers questions from a synthetic policy library using a Bedrock Knowledge Base. Answers must be grounded in retrieved passages, cite supporting text, and abstain when evidence is missing or conflicting. Guardrails reduce certain risks but do not replace retrieval authorization or source review.

## 2. Naive baseline

The baseline retrieves a broad set of passages, repeats the full conversation, asks for a confident answer even without evidence, and returns uncited prose. It applies the same screening path to the whole conversation without considering what is actually sent to the model. See the [baseline prompt](../../evals/prompts/case_studies/policy_qa_naive.md) and [ledger spec](../../examples/case_studies/policy_qa_naive.yaml).

## 3. Optimized design

**At a glance:**

| Aspect | In this case study |
|---|---|
| Focus | Grounded answers from a Bedrock Knowledge Base |
| Baseline problem | Answers confidently without evidence, with an optional citation |
| Optimized design | Quote evidence before answering, use supported, unknown or conflict statuses, and tune the result count on a reviewed dataset |
| Safeguards outside the prompt | Retrieval authorization and document filtering in the retrieval layer; a supported Guardrails scope on the latest user text |
| Ledger and cost | Input 182 to 137 tokens and output 180 to 64 (approx., one turn) |
| Evidence | Offline replay checks the output shape only; it does not measure retrieval recall or grounding |

Tune `numberOfResults` against answer quality and retrieval cost, then provide concise, source-tagged passages. Instruct the agent to quote relevant evidence before summarizing, identify conflicts, and say “I don't know” when support is absent. Apply a supported Guardrails scope to the latest user text where appropriate; keep access control and document filtering in the retrieval layer.

See the [optimized prompt](../../evals/prompts/case_studies/policy_qa_optimized.md) and [ledger spec](../../examples/case_studies/policy_qa_optimized.yaml). Retrieval count and Guardrails scope must be validated for the chosen API/model and current pricing.

### The two prompts

These are the system prompts behind the ledger and the offline evaluation, copied from the files so you can compare them.

**Naive** (`evals/prompts/case_studies/policy_qa_naive.md`):

```text
Answer the user's question confidently using the available policy documents and your knowledge. Retrieve as many documents as seem helpful so that you have enough context. Explain the answer clearly, but do not let uncertainty prevent a useful response. Include a citation if convenient. Return JSON with answer_status, quote and source.
```

**Optimized** (`evals/prompts/case_studies/policy_qa_optimized.md`):

```text
Use only authorized retrieved policy evidence. Return JSON: {"answer_status":"supported|unknown|conflict","quote":"verbatim or empty","source":"source id or unknown"}. Quote evidence before answering; abstain if unsupported and report conflicts without choosing arbitrarily.
```

What to notice:

- "Answer ... confidently" and "do not let uncertainty prevent a useful response" push the model to guess. The optimized prompt gives it three allowed statuses, including `unknown` and `conflict`.
- "Include a citation if convenient" makes the citation optional. The optimized prompt asks for a verbatim quote and a source id, or `unknown`.

### Prompt techniques used and why

Token figures come from the ledger below. They are approximate counts for one representative turn.

| Technique | How the optimized prompt applies it | Why it was chosen | Effect on each turn |
|---|---|---|---|
| Retrieval with a tuned result count | "Use only authorized retrieved policy evidence." `numberOfResults` is tuned in the retrieval call | Answers must come from current policy, using only the passages that matter | Retrieved text 30 to 20 |
| Quote before answering | "Quote evidence before answering", with `quote` and `source` fields | Makes each answer checkable | A short quote replaces a long explanation |
| Abstain and report conflicts | `answer_status` of `unknown` or `conflict` | Prevents a confident answer without support | Quality and safety rule |
| No conversation history | Each question is answered from retrieved evidence | Earlier turns do not change the policy | History 23 to 0 |
| Structured output | Fixed JSON fields | The application can show the answer, quote and source consistently | Output 180 to 64 |
| Guardrails on the needed text, outside the prompt | Apply a supported Guardrails scope to the latest user text | Screening the whole conversation every turn repeats work | Measure supported scope and current charges |

## 4. Token ledger

Counts are **approx.**, generated from the paired specs with `tools.token_budget`. The retrieved section is a synthetic representative result; a live Knowledge Base can return different passages and token lengths.

| Section | Naive, one turn | Optimized, one turn |
|---|---:|---:|
| system | 85 | 69 |
| tools | 27 | 31 |
| memory | 0 | 0 |
| history | 23 | 0 |
| retrieved | 30 | 20 |
| user | 17 | 17 |
| **input total** | **182** | **137** |
| output (expected) | 180 | 64 |

Regenerate with `python -m tools.token_budget examples/case_studies/policy_qa_naive.yaml` and the optimized spec. Keep retrieval latency, API calls and relevant Guardrails usage beside the prompt-token ledger.

## 5. Cost formula

These figures use the price snapshot dated 2026-12-12 (us-east-1) in `tools/pricing.yaml`. Prices change, so rerun the command before you quote a figure to anyone. A test fails if this page and the snapshot date disagree.

For the representative single model call, the snapshot-based **approx.** Bedrock estimate is **$0.002164** naive and **$0.000914** optimized. This uses the configured default model and excludes Knowledge Base retrieval, Guardrails and extra calls. Calculate actual Bedrock input/output and cache buckets with `tools.cost_model bedrock`, then add current Knowledge Base retrieval and Guardrails charges. Measure total calls and output usage as well as `numberOfResults`; no universal top-K or cost optimum is asserted.

## 6. Offline evaluation

The [synthetic policy fixture](../../evals/datasets/case_studies/policy_qa.jsonl) replays **3/3 passing cases for both variants** (100% each), checking citation fields, quote presence, conflict handling and abstention. The same reference outputs are replayed for both prompts. It does not evaluate retrieval recall, semantic grounding or model-as-judge agreement; no live A/B result is claimed.

For a real A/B study, blind the variant labels and have a separately evaluated judge score evidence support, citation fidelity, abstention and contradiction handling against the retrieved source set. Price the judge's input/output and review disagreements. This protocol is proposed only; no LLM judge or live evaluation was run.

```bash
python -m evals.run_evals evals/prompts/case_studies/policy_qa_naive.md evals/prompts/case_studies/policy_qa_optimized.md --dataset evals/datasets/case_studies/policy_qa.jsonl --min-pass-rate 1.0
```

## 7. Framework implementation

Use a retrieval node to fetch authorized passages, a compact answer node to cite or abstain, and a final validation step. The [LangGraph guide](../08-frameworks/langgraph/guide.md) describes explicit state; the [Bedrock RAG and Guardrails guide](../07-aws/bedrock/04-models-rag-and-guardrails.md) covers AWS service integration. A live LLM-as-judge A/B comparison is not run here; it needs an approved live evaluation.

## 8. Lessons and safeguards

- Tune retrieval count on a representative, reviewed dataset; fewer passages can lower recall.
- Citations must resolve to trusted source IDs and exact evidence, not fabricated page numbers.
- Guardrails do not establish that retrieved text is true or that the user is authorized to see it.
- A scripted replay validates output shape, not grounding or non-inferiority.

## 9. Exercise

Two retrieved documents disagree on the return deadline, and neither contains a revision date. What should the assistant say, and what should it avoid?

<details>
<summary>Suggested answer</summary>

Quote both conflicting passages with their source identifiers, state that the current deadline cannot be determined from the available evidence, and escalate or request a verified policy source. Do not select one arbitrarily or invent a resolution.
</details>

## 10. Sources

- [Knowledge Bases query configuration](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-test-config.html) - fetched 2026-12-13 (confirmed: up to five results by default, and `numberOfResults` sets the maximum).
- [Guardrails for Amazon Bedrock](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails.html) - not re-fetched in this revision.
- [Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) - not re-fetched in this revision.
- [Repository LLM-as-judge guidance](../09-evaluation-and-safety/01-llm-as-judge.md)


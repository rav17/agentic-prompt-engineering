# C. Send less: context hygiene

## 1. Why it matters for agents

**In one sentence:** send each step only the task, a small verified state, the sources it needs and the tools it needs, and measure that the agent still completes the task.

Each model call can carry system instructions, tool schemas, history, memory and retrieved material. A long transcript can bury the fact needed for the current action and increase both context use and processing time. Context hygiene means selecting and shaping context for the current step, not blindly deleting history. Measure the effect on complete tasks, including retrieval and summary work.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Techniques 9 to 16: trim history, summarize old turns, offload or clear tool results, load fewer tools, isolate subtasks, retrieve instead of stuffing, keep structured notes and screen only the needed text with Guardrails |
| Inputs | The history, tool results, memory and tool list for the current step |
| Output | A smaller request that still carries the facts the step needs |
| Use when | History, tool results or tool lists crowd out the current task |
| Skip when | Context is already small, or a cut would drop a constraint a later step needs |
| Cost shape | Saves input on every later call; summaries and retrieval add calls of their own |

### <a id="technique-9-trim-conversation-history"></a>Technique 9 — Trim conversation history [Strands] [LangGraph]

Keep the system prompt and only the turns needed for the current task. Strands has newer `context_manager="auto"`; its older conversation managers are deprecated in favor of context management. LangGraph `trim_messages` can limit the model input; it does not necessarily rewrite persisted graph state. Preserve valid tool-call/result pairs and a usable start-of-conversation boundary.

**Effect / measure:** Compare history tokens and task success, unresolved references, tool-call integrity and latency.
**Trade-off:** A trimmed message can contain the only constraint or identifier needed later. Verify framework version and persistence semantics.

**Quality guard:** Add multi-turn cases that depend on an early turn to the golden set; trimming must not break them. `examples/m05_framework_memory` tests show what each framework keeps.

### <a id="technique-10-summarize-old-turns"></a>Technique 10 — Summarize old turns with task-aware retention [Strands] [LangGraph] [AC-Runtime]

Summarize older turns with a task-specific instruction; retain open actions, decisions, entity IDs, constraints and provenance required by future steps. Strands `context_manager="auto"` is the current path; the deprecated `SummarizingConversationManager` should not be copied as the default. LangChain supports `SummarizationMiddleware`; managed AgentCore Harness has configurable truncation.

**Effect / measure:** Count summary plus retained context and compare it with the original history. Score fact retention, contradiction handling and continuation success.
**Trade-off:** Summary generation adds inference and can silently omit facts. Include the summarizer's model usage and retries in the total.

**Quality guard:** Check that the summary keeps the facts later turns need (IDs, decisions, constraints) with `examples/m05_compaction` tests, then re-run the multi-turn cases.

### <a id="technique-11-offload-or-clear-tool-results"></a>Technique 11 — Offload or clear tool results [Strands] [LangGraph] [AC-Runtime]

Store large results in a retrievable context/archive and keep a short preview plus an access-controlled handle. Strands context management provides tool-result truncation and `retrieve_context`; LangChain `ContextEditingMiddleware`/`ClearToolUsesEdit` can clear older tool results; AgentCore Harness supports result retrieval and truncation.

**Effect / measure:** Compare subsequent request tokens and any retrieval calls; test whether the agent can fetch exact omitted details on demand.
**Trade-off:** Handles can expire or become inaccessible; previews can omit essential evidence. Treat tool-result content as untrusted input.

**Quality guard:** Verify the agent can still fetch a cleared result when it needs it, and that the final answer keeps its numbers (`examples/m04_tool_results` tests plus a trajectory check in `examples/m09_evaluation/trajectory_eval.py`).

### <a id="technique-12-minimize-and-select-tools"></a>Technique 12 — Minimize and selectively load tools [AC-Runtime] [LangGraph] [Strands]

Every tool schema sent to the model consumes input context even when that tool is not called. Restrict a Harness tool set with `allowedTools`, discover tools through AgentCore Gateway semantic search, or use supported framework tool-selection middleware. Keep schemas concise but include disambiguating behavior, arguments, side effects and error meaning.

**Effect / measure:** Count schema tokens per call; compare tool-selection accuracy, discovery calls and unsuccessful calls.
**Trade-off:** Too few or vague tools lead to wrong actions or repeated search. Never omit a required safety/authorization tool for token reduction.

**Quality guard:** Run a trajectory evaluation (`examples/m09_evaluation/trajectory_eval.py`): every case must still reach its required tools, and no case may need a tool that was removed.

### <a id="technique-13-isolate-subtasks-with-subagents"></a>Technique 13 — Isolate subtasks with agents [Strands] [LangGraph]

Delegate a bounded task to a worker with only the required tools and context; return a concise, structured result. Strands agents-as-tools with `preserve_context=False` can avoid sharing the full parent history. LangGraph subagent-as-tool or a subgraph can keep private state. Avoid assuming that a multi-agent framework automatically saves tokens.

**Effect / measure:** Count worker input/output, handoffs, summaries and parent context across the complete flow.
**Trade-off:** Extra model calls, duplicated context and lossy summaries can make an isolated design more expensive or less accurate. Shared-context handoffs (such as Strands Swarm) can grow the prompt.

**Quality guard:** Compare single- and multi-agent runs on the same cases (`examples/m04_multi_agent/single_vs_multi.py`); keep sub-agents only if quality holds and total tokens fall.

### <a id="technique-14-retrieve-do-not-stuff"></a>Technique 14 — Retrieve, do not stuff (RAG) [Bedrock]

Use Knowledge Bases or another authorized retriever to select passages relevant to the question; apply metadata filters, retrieval-count settings and reranking only when evaluations support them. Bedrock's Knowledge Bases query guide documents that up to five chunks are returned by default; `numberOfResults` is an explicit maximum for the Retrieve API. Set it explicitly and verify current operation settings. (AWS [query configuration](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-test-config.html) and [Retrieve API](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_Retrieve.html), checked 2026-12-13.) Put source material in a clearly delimited section and the question after it when the chosen model benefits from that layout.

**Effect / measure:** Compare retrieved token count and search/rerank cost with the full-source baseline; evaluate retrieval recall and answer grounding.
**Trade-off:** Smaller retrieval sets can miss supporting evidence. Chunk size, filters and reranking affect recall, latency and cost.

**Quality guard:** Measure retrieval recall@k on labelled questions (`examples/m07_agentic_rag/practices.py`) and check citations against retrieved refs; a smaller prompt that misses evidence is a regression.

### <a id="technique-15-compact-into-structured-notes"></a>Technique 15 — Compact into structured notes [Any]

When a task spans many steps, write a small external note containing decisions, unresolved work, IDs and sources, then restart with that note rather than replaying all turns. Keep durable facts in a memory or data store rather than treating an in-window summary as permanent state.

**Effect / measure:** Compare note-plus-current-context against retained history; score whether every later step can recover required facts.
**Trade-off:** Compaction can lose caveats, chronology or provenance. Use explicit field names and preserve links to source records.

**Quality guard:** Check that the notes keep every fact a later step uses (`examples/m05_compaction` tests), then re-run the long-task cases.

### <a id="technique-16-apply-guardrails-to-the-needed-text"></a>Technique 16 — Apply Guardrails to the needed text [Bedrock] [Strands] [LangGraph]

Choose the screening scope intentionally. Strands supports `guardrail_latest_message`; LangChain `ChatBedrockConverse` supports `guard_last_turn_only=True`. These options are appropriate only if earlier context is already trusted or separately screened; they are not a substitute for checking untrusted retrieved content and tool results. The exact Guardrails pricing unit/rate is not asserted here; the [pricing page](https://aws.amazon.com/bedrock/pricing/) and open question Q7 remain authoritative.

**Effect / measure:** Compare screened text units and total charges using current pricing; evaluate attacks, leakage and false positives on the exact text that the model sees.
**Trade-off:** Screening only the latest user turn can miss an attack embedded in history, tool output or retrieved documents. Guardrail scope must match the threat model.

**Quality guard:** Run the injection and sensitive-data cases (`examples/m06_security/injection_corpus.py`) after narrowing the screened text; none may pass that was blocked before.

### Original example

**Before:** Paste an entire service manual and the full chat history into every call, then expose every diagnostic tool.

**After:** Keep stable policy, retrieve the authorized manual section for the current device ID, provide only the relevant recent turns, and expose a small set of task-appropriate tools. Give a retrieval handle for the remaining manual and test that the agent can fetch it.

## 3. Template

```text
<task>{{current_task}}</task>
<known_state>{{small_verified_state_or_summary}}</known_state>
<sources>
  {{retrieved_passages_with_ids_and_provenance}}
</sources>
<available_actions>
  {{only_tools_needed_for_this_step}}
</available_actions>
Return the requested result. If missing evidence matters, retrieve it or ask;
do not infer it from a summary.
```

**Where this template sits in the full request:** the block is the assembled message for one step. The task, known state and sources go in the latest user message, after the cache boundary, and the available actions correspond to the tool list in the tool configuration. Stable system text and tool schemas stay in front, untouched.

## 4. Bad → good

The original example illustrates the transformation. Do not optimize the prompt by silently deleting safety policies, evidence requirements or tools that the task requires. For each edit, record what was removed, where that information can be fetched, and which eval case exercises the fallback.

## 5. Token and cost impact

Two offline examples replay the same ten-call support session, so you can see what these techniques do to the size of each request. All counts are **approx.** (about 4 characters per token). Nothing calls AWS.

| Design | Input tokens over 10 calls (approx.) | Change |
|---|---:|---:|
| Baseline: nothing removed | 21,967 | |
| Compaction at call 4 (technique 10 and 15) | 8,051 | about 63% fewer |
| Search index plus fetch on demand instead of a 58-order tool result (techniques 3, 11 and 14) | 6,959 | about 68% fewer |

Per call, the baseline jumps from 496 to 2,457 tokens when a large tool result arrives at call 3, and then stays above 2,500 for the rest of the session because that result is resent every time. Compaction brings call 4 down from 2,515 to 527. The retrieval design never lets the large result in, so call 3 is 593.

Read these numbers carefully:
- The summarizer in the compaction example is a **scripted function**, not a model. The numbers show the effect of the plumbing (trigger, kept tail, pinned facts). They say nothing about whether a real model's summary keeps what later steps need, and a real summary also costs an extra model call that this table does not include.
- The retrieval design replaces the tool definitions as well, and adds the cost of any `fetch` calls the agent decides to make. The table counts only the replayed calls.
- Fewer tokens is a saving only if the agent still answers correctly. Run your own golden set before and after, and use `tools/token_budget.py` to split your own requests by section and `tools/cost_model.py` to price all model, memory and service components with the [pricing snapshot](../../tools/pricing.yaml).

Run them yourself: `python -m examples.m05_compaction.compaction` and `python -m examples.m05_jit_retrieval.jit_retrieval`.

## 6. Agentic twist

Context selection changes what later tools can see. A tool-result handle must be authorized and retrievable; a summary must preserve a pointer to the source; a subagent result must declare uncertainty and provenance. Cache stable policy separately from mutable history and retrieval data.

## 7. Framework snippets

**Snippet status:** Both fragments are illustrative, not tested verbatim, require application-provided models/tools/policy, and make no AWS calls. The runnable offline examples for these techniques are [compaction with a preserve-list](../../examples/m05_compaction/README.md) and [just-in-time retrieval tools](../../examples/m05_jit_retrieval/README.md); the fragments below are not those examples. [Offline framework mock tests](../../tests/test_framework_mocks.py) cover selected cache and Memory paths only.

**Strands — illustrative fragment, not tested as written**

```python
from strands import Agent

agent = Agent(
    system_prompt=stable_policy,
    context_manager="auto",
)
```

**LangGraph / LangChain — illustrative fragment, not tested as written**

```python
from langchain.agents import create_agent
from langchain.agents.middleware import SummarizationMiddleware

agent = create_agent(
    model,
    tools=selected_tools,
    system_prompt=stable_policy,
    middleware=[SummarizationMiddleware(model=small_model, trigger=("tokens", 4000), keep=("messages", 20))],
)
```

The numerical example values above are configuration illustrations, not recommendations; tune against the pinned API version, model context and evals. Strands context-manager behavior and LangChain middleware signatures are documented in the repository's verification log, checked 2026-12-13.

## 8. Pitfalls

- Trimming can break tool-call/result sequences or delete a user constraint.
- Summarization is another model call and can distort facts.
- A preview is not the full tool result; validate retrieval handles and authorization.
- Tool search can omit a needed capability and introduce an extra call.
- RAG retrieval count is not a quality dial unless recall is measured.
- Guardrails only on the latest turn leave earlier or tool-provided untrusted text outside that screening pass.

## 9. Exercise and self-check quiz

**Exercise:** Design a context policy for a helpdesk agent with a long chat and a large diagnostic output. Keep only the recent exchange, a structured issue note and a short tool-result preview; use an authorized handle to recover the full diagnostic. Specify the quality checks.

<details><summary>Solution</summary>

Retain the user issue, device identifier, attempted actions, latest result and unresolved decision. Store the full output under a permission-checked handle. Test both a case answerable from the preview and one requiring exact details from the full result; compare tokens and ensure the tool-call transcript remains valid.

</details>

**Quiz**

1. Does a LangGraph trim operation necessarily update persisted graph state?
2. What must be counted when summarizing old turns?
3. Why is `allowedTools` not sufficient as the only tool-selection safety control?

<details><summary>Answers</summary>

1. No; trimming the model input can leave stored state unchanged.
2. Summary-model input/output and retries, plus the retained context and any later retrieval.
3. A narrow set can still contain unsafe tools or exclude required authorization checks; enforce permissions at the tool/service boundary.

</details>

## 10. Sources

- [Strands Bedrock provider and context management docs](https://strandsagents.com/docs/user-guide/) — checked 2026-12-13; installed API facts recorded in [verification log](../reference/verification-log.md).
- [LangChain AWS middleware](https://docs.langchain.com/oss/python/integrations/middleware/aws) and [LangChain agents](https://docs.langchain.com/oss/python/langchain/agents) — checked 2026-12-13.
- [Bedrock Knowledge Bases retrieval](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_Retrieve.html) — checked 2026-12-13.
- [Bedrock Knowledge Bases query configuration](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-test-config.html) — checked 2026-12-13.
- [Bedrock Guardrails prompt-attack filtering](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-prompt-attack.html) — checked 2026-12-13.
- [Amazon Bedrock pricing](https://aws.amazon.com/bedrock/pricing/) — checked 2026-12-13; consult current service/model rates.
- [Anthropic context engineering for agents](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents) — checked 2026-12-13.


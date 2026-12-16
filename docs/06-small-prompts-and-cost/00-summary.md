# Playbook summary: 38 ways to spend fewer tokens or agent-seconds

Use the effect as a hypothesis to test, not a guarantee. A count of fewer prompt tokens does not by itself establish lower total cost: cache writes, retrieval, summaries, model calls, memory events and Runtime duration may change too. Measures below are intentionally operational: compare the named usage fields or tool outputs against a baseline and keep the change only if quality is non-inferior on the same golden set.

Each technique ends with a **Quality guard:** the check to run before you keep the change, and the repository tool or test that runs it. Where a technique cannot change the model's output (for example service tiers or cost tags), the guard says so and names what to check instead. `tests/test_playbook.py` fails if a technique loses its guard.

## Where to start

You do not need all 38. Work in this order and stop when the bill is where you want it.

1. **Measure first.** Split one real request into its parts with `python -m tools.token_budget <spec file>` and fill in the [worksheet](./measurement-and-decision.md#3-template). You cannot pick a technique until you know which part is large.
2. **Find the part that dominates, using the [decision tree](./measurement-and-decision.md#decision-tree-my-agents-bill-is-high-where-do-i-look-first).** Repeated stable input points to caching (technique 7). Tool definitions, tool results or history point to techniques 9 to 16. Model choice points to 17 to 20, output and thinking to 21 to 24, memory to 25 to 33, and Runtime to 34 to 38.
3. **Change one thing, rerun the same evaluation, and keep or revert.** A smaller count that lowers quality is not a saving.

A worked example: in the five-call support conversation from [Tokens 101](../00-start-here/tokens-101.md), the system prompt and tool definitions were 72% of all input tokens (approx.). For a short, tool-using agent like that one, techniques 1, 7 and 12 are the natural first candidates. A long conversation behaves differently: its history and tool results grow with every call, so techniques 9 to 11 matter more. Measure your own request before you decide.

The tags say where each technique applies; see the [tag key](../reference/glossary.md#tags-used-in-the-lessons).

| # | Technique and details | Tag(s) | Expected effect to measure |
|---:|---|---|---|
| 1 | [Short, atomic instructions](./a-write-less.md#technique-1-short-atomic-instructions) | [Any] | Fewer repeated instruction tokens; verify completion and constraint adherence. |
| 2 | [Instructions or few-shot examples](./a-write-less.md#technique-2-instructions-or-few-shot-examples) | [Any] | Smaller of the two prompt forms for equal task quality; compare prompt counts and evals. |
| 3 | [Reference by ID; retrieve just in time](./a-write-less.md#technique-3-reference-by-id-and-retrieve-just-in-time) | [Any] | Less inline context when the retrieved slice is smaller; add retrieval-call cost and recall errors. |
| 4 | [Remove filler and duplicated context; parameterize](./a-write-less.md#technique-4-remove-filler-and-duplicate-context) | [Bedrock] | Fewer repeated input tokens; check that placeholders resolve and meaning is unchanged. |
| 5 | [Bedrock Prompt Optimization](./a-write-less.md#technique-5-bedrock-prompt-optimization) | [Bedrock] | Candidate rewrite may be more concise; measure the candidate, quality, optimization cost and limits before use. |
| 6 | [Use emphasis proportionately](./a-write-less.md#technique-6-use-emphasis-proportionately) | [Any] | Fewer over-triggered instructions or conflict errors; measure behavior, not just characters. |
| 7 | [Prompt caching](./b-reuse.md#technique-7-bedrock-prompt-caching) | [Bedrock] [Strands] [LangGraph] | Repeated eligible prefix moves to cache-read/write buckets; compare all input usage buckets and effective rates. |
| 8 | [Client-side/semantic response caching](./b-reuse.md#technique-8-application-response-caching) | [LangGraph] [Any] | Fewer duplicate model calls on safe repeats; track hit rate, staleness and cache lookup cost. |
| 9 | [Trim conversation history](./c-context-hygiene.md#technique-9-trim-conversation-history) | [Strands] [LangGraph] | Less repeated history; check unresolved references, tool-call integrity and task success. |
| 10 | [Summarize old turns](./c-context-hygiene.md#technique-10-summarize-old-turns) | [Strands] [LangGraph] [AC-Runtime] | Lower retained history after summary, offset by summary inference; score fact retention and total tokens. |
| 11 | [Offload and clear tool results](./c-context-hygiene.md#technique-11-offload-or-clear-tool-results) | [Strands] [LangGraph] [AC-Runtime] | Smaller subsequent model inputs; count retrievals and verify referenced details remain available. |
| 12 | [Minimize and selectively load tools](./c-context-hygiene.md#technique-12-minimize-and-select-tools) | [AC-Runtime] [LangGraph] [Strands] | Fewer tool-schema tokens per call; measure tool-selection accuracy and discovery overhead. |
| 13 | [Isolate subtasks with agents](./c-context-hygiene.md#technique-13-isolate-subtasks-with-subagents) | [Strands] [LangGraph] | Smaller worker context is possible; measure end-to-end tokens including handoffs and summaries. |
| 14 | [Retrieve, do not stuff (RAG)](./c-context-hygiene.md#technique-14-retrieve-do-not-stuff) | [Bedrock] | Fewer irrelevant passages in the prompt; count retrieved tokens and evaluate answer grounding/recall. |
| 15 | [Compact into structured notes](./c-context-hygiene.md#technique-15-compact-into-structured-notes) | [Any] | Smaller active history; include compaction calls and test whether later tasks retain required facts. |
| 16 | [Apply Guardrails to the needed text](./c-context-hygiene.md#technique-16-apply-guardrails-to-the-needed-text) | [Bedrock] [Strands] [LangGraph] | Potentially less repeated screening input; verify supported scope, safety coverage and current unit charges. |
| 17 | [Right-size the model by task](./d-model-choice.md#technique-17-right-size-the-model-by-task) | [Bedrock] | Potentially lower model cost/latency; compare task-level price and quality on the same evals. |
| 18 | [Route to an appropriate model](./d-model-choice.md#technique-18-route-to-an-appropriate-model) | [Bedrock] | Hard tasks can use a stronger route while simpler tasks use a lighter one; measure router overhead and misroutes. |
| 19 | [Use service tiers or batch where eligible](./d-model-choice.md#technique-19-service-tiers-and-batch) | [Bedrock] | Different rate/throughput or queue behavior; use current model/Region pricing and latency tests. |
| 20 | [Consider distillation or provisioned throughput later](./d-model-choice.md#technique-20-distillation-and-provisioned-throughput) | [Bedrock] | May change unit economics at suitable scale; compare total lifecycle and capacity costs, not token count alone. |
| 21 | [Constrain output shape and length](./e-output-and-thinking.md#technique-21-constrain-output-shape-and-length) | [Any] | Fewer output tokens; evaluate completeness, readability and downstream parsing. |
| 22 | [Set a realistic output cap](./e-output-and-thinking.md#technique-22-set-a-realistic-output-cap) | [Bedrock] | Lower maximum generation and quota reservation; ensure valid answers are not truncated. |
| 23 | [Use extended/adaptive thinking selectively](./e-output-and-thinking.md#technique-23-use-thinking-modes-selectively) | [Bedrock] | Avoid paying for unnecessary reasoning on simple steps; compare reasoning quality and total usage. |
| 24 | [Use structured output](./e-output-and-thinking.md#technique-24-use-structured-output) | [Bedrock] [Strands] | Less formatting prose and fewer parse retries; include schema overhead and validate correctness. |
| 25 | [Use memory rather than replaying full history](./f-agentcore-memory.md#technique-25-memory-instead-of-replaying-history) | [AC-Memory] | Retrieved facts can replace transcript replay; count memory retrieval, event and inference usage. |
| 26 | [Choose only useful memory strategies](./f-agentcore-memory.md#technique-26-choose-memory-strategies-deliberately) | [AC-Memory] | Avoid unused extraction/consolidation and records; evaluate what the agent actually recalls. |
| 27 | [Tune retrieval breadth and score](./f-agentcore-memory.md#technique-27-tune-memory-retrieval) | [AC-Memory] [Strands] | Fewer or more relevant records in context; measure recall, false retrievals and request economics. |
| 28 | [Scope retrieval with namespaces](./f-agentcore-memory.md#technique-28-scope-retrieval-with-namespaces) | [AC-Memory] | Exclude irrelevant actors/sessions/strategies; test isolation and retrieval coverage. |
| 29 | [Constrain custom extraction instructions](./f-agentcore-memory.md#technique-29-constrain-memory-extraction) | [AC-Memory] | Fewer irrelevant memories and retrieval tokens; count model usage and check schema-safe behavior. |
| 30 | [Batch events and set expiry intentionally](./f-agentcore-memory.md#technique-30-batch-events-and-set-expiry) | [AC-Memory] [Strands] | Amortize per-event minimums when content can be batched; compare event count/bytes and read paths. |
| 31 | [Sanitize before writing memory](./f-agentcore-memory.md#technique-31-sanitize-memory-before-writing) | [AC-Memory] | Keep injected or irrelevant content out of future retrieval; test attack handling and false positives. |
| 32 | [Use snapshot checkpoints where appropriate](./f-agentcore-memory.md#technique-32-use-snapshot-checkpoints-carefully) | [LangGraph] [AC-Memory] | Snapshot retrieval work can be bounded independently of thread history; compare ListEvents calls, latency and migration risk. |
| 33 | [Separate personal memory from factual RAG](./f-agentcore-memory.md#technique-33-separate-memory-and-rag) | [AC-Memory] | Retrieve the right knowledge source; compare context size, freshness and grounded accuracy. |
| 34 | [Profile active Runtime CPU and memory](./g-agentcore-runtime.md#technique-34-profile-runtime-consumption) | [AC-Runtime] | Locate compute vs I/O wait and billed memory time; use telemetry and the cost model, not wall time alone. |
| 35 | [Tune idle/lifetime limits and stop finished sessions](./g-agentcore-runtime.md#technique-35-bound-runtime-session-lifetime) | [AC-Runtime] | Reduce avoidable warm memory time; weigh against cold starts and lost ephemeral state. |
| 36 | [Bound iterations, tokens and tool timeouts](./g-agentcore-runtime.md#technique-36-bound-agent-work) | [AC-Runtime] | Cap runaway inference and tool loops; measure timeouts, retries, incomplete tasks and spend. |
| 37 | [Keep environment configuration lean](./g-agentcore-runtime.md#technique-37-keep-runtime-configuration-lean) | [AC-Runtime] | Avoid configuration-limit failures and duplicated prompt payload; measure prompt source and deployment footprint. |
| 38 | [Trace, tag and allocate costs](./g-agentcore-runtime.md#technique-38-observe-and-allocate-costs) | [AC-Runtime] [Bedrock] | Attribute spend and expose high-cost stages; telemetry helps explain usage but is not a billing report. |

## Source and evidence note

This table summarizes techniques rather than reporting measured savings. The verified source set, including the AWS Bedrock and AgentCore documentation and Strands/LangChain APIs, is linked on each group page and was checked **2026-12-13**. For the one committed caching ledger, see [the existing measured-by-script estimate](../../examples/m07_bedrock_prompt_caching/ledger.md); it is **approx.** and offline. Nothing on these pages was measured against live AWS. Every ledger is offline and approximate, so measure your own workload before you rely on a number.


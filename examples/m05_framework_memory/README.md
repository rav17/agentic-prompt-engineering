# Memory, RAG and context hygiene in Strands and LangGraph

| File | What it shows |
|---|---|
| `strands_memory.py` | `context_manager` with `Offload.drop("*").when(preserve_recent=4)` bounds the re-sent history; `Offload.truncate("tool_results", ...)` cuts a large tool result to a preview. `agent.state` keeps durable facts that you inject into the user turn on purpose. |
| `langgraph_memory.py` | A checkpointer (short-term, per `thread_id`), a store (long-term, across threads) and a `before_model` middleware that trims messages. |
| `context_tools.py` | Framework-free helpers: choose chunks by score and token budget, wrap them in a random-suffix untrusted tag, shrink big tool results. |
| `kb_retriever.py` | `Retrieve` against a Bedrock Knowledge Base with an injectable client. Tests use botocore `Stubber`, which checks calls against the real service model. |

## Run from the repository root

```bash
python -m examples.m05_framework_memory.strands_memory
python -m examples.m05_framework_memory.langgraph_memory
python -m pytest examples/m05_framework_memory -q
```

## Expected output (offline)

```text
keep_recent=None: {"messages_sent_per_call": [1, 3, 5, 7, 9, 11], "input_tokens_per_call": [27, 55, 85, 120, 157, 190], ...}
keep_recent=4:    {"messages_sent_per_call": [1, 3, 5, 5, 5, 5], "input_tokens_per_call": [27, 55, 85, 102, 109, 107], ...}
large tool result: {'tool_output_chars': 22100, 'chars_sent_to_model': 898}
```

Token counts are approximate. The window run sends fewer input tokens per call but still remembers `origin` and `destination`, because those live in `agent.state`, not in the trimmed history. That is the main idea: **keep durable facts outside the transcript and re-inject only what the next step needs.**

**Two things to know about the Strands context manager:**

* It replaces the older `conversation_manager` classes (`SlidingWindowConversationManager`, `SummarizingConversationManager`), which the repository's [Strands guide](../../docs/08-frameworks/strands/guide.md) records as deprecated. Do not combine the two.
* By default it archives what it removes and adds a `retrieve_context` tool so the model can fetch it back. That tool's schema is sent on every call (about 360 approximate tokens here), which is more than a short conversation saves. `window()` turns the archive off; turn it on only when dropped content may be needed again. A test measures this.

## What belongs where

| Information | Put it in | Why |
|---|---|---|
| Role, rules, stop conditions | System prompt | Stable, cacheable prefix |
| Facts about this user or request | `agent.state` / store, injected into the user turn | Changes per request; keeps the prefix stable |
| Policy text and manuals | Knowledge Base, retrieved on demand | Too big to resend; changes without redeploying |
| Old turns | Trimmed or summarized | Their cost repeats on every call |
| Big tool results | Shrunk before they enter the transcript | The model re-reads them on every later call |

Lessons: [Context engineering](../../docs/05-context-engineering/context-budget.md) and [Structured notes and memory](../../docs/05-context-engineering/structured-notes-memory.md).

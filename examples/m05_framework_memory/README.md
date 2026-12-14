# Memory, RAG and context hygiene in Strands and LangGraph

| File | What it shows |
|---|---|
| `strands_memory.py` | `SlidingWindowConversationManager` bounds the re-sent history. `agent.state` keeps durable facts that you inject into the user turn on purpose. |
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
window_size=None: {"messages_sent_per_call": [1, 3, 5, 7, 9, 11], ...}
window_size=4:    {"messages_sent_per_call": [1, 3, 4, 4, 4, 4], ...}   # bounded; exact numbers may differ by 1
```

The window run sends fewer input tokens in total but still remembers `origin` and `destination`, because those live in `agent.state`, not in the trimmed history. That is the main idea: **keep durable facts outside the transcript and re-inject only what the next step needs.**

## What belongs where

| Information | Put it in | Why |
|---|---|---|
| Role, rules, stop conditions | System prompt | Stable, cacheable prefix |
| Facts about this user or request | `agent.state` / store, injected into the user turn | Changes per request; keeps the prefix stable |
| Policy text and manuals | Knowledge Base, retrieved on demand | Too big to resend; changes without redeploying |
| Old turns | Trimmed or summarized | Their cost repeats on every call |
| Big tool results | Shrunk before they enter the transcript | The model re-reads them on every later call |

Lessons: [Context engineering](../../docs/05-context-engineering/context-budget.md) and [Structured notes and memory](../../docs/05-context-engineering/structured-notes-memory.md).

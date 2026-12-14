# Compaction with a preserve-list

A small offline compaction function for an agent's message history. It uses the support-agent session from [`m05_context_budget`](../m05_context_budget/README.md).

What `compact` does:

1. Does nothing while the history is under a token trigger.
2. Keeps the newest few messages verbatim, but never a huge one (such as a big tool result). The kept tail always starts on a user message.
3. Asks a summarizer for a summary of everything older. Here the summarizer is a scripted function, so the example needs no model. In production it is a model call.
4. Checks every `Pin` (a fact later steps need) against the summary. A missing fact is restored by code, so a lossy summary cannot silently drop the customer's "original payment method only" constraint or an order ID.
5. Folds the summary into the first retained user message, or into the pending user message, so the roles still alternate.

`run_session` replays the ten-call session with and without compaction and reports approx. input tokens per call. `SESSION_NOTES` shows the same state as a structured notes file, which can replace the prose summary (see the [structured notes lesson](../../docs/05-context-engineering/structured-notes-memory.md)).

All counts are **approx.** (about 4 characters per token). Nothing calls AWS or the network. A scripted summarizer proves the plumbing (trigger, tail, pins), not the quality of a real model's summary. Test that with a golden set.

## Run from the repository root

```bash
python -m examples.m05_compaction.compaction
python -m pytest examples/m05_compaction -q
```

See the lesson at [compaction-summarization.md](../../docs/05-context-engineering/compaction-summarization.md).

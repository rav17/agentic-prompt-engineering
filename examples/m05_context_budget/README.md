# Context budget ledger

A small offline script that builds a request spec for each of the ten model calls in a support-agent session and prints a per-section ledger. It reuses `tools.token_budget` for the counting, so the sections match the library's ledger: `system`, `tools`, `memory`, `history`, `retrieved`, `user` and `output`.

The session has a stable system prompt, three tool schemas, ten user turns and one large tool result (58 order lines). Every call re-sends everything, so you can see:

- which sections repeat on every call (system prompt, tool schemas),
- which section grows (history),
- the one step where the tool result arrives, and
- which section is the largest at each call, flagged in the ledger.

All counts are **approx.** (about 4 characters per token). Nothing calls AWS or the network. The order data, names and policy are original teaching examples.

## Run from the repository root

```bash
python -m examples.m05_context_budget.context_budget
python -m pytest examples/m05_context_budget -q
```

The other two m05 examples build on this scenario:

- [`m05_compaction`](../m05_compaction/README.md) compacts the history and keeps required facts.
- [`m05_jit_retrieval`](../m05_jit_retrieval/README.md) returns IDs and previews instead of the full tool result.

See the lesson at [context-budget.md](../../docs/05-context-engineering/context-budget.md).

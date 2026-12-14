# Just-in-time retrieval tools

Two small offline tools for an agent that keeps references in context and loads details on demand:

- `search(query, caller)` returns a short index: `id | title | preview | ~size`. It never returns full text.
- `fetch(doc_id, caller, offset, max_chars)` returns one document. The application's cap (1,200 characters) wins over whatever the model asks for. A cut document ends with a notice that says how many characters remain and which `offset` to use next.

Design points the tests check:

- **The caller comes from the application, not the model.** A record owned by another customer returns exactly the same error as a missing ID, so an ID guess reveals nothing.
- **Errors steer.** A bad query or offset says what to try next.
- **Output is data.** Fetched text is wrapped in a `<document>` tag. The tag helps readability. It is not a security boundary.

`per_call_inputs_jit` replays the support session from [`m05_context_budget`](../m05_context_budget/README.md), with the 58-order tool result replaced by a four-line search index, and compares approx. input tokens per call.

All counts are **approx.** (about 4 characters per token). Nothing calls AWS or the network. The order and policy text are original teaching examples.

## Run from the repository root

```bash
python -m examples.m05_jit_retrieval.jit_retrieval
python -m pytest examples/m05_jit_retrieval -q
```

See the lesson at [just-in-time-retrieval.md](../../docs/05-context-engineering/just-in-time-retrieval.md).

# Tool results that fit in context

Two read-only tools over an in-memory list of support tickets. No framework, no model, no network.

- `search_tickets(status, limit, cursor)` returns one short page and a footer that says how many tickets were left out and the exact call that fetches the next page.
- `get_ticket(ticket_id, offset)` returns a short preview of the body and the `offset` for the next chunk.
- Bad calls return `error: ...` text that says what was wrong and what a valid call looks like.

The ticket data and tools are original teaching examples. Nothing here calls AWS.

## Run from the repository root

```bash
python -m examples.m04_tool_results.tool_results
python -m pytest examples/m04_tool_results -q
```

The tests cover paging without repeats, the limit clamp, a bad cursor, an unknown status, an unknown ticket, wrong argument names, truncated previews and the size gap between a page and a full dump (measured with `tools.tokens.approx_tokens`, offline **approx.**).

See the lesson at [tool-results-pagination-errors.md](../../docs/04-agentic-prompt-design/tool-results-pagination-errors.md).

# ReAct loop, built by hand

A small order-status agent loop with no framework and no network. A scripted model stands in for the LLM so you can see exactly what the application does around it:

1. Send the transcript to the model.
2. Find the `Action: tool[argument]` line. Discard any text after it, including a `Result:` the model made up.
3. Validate the tool name, run the real tool, and append its real `Result:`.
4. Repeat until the model writes `Final:` or the iteration limit is reached.

Tool failures come back as `error: ...` observations that say how to fix the call, so the model can retry instead of crashing the loop.

The order data and tools are original teaching examples. Nothing here calls AWS.

## Run from the repository root

```bash
python -m examples.m03_react_loop.react_loop
python -m pytest examples/m03_react_loop -q
```

The tests cover the happy path, an invented result, a malformed argument, an unknown tool, the iteration cap, and a reply with neither an action nor a final answer.

See the lesson at [react-tool-loop.md](../../docs/03-reasoning-and-acting/react-tool-loop.md).

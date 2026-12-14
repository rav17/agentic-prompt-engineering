# Router with a confidence threshold and fallback

A small request router with no framework and no network. A scripted classifier stands in for the LLM so you can see what the application checks around it:

1. The classifier returns JSON with a `label` and a `confidence`.
2. The application rejects output that does not parse, has a label outside the allowlist, or has a confidence outside 0 to 1.
3. A confidence below the threshold goes to the `clarify` fallback. The label is kept so a person can review it.
4. An accepted route returns the read-only tools that handler may use. No route includes a payment tool, because routing picks a handler and does not authorize an action.

The labels, tools and messages are original teaching examples. Nothing here calls AWS.

## Run from the repository root

```bash
python -m examples.m03_router.router
python -m pytest examples/m03_router -q
```

The tests cover a confident route, a low-confidence fallback, the threshold boundary, a label outside the allowlist, malformed output (six variants), a classifier that tries to choose the fallback itself, and a check that no route exposes a money-moving tool.

See the lesson at [routing.md](../../docs/03-reasoning-and-acting/routing.md).

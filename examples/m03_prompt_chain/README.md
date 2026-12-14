# Prompt chain with validation gates

A three-step support chain with no framework and no network. A scripted model stands in for the LLM so you can see what the application does between steps:

1. **extract**: pull `order_id` and `issue` from a customer message as JSON.
2. **decide**: choose one next step from a fixed list. The step sees the validated facts, not the raw message.
3. **draft**: write a short reply that mentions the order id and does not promise a refund.

After each step the application validates the output. A failed check triggers one retry with the error text added to the prompt. If the retry also fails, the chain stops and reports which step failed. Nothing later runs on bad data.

The order ids, categories and messages are original teaching examples. Nothing here calls AWS.

## Run from the repository root

```bash
python -m examples.m03_prompt_chain.prompt_chain
python -m pytest examples/m03_prompt_chain -q
```

The tests cover the happy path, context isolation between steps, a retry after invalid JSON, stopping after repeated failure, a forbidden next step, and a reply that promises a refund.

See the lesson at [prompt-chaining.md](../../docs/03-reasoning-and-acting/prompt-chaining.md).

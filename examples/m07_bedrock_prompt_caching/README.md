# Bedrock prompt caching: Acme Outdoor support agent

This runnable example compares three versions of the same small customer-support conversation:

1. **Uncached:** resend the tool definitions and policy prompt every turn.
2. **Stable cached prefix:** place the tools and static system policy before a cache checkpoint; keep each question in the changing message.
3. **Broken prefix:** add a changing timestamp to the system policy before the checkpoint. Each turn writes a different prefix.

The policy and tools are original teaching examples. `FakeBedrockRuntime` makes every command work offline; its token counts are **approx.**, not a bill or a prediction of AWS cache hits. To try the live examples, configure `.env` and explicitly set `PEL_LIVE=1` as described in the repository's [live-mode guide](../../docs/00-start-here/how-to-use.md).

## Run from the repository root

```bash
python -m examples.m07_bedrock_prompt_caching.converse_raw
python -m examples.m07_bedrock_prompt_caching.strands_agent
python -m examples.m07_bedrock_prompt_caching.langgraph_agent
python -m tools.token_budget examples/m07_bedrock_prompt_caching/spec.yaml
```

In the raw comparison, inspect `cacheWriteInputTokens` and `cacheReadInputTokens`. The stable prefix is written on the first request and read on later requests. The timestamp variant has no matching prefix, so it repeatedly writes. Real AWS reuse is best-effort and can vary by model, Region, server, TTL and request timing.

See the lesson at [02-prompt-caching.md](../../docs/07-aws/bedrock/02-prompt-caching.md). The committed approximate ledger is [ledger.md](ledger.md).

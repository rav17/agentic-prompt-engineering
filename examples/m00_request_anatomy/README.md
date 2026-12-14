# Request anatomy: what one conversation sends, call by call

A small support agent for a camping shop answers three messages and uses two tools. A scripted reply stands in for the model, so nothing here calls AWS and the numbers never change between runs.

The point is to see what each model call carries:

1. The system prompt and the tool definitions, identical on every call.
2. The whole conversation so far: earlier user messages, earlier replies, tool calls and tool results.
3. The newest message.

`request_anatomy.py` builds the request for each of the 5 model calls and counts it with the library's approximate counter (characters divided by 4, plus 3 tokens per message). It prints the input size of each call, the size of the scripted reply (the output), the running total, and a per-section breakdown of the last call.

## Run from the repository root

```bash
python -m examples.m00_request_anatomy.request_anatomy
python -m pytest examples/m00_request_anatomy -q
```

## Try these changes

- Shorten `SYSTEM` by one rule and rerun. Every call gets smaller, so the saving is multiplied by 5.
- Delete the second tool. Watch the `tools` section and the first call.
- Make `POLICY_RESULT` three times longer. Which later calls grow, and by how much?
- Add a sixth step. Does the input per call grow by the same amount each time?

All counts are **approx.** They are not a bill and they do not match every model's tokenizer.

See the lessons [Tokens 101](../../docs/00-start-here/tokens-101.md) and [Anatomy of an agent prompt](../../docs/00-start-here/prompt-anatomy.md).

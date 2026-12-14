# Error recovery and stopping rules

Three small controls around a tool loop, enforced in code. No framework, no model, no network, and no real sleeping.

- `call_with_retry`: retries only `TransientError`, with delays of `base_delay`, `2x`, `4x`, and a hard attempt budget. Bad-input errors are not retried, because the same call will fail the same way.
- `RepeatedCallDetector`: the first identical call runs, the second gets a "change the arguments or answer" warning without running the tool, and the third stops the loop.
- `run_guarded`: a loop with an iteration cap that returns a status saying why it stopped: `final`, `max_iterations`, `repeated_call` or `tool_unavailable`.

A scripted model stands in for the LLM. The invoice data and tools are original teaching examples.

## Run from the repository root

```bash
python -m examples.m04_error_recovery.recovery
python -m pytest examples/m04_error_recovery -q
```

In real code, pass `time.sleep` as `sleep` and add jitter to the delay.

See the lesson at [error-recovery-stopping.md](../../docs/04-agentic-prompt-design/error-recovery-stopping.md).

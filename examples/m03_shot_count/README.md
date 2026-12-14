# Zero-shot, one-shot and few-shot: measure before adding examples

One classifier task, three prompt variants that differ only in the number of worked examples. The script reports the prompt size of each variant, its pass rate on six golden cases, and how many extra prompt tokens each additional correct answer costs.

## Run from the repository root

```bash
python -m examples.m03_shot_count.shot_count
python -m pytest examples/m03_shot_count -q
```

## Expected output (offline, scripted replies)

```text
variant     tokens  pass rate
zero-shot       43       0.50
one-shot        75       0.67
few-shot       145       1.00
one-shot vs zero-shot, extra tokens per extra pass: 32.0
few-shot vs one-shot,  extra tokens per extra pass: 35.0
```

Token counts depend on `tools.tokens.approx_tokens` and are labelled approximate. The pass rates come from **scripted** replies chosen to show a typical pattern: zero-shot confuses "exception" messages that mention a request ID with status queries. They are not a measurement of any model. Replace the scripted replies with live replies (`PEL_LIVE=1`) before you decide.

## How to read the result

* If a richer prompt does not raise the pass rate, the extra tokens buy nothing. Keep the cheaper prompt.
* If it does, multiply "extra tokens per extra pass" by your monthly call volume and input price. Compare that with the business cost of one wrong classification.

Lesson: [Zero-shot, one-shot and few-shot](../../docs/03-reasoning-and-acting/zero-one-few-shot.md).

# Self-consistency: majority vote with a tie rule

A small voting helper with no framework and no network. A scripted model stands in for N sampled answers from the same prompt:

1. Call the model N times with the same prompt. Each reply ends in `Answer: <value>`.
2. Extract the last `Answer:` line and normalize it (`26`, `26.0` and `$26` count as one answer).
3. Count votes. If two answers share the top count, **abstain**. If the top answer has less than `min_agreement` of all samples, abstain. Unparseable samples count against agreement.
4. Return the answer and a status (`consensus`, `tie`, `low_agreement`, `no_valid_answer`) so the caller can escalate instead of guessing.

The scripted samples are original teaching data, not output from a real model. They show the vote logic, not how often a real model disagrees with itself. Nothing here calls AWS.

## Run from the repository root

```bash
python -m examples.m03_self_consistency.self_consistency
python -m pytest examples/m03_self_consistency -q
```

See the lesson at [self-consistency.md](../../docs/03-reasoning-and-acting/self-consistency.md).

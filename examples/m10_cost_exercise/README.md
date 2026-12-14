# Cost optimization exercise: cut inference cost without losing quality

A Strands coordinator handles a small workload: a crew mobilization, a status query and an off-topic question. The exercise starts from a deliberately wasteful configuration and applies one optimization per step, keeping every earlier change. Every step is measured on the same four things: model calls, tokens, cost, and quality on each request's checks.

| Step | Change | Technique |
|---|---|---|
| 1-2 | Baseline: verbose prompt, all seven tools, a 10-message prior conversation pasted in. Measure it. | Measure before optimizing |
| 3 | Concise system prompt (`workforce/prompts/coordinator.md`) | System prompt optimization |
| 4 | Keep only the newest 2 history messages | Input token optimization |
| 5 | Only the tools the workload needs, one-sentence descriptions | Tool description optimization |
| 6 | A small model classifies each request; each route gets only its own tools | Model routing |
| 7 | Status queries answered in code from the tool; off-topic gets a fixed reply | Fewer LLM invocations |
| 8 | Prompt caching of the stable prefix | Caching |
| 9 | `max_tokens` on the large model | Output token control |
| 10 | Compare all steps: saving against the baseline, and whether quality ever dropped | Verify quality |

## Run from the repository root

```bash
python -m examples.m10_cost_exercise.exercise
python -m pytest examples/m10_cost_exercise -q
```

## Expected output (offline)

```text
Step Change                                     Large Small     In   Out  CacheR  CacheW  Cost vs base  Quality
1-2  Baseline: verbose, all tools, full history     7     0  14505   290       0       0          0.0%     0/3
3    Concise system prompt                          7     0  11439   115       0       0        -24.7%     3/3
4    Less context: newest 2 history messages        7     0  10480   115       0       0        -30.7%     3/3
5    Fewer, shorter tools                           7     0   6735   115       0       0        -54.2%     3/3
6    Small model routes each request                7     3   5586   166       0       0        -64.4%     3/3
7    Code answers status and off-topic              4     2   3919   107       0       0        -75.2%     3/3
8    Prompt caching of the stable prefix            4     2    411   107    2562     946        -89.0%     3/3
9    Output cap (max_tokens=200)                    4     2    411   107    2562     946        -89.0%     3/3
```

Costs use the model prices in `tools/pricing.yaml` (snapshot dated in that file) for the large model (`PEL_MODEL_ID`) and the small model (`PEL_SMALL_MODEL_ID`).

## How to read it

* **The biggest single saving is fewer tool schemas (step 5).** Every schema is re-sent on every model call.
* **Routing adds calls but lowers cost (step 6).** Three small-model calls are cheaper than the tool schemas they keep away from requests that don't need them.
* **Code beats a model for fixed decisions (step 7).** A regex finds `REQ-####`; the status needs no model at all.
* **Quality went up, not down.** The verbose prompt tells the model to help with anything, so it recommends restaurants and writes long answers that fail the length checks. Cheaper and better can go together, but only measurement shows it.

## Limits of the offline run

* The model's replies are scripted per request and per prompt. Token counts are approximate.
* The fake applies the documented 512-token cache minimum, but real cache behaviour depends on the model.
* `max_tokens` is sent in the request (a test checks it), but the fake does not truncate, so step 9 changes nothing offline.
* Run with `PEL_LIVE=1` to measure a real model before you rely on any percentage.

## Exercise

Add a fourth request type, such as an exception report ("the hotel has no booking for REQ-1001"), with its own checks. Which steps change its cost, and does any optimization break it?

Lessons: [Module 06: small prompts, small bills](../../docs/06-small-prompts-and-cost/README.md), [measure and decide](../../docs/06-small-prompts-and-cost/measurement-and-decision.md).

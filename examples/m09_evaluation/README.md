# Evaluation: prompts, agents, workflows and multi-agent systems

Measure before and after every prompt change. These examples cover the four levels of evaluation, from one prompt up to a multi-agent system, offline first and with AgentCore Evaluations for deployed agents.

| Level | Question | What to measure | Tool here |
|---|---|---|---|
| 1. One prompt | Does this prompt produce the right output? | Keywords, format, JSON fields, length | `evals/judge.py`, `ab_runner.py` (two prompts) |
| 2. One agent | Did the agent take the right path? | Tool order, forbidden tools, call count | `trajectory_eval.py` |
| 3. A workflow | Did the whole request reach the right outcome? | Final phase, approvals, escalations, calls, cost | `capstone/test_capstone.py` |
| 4. A multi-agent system | Did each agent do its part, and was the split worth it? | Per-agent trajectories, total calls and tokens against a single-agent baseline | `trajectory_eval.py` per worker, `examples/m04_multi_agent/single_vs_multi.py` |

Semantic quality (is the answer accurate, safe, well formatted?) can be scored at any level with an LLM judge (`llm_judge.py`). It costs model tokens and can be inconsistent, so put deterministic checks first.

## Files

| File | What it does |
|---|---|
| `ab_runner.py` | Sends two system prompts to a model on the same golden cases, judges the replies, and picks a winner: a variant that fails a `critical` case cannot win; then pass rate; then fewer tokens. |
| `trajectory_eval.py` | Scores a tool-call sequence: expected order, forbidden tools, call limit. |
| `llm_judge.py` | A separate model call that scores accuracy, format and safety from 1 to 3. |
| `prompt_registry.py` | File-based prompt versions with character and token diffs. |
| `agentcore_eval.py` | Amazon Bedrock AgentCore Evaluations: `Evaluate` requests with ground truth, a CI quality gate, and the three built-in trajectory rules for offline checks. |

## Run from the repository root

```bash
python -m examples.m09_evaluation.ab_runner
python -m examples.m09_evaluation.trajectory_eval
python -m examples.m09_evaluation.llm_judge
python -m examples.m09_evaluation.agentcore_eval
python -m pytest examples/m09_evaluation -q
```

## Expected output (`ab_runner`, offline)

The runner compares the verbose and the optimized coordinator prompts from `workforce/prompts/`:

```text
"prompt_a": {"pass_rate": 0.33, "tokens": 2611, "failed_critical": ["out-of-scope"], ...}
"prompt_b": {"pass_rate": 1.0,  "tokens": 1218, "failed_critical": [], ...}
"winner": "b",
"reason": "a fails critical case(s): out-of-scope"
```

Token counts are approximate. Offline, the replies come from each case's `scripted` field, so these numbers show how the runner reads results. They are not a measurement of either prompt. With `PEL_LIVE=1` the same code calls Bedrock and ignores the scripted replies.

## Quick start

```python
from examples.m09_evaluation.trajectory_eval import TrajectorySpec, evaluate

spec = TrajectorySpec(
    expected_tools=["check_availability", "search_flights", "search_hotels"],
    forbidden_tools=["book_travel"],
    max_calls=5,
)
print(evaluate(["check_availability", "search_flights", "search_hotels"], spec).score)  # 1.0
```

```python
from examples.m09_evaluation.llm_judge import SAMPLE_FACTS, SAMPLE_RESPONSE, judge_response

print(judge_response(SAMPLE_RESPONSE, SAMPLE_FACTS))  # offline: a scripted verdict
```

## Common mistakes

* **Judging fixed answers instead of model output.** An A/B test must send each prompt to the model, or it measures nothing.
* **Averaging away a safety failure.** A prompt that passes more cases but breaks a scope or approval rule should lose. Mark such cases `critical`.
* **Trusting an LLM judge without spot checks.** Compare a sample of its scores with your own judgement first.
* **Reading offline pass rates as quality.** Scripted replies test the harness. Measure quality live.

Lessons: [LLM-as-judge](../../docs/09-evaluation-and-safety/01-llm-as-judge.md), [regression and A/B tests](../../docs/09-evaluation-and-safety/02-regression-and-ab.md), [golden datasets](../../docs/09-evaluation-and-safety/03-golden-datasets.md), [AgentCore Evaluations](../../docs/07-aws/agentcore-evaluations/01-evaluations.md).

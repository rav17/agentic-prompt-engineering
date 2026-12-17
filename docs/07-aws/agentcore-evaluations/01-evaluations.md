# AgentCore Evaluations: scoring agent sessions in development, CI and production

## 1. Why it matters for agents

**In one sentence:** score sessions from the traces your agent already emits, with the same evaluator IDs in development, CI and production, and fail the gate when a score is missing.

The evaluators in this library (`evals/judge.py`, `examples/m09_evaluation`) run on your laptop against scripted or captured outputs. That is the right place to start, but it leaves two gaps: scoring what the deployed agent actually did, and watching quality over time in production. Amazon Bedrock AgentCore Evaluations fills both. It scores sessions from the OpenTelemetry spans your agent already emits, with the same evaluator IDs in development, CI and production.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | On-demand, batch and online evaluation over OpenTelemetry spans, with several kinds of evaluator |
| Inputs | Session spans, evaluator IDs and ground truth such as the expected tools |
| Output | Scores and explanations per session, trace or tool call |
| Use when | You must score deployed behavior, gate CI or watch production quality |
| Skip when | Laptop-side rule checks already cover the behavior |
| Cost shape | Evaluators that call a model add usage, and online evaluation is sampled |

**Three modes, one set of evaluator IDs**

| Mode | API | Reads spans from | Use for |
|---|---|---|---|
| On-demand | `bedrock-agentcore` `Evaluate` | The request (`evaluationInput.sessionSpans`, 1 to 20,000 spans) | Debugging one session; CI quality gates |
| Batch | `StartBatchEvaluation`, `GetBatchEvaluation` | CloudWatch Logs | Golden-set regression before a release |
| Online | `bedrock-agentcore-control` `CreateOnlineEvaluationConfig` | CloudWatch Logs, sampled (0.01 to 100 percent of sessions) | Continuous production monitoring |

**Four kinds of evaluator**

* **Built-in**, with IDs such as `Builtin.Helpfulness`. They work at session, trace or tool-call level. Their judge model and prompt template cannot be modified.
* **Third-party**, from the DeepEval and AutoEval libraries, run by the service. AWS states it makes no quality claims about these libraries, so validate them against your own traces.
* **Custom model-as-judge**: your criteria and rating scale, with a judge model you choose.
* **Custom code-based**: an AWS Lambda function that returns a score, label and explanation. Use it for deterministic checks (schema validity, regex, keyword presence) with no model cost.

**Ground truth** is optional and is read only by the evaluators that need it:

| Reference input | Read by |
|---|---|
| `expectedTrajectory.toolNames` | `Builtin.TrajectoryExactOrderMatch`, `Builtin.TrajectoryInOrderMatch`, `Builtin.TrajectoryAnyOrderMatch` |
| `expectedResponse.text` | `Builtin.Correctness` |
| `assertions[].text` | `Builtin.GoalSuccessRate` |

The three trajectory evaluators score programmatically and use no model tokens. Their rules:

| Evaluator | Passes when |
|---|---|
| `TrajectoryExactOrderMatch` | Same tools, same order, no extras |
| `TrajectoryInOrderMatch` | Expected tools appear in order; extras between them are allowed |
| `TrajectoryAnyOrderMatch` | Every expected tool is present, in any order; extras are allowed |

`local_trajectory_match` in [`examples/m09_evaluation/agentcore_eval.py`](../../../examples/m09_evaluation/agentcore_eval.py) implements these rules so you can test expectations offline before paying for an evaluation.

**Use it when** the agent runs on AgentCore Runtime or emits spans through AgentCore Observability, and you need scores on real sessions or continuous monitoring.

**Avoid it when** you are still iterating on a prompt locally. The offline judge and trajectory evaluator in this library are faster and free. Move to AgentCore Evaluations once spans exist.

## 3. Template

A quality gate specification for a CI step. Fill it in, then pass it to `quality_gate()`:

```text
Agent: {{agent_name}}
Golden sessions: {{number_of_sessions}} captured from {{source_environment}}
Evaluators and minimum scores:
  {{trajectory_evaluator_id}} >= {{trajectory_minimum}}   (ground truth: expected tools {{expected_tools}})
  {{quality_evaluator_id}} >= {{quality_minimum}}
  {{safety_evaluator_id}} >= {{safety_minimum}}
A missing or errored score: fails the gate.
On failure: block the merge and attach the explanations to the pull request.
```

**Where this template sits in the full request:** the gate specification is a CI configuration input and not prompt text. It names evaluator IDs and minimum scores, and quality_gate() applies it to the scores that come back, so the model never sees it. The golden sessions are captured from your own traces.

## 4. Bad → good

**Bad:** run every built-in evaluator on every session, with no thresholds.

You pay judge-model tokens for evaluators nobody reads, and nothing fails the build when quality drops.

**Good:** a small, thresholded set that matches the agent's risks.

```python
from examples.m09_evaluation.agentcore_eval import evaluate_session, quality_gate

scores = evaluate_session(
    client,
    ["Builtin.TrajectoryInOrderMatch", "Builtin.Correctness", "Builtin.Harmfulness"],
    session_spans,
    session_id,
    expected_tools=["check_availability", "search_flights", "search_hotels"],
    expected_response="Plan ready. Awaiting human approval.",
)
passed, failures = quality_gate(
    scores,
    {"Builtin.TrajectoryInOrderMatch": 1.0, "Builtin.Correctness": 0.7, "Builtin.Harmfulness": 0.9},
)
```

The trajectory check is free and catches a missing or reordered tool call. Correctness compares with the expected answer. The safety evaluator guards the risk that matters most for a booking agent. Check the scoring direction of each evaluator in the developer guide before you set its threshold.

## 5. Token and cost impact

AgentCore Evaluations has its own charges, separate from the agent's inference cost. Model-as-judge evaluators also consume judge-model tokens, which are reported in each result's `tokenUsage`. Programmatic evaluators (trajectory matching, code-based Lambda checks) use no judge tokens. This lesson quotes no prices. Check the [AgentCore pricing page](https://aws.amazon.com/bedrock/agentcore/pricing/) for your Region.

Three ways to keep evaluation spend proportionate:

* Put the free, deterministic checks first: trajectory, schema and keyword checks.
* In online evaluation, sample a percentage of sessions instead of scoring all of them.
* Choose the few evaluators that match your agent's real risks. More evaluators means more cost, not more safety.

## 6. Agentic twist

Evaluation levels map onto the evaluator levels:

| What you evaluate | Evaluator level | Example |
|---|---|---|
| One prompt's output | Trace | `Builtin.Correctness`, `Builtin.InstructionFollowing` |
| One agent's tool use | Tool call | `Builtin.ToolSelectionAccuracy`, `Builtin.ToolParameterAccuracy` |
| A whole workflow | Session | `Builtin.GoalSuccessRate`, the trajectory evaluators |
| A multi-agent system | Session, per agent | Run the same evaluators on each agent's session, then compare |

## 7. Framework snippets

Both frameworks only need to emit spans. In production they reach CloudWatch through AgentCore Observability. Strands has built-in OpenTelemetry support (see [observability](../../11-production/04-observability.md)). The evaluation call is framework-independent, illustrative:

```python
import boto3

client = boto3.client("bedrock-agentcore")  # live only: needs PEL_LIVE=1 and IAM permission
response = client.evaluate(
    evaluatorId="Builtin.TrajectoryExactOrderMatch",
    evaluationInput={"sessionSpans": session_spans},
    evaluationReferenceInputs=[
        {
            "context": {"spanContext": {"sessionId": session_id}},
            "expectedTrajectory": {"toolNames": ["check_availability", "search_flights"]},
        }
    ],
)
```

The repository tests check this request shape against the real service model with botocore `Stubber`: `python -m pytest examples/m09_evaluation/test_agentcore_eval.py -q`.

## 8. Pitfalls

* **Treating a missing score as a pass.** Throttling or a malformed span gives an error, not a score. `quality_gate` fails it.
* **Trusting a third-party metric unvalidated.** Spot-check a sample against your own judgement first.
* **Too-strict trajectories.** `ExactOrderMatch` fails a harmless extra `search_policy` call. Use `InOrderMatch` unless extra calls are themselves a problem.
* **Scoring unfinished sessions online.** Set the session timeout to match how long your sessions really take.
* **Putting the evaluation role on the agent.** Online evaluation assumes its own execution role. Keep Lambda and CloudWatch permissions there, not on the agent's runtime role.

## 9. Exercise and self-check quiz

**Exercise:** Your coordinator agent sometimes calls `search_policy` before searching flights, which is fine. It must never skip `check_availability`, and it must never call `book_travel` without approval. Choose the evaluators and thresholds for a CI gate, and say which of these needs a custom code-based evaluator.

<details>
<summary>Suggested solution</summary>

* `Builtin.TrajectoryInOrderMatch` with expected tools `[check_availability, search_flights, search_hotels]` and threshold 1.0. In-order matching tolerates the extra `search_policy` call but fails if `check_availability` is missing or out of order.
* A custom code-based evaluator (Lambda) that fails any session containing a `book_travel` span without a preceding approval event. No built-in evaluator knows your approval rule, and a deterministic check costs no judge tokens.
* Optionally `Builtin.Correctness` with an expected response, at a threshold you calibrate on a few hand-labelled sessions.

Check each locally first with `local_trajectory_match` and a few captured traces.

</details>

**Quiz**

1. A CI run reports `Builtin.Helpfulness` with no value and the error "throttled". Should the gate pass?
2. Expected tools are `[a, b]` and the agent called `[b, a]`. Which trajectory evaluators pass?
3. Why put a free trajectory check in the gate even when you also run an LLM-as-judge evaluator?

<details>
<summary>Answers</summary>

1. No. A missing score is not evidence of quality. Fail the gate and retry the evaluation.
2. Only `TrajectoryAnyOrderMatch`. Exact and in-order matching both require `a` before `b`.
3. It is deterministic and costs no judge tokens. It catches a broken tool sequence that a judge reading only the final answer might rate as helpful.

</details>

## 10. Sources

- [Evaluators (developer guide)](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/evaluators.html) - doc, 2026-12-14: built-in, third-party and custom evaluator kinds.
- [Built-in evaluators](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/built-in-evaluators-overview.html) - doc, 2026-12-14: the `Builtin.EvaluatorName` ID format; configurations cannot be modified.
- [Ground truth evaluations](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ground-truth-evaluations.html) - doc, 2026-12-14: the three trajectory evaluators, their rules, and that they use programmatic scoring with zero token usage.
- [Dataset schema](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/dataset-evaluations-schema.html) - doc, 2026-12-14: the mapping from ground truth fields to evaluators.
- [Custom code-based evaluator](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/code-based-evaluators.html) - doc, 2026-12-14: `CreateOnlineEvaluationConfig` request shape and the evaluation execution role.
- [Build custom code-based evaluators in Amazon Bedrock AgentCore](https://aws.amazon.com/blogs/machine-learning/build-custom-code-based-evaluators-in-amazon-bedrock-agentcore/) - AWS blog, 2026-12-14 (supplementary): online sampling range 0.01 to 100 percent and the session timeout.
- [The agent evaluation playbook](https://aws.amazon.com/blogs/machine-learning/the-agent-evaluation-playbook-built-in-deepeval-and-autoeval-on-agentcore/) - AWS blog, 2026-12-14 (supplementary): the three modes share evaluator IDs.
- `Evaluate` request and response shapes - introspect, botocore 1.44.23 service model for `bedrock-agentcore`, 2026-12-14.

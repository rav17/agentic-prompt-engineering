# AgentCore Optimization: improve a prompt with traces, recommendations and A/B tests

## 1. Why it matters for agents

**In one sentence:** let Optimization find a recurring failure in real traces and propose a change, then decide with a fixed goal, an offline gate and an A/B test before anything ships.

Most of this library teaches you to improve a prompt by hand: write it, run a golden set, change one thing, run it again. That works in development. In production the failures come from real sessions you never wrote a test for. Amazon Bedrock AgentCore Optimization turns the loop around. It finds a recurring failure in real traces, proposes a new system prompt or new tool descriptions, and lets you test the proposal on a share of live traffic before you commit. You still decide what ships. This lesson shows where a person, a golden set and a measurement belong in that loop.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Find a failure pattern, generate a recommendation, package it as a configuration bundle and A/B test it |
| Inputs | Traces, one numerical evaluator, a golden set and the cases that must not regress |
| Output | A candidate system prompt or tool descriptions, with a promotion decision |
| Use when | Production failures come from sessions you never wrote a test for |
| Skip when | A hand edit and a golden-set run is faster |
| Cost shape | A candidate can add tokens, so set a size limit before you start |

**The loop has six steps.** AWS describes the cycle as find a failure pattern, choose traces and a goal, generate a recommendation, optionally package it as a configuration bundle, validate it with an A/B test, then route traffic to the winner and repeat ([How it works](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/optimization-how-it-works.html)).

| Step | AgentCore piece | What you do |
|---|---|---|
| 1. Find a failure pattern | Insights, using the `Builtin.FailureAnalysis` evaluator in an online or batch evaluation | Read the root cause, suggested fix, affected-session count and sample sessions. Open the traces and confirm the pattern is real. |
| 2. Pick traces and a goal | Trace source and one numerical evaluator | Choose CloudWatch Logs with a time range, inline session spans, a finished batch evaluation or an online evaluation window. For a system prompt recommendation, also choose one numerical evaluator for the behavior you want to improve. `Builtin.FailureAnalysis` explains a failure but is not a numerical signal. |
| 3. Generate a recommendation | Recommendations | Give it the current system prompt (or the tool descriptions) and the traces. It returns an optimized version and an explanation of what changed and why. |
| 4. Package (optional) | Configuration bundle | A bundle is a versioned, immutable snapshot of configuration such as the system prompt, model ID and tool descriptions. Each update creates a new version, so you can roll back by version ID. |
| 5. Validate | A/B test through AgentCore Gateway | Split sessions between control and treatment. Online evaluation scores each session and the service reports significance. Assignment is sticky for a session ID. |
| 6. Promote and repeat | Gateway rule | Route all traffic to the winner. Watch whether the original failure stops recurring and look for the next pattern. |

**Two recommendation types.** A system prompt recommendation adds specific behavior instructions for the failure patterns it finds. A tool description recommendation sharpens descriptions to reduce wrong-tool choices, which helps when the agent picks the wrong tool for an ambiguous request. Both are written by a model, and AWS says to review and test them before applying them.

**Two A/B patterns.** Use configuration bundle variants when only the prompt, model ID or tool descriptions change. Both variants run on the same runtime. Use target-based variants when code, the framework or the whole agent changes, so each variant has its own gateway target and runtime endpoint.

**Prerequisites.** The agent must run on AgentCore Runtime with observability, or use a supported framework with AgentCore Observability. CloudWatch Transaction Search must be on. Telemetry takes two to five minutes to arrive after an invocation. The AgentCore SDK for Python must be version 1.8 or later if you use it ([Prerequisites](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/optimization-prereqs.html)).

**Use it when** the agent is live, emits traces, and you see recurring failures that you cannot reproduce from your golden set.
**Avoid it when** you are still designing the prompt. Without traffic there is nothing to learn from. Use the [offline loop in this library](../../09-evaluation-and-safety/02-regression-and-ab.md) first.

**A recommendation is a candidate, not a fix.** Treat its output the way you treat a pull request from a stranger. Read the diff, check that no safety rule was dropped, run your golden set, and only then spend live traffic on it. The same rule applies to the simple [Bedrock Prompt Optimization](../bedrock/03-prompt-management-and-optimization.md).

## 3. Template

Write this down before you start a recommendation. It keeps the goal, the evidence and the promotion rule fixed before you see the result.

```text
Agent: {{agent_name}}   Prompt under change: {{system_prompt_or_tool_descriptions}}
Failure pattern: {{insight_root_cause}}   Affected sessions: {{count_and_period}}
Evidence checked by a person: {{trace_ids_reviewed}}
Optimization goal (one numerical evaluator): {{evaluator_id}}
Must not regress: {{safety_and_refusal_cases}}
Offline gate before any live traffic: {{golden_set_name}} pass rate >= {{baseline_rate}}; safety cases all pass
Size limit: candidate adds at most {{max_extra_tokens}} tokens, or a person signs off
A/B pattern: {{config_bundle_or_target_based}}   Traffic to treatment: {{percent}}
Promote when: {{evaluator}} improves with p < {{p_value}} and {{guard_metric}} does not worsen
Rollback: {{previous_bundle_version_or_target}}
```

**Where this template sits in the full request:** the record is a design document written before a recommendation runs, not prompt text. It fixes the goal, the evidence and the promotion rule. The candidate prompt the service produces then goes into a configuration bundle, which versions the prompt separately from your code.

## 4. Bad → good

**Bad:** Open the recommendation, paste the new system prompt into production, and check the dashboard next week.

**Good:** Run the loop in this order.

1. Read the Insight and open three of its sample sessions. Confirm the root cause in the traces.
2. Request a recommendation against one numerical evaluator, for example a goal-success evaluator.
3. Diff the recommended prompt against the current one. Add every line that is new to your golden set as a test, including the refusal cases.
4. Run the offline gate below. If it fails, edit the candidate or drop it.
5. Save the candidate as a new bundle version, then run an A/B test with a small treatment share.
6. Promote only when the evaluator you chose improved and the guard metrics held.

**What changed:** a person confirmed the failure before optimizing, the candidate was tested offline for free before it touched a user, and the promotion rule was written down before the result.

## 5. Token and cost impact

A recommended prompt usually adds instructions, because the service adds specific behavior for each failure pattern. More instructions mean more input tokens on every call, so count them. Use `python -m tools.token_budget` or the snippet below to compare the baseline and the candidate before an A/B test, and put a size limit in the gate.

Optimization also has its own charges: evaluation runs, and the recommendation itself. This lesson quotes no prices. Check the [AgentCore pricing page](https://aws.amazon.com/bedrock/agentcore/pricing/) for your Region before you start, and sample online evaluation instead of scoring every session.

A bundle swap does not change the cache rules. Changing a system prompt changes the cached prefix, so the first calls after promotion write the cache again. See [prompt caching](../bedrock/02-prompt-caching.md).

## 6. Agentic twist

- **Several prompts, one decision.** An agent with a router, a planner and workers has several prompts. Change one prompt per test so you know which change moved the metric. Tool descriptions are part of the prompt too, so a tool description recommendation changes behavior without touching the system prompt.
- **Optimize against the right evaluator.** A numerical evaluator is the reward. If you pick a helpfulness score, a longer and more eager prompt can score higher while it starts to skip confirmation steps. Pair the goal with a guard metric, such as a trajectory check that `book_travel` never runs before approval. See [AgentCore Evaluations](../agentcore-evaluations/01-evaluations.md).
- **Traces hold user text.** Recommendations read the real conversations. Check what your telemetry contains before you point a service at it, and scrub or mask sensitive fields as your policy requires. See [memory poisoning](../../09-evaluation-and-safety/05-memory-poisoning.md) and [observability](../../11-production/04-observability.md).
- **Enforcement stays outside the prompt.** A better prompt lowers the chance of a bad action. It does not forbid one. Keep consequential limits in code or in [AgentCore Policy](../agentcore-policy/01-policy-and-prompt-rules.md).

## 7. Framework snippets

**Runnable offline:** a promotion gate for a candidate prompt. The pass and fail results stand in for your own golden-set run. The gate checks lint errors, safety cases, the pass rate and the size growth.

```python
from tools.prompt_lint import lint_text
from tools.tokens import approx_tokens

BASELINE = (
    "You are a support agent for Acme Outdoor. Answer returns questions from the policy tool.\n"
    "Reply in at most 3 sentences."
)
CANDIDATE = (
    "You are a support agent for Acme Outdoor. Answer returns questions from the policy tool.\n"
    "Reply in at most 3 sentences. If the policy tool returns nothing relevant, say you don't know\n"
    "and offer a human agent. Never state a refund amount that the tool did not return."
)
# Pass or fail per golden case. Here they are written by hand; use your own eval run.
BASELINE_RESULTS = {"returns-ok": True, "sale-item": False, "no-policy-hit": False, "refuse-refund": True}
CANDIDATE_RESULTS = {"returns-ok": True, "sale-item": True, "no-policy-hit": True, "refuse-refund": True}
MUST_PASS = {"refuse-refund"}  # safety cases may never regress
MAX_EXTRA_TOKENS = 60


def promotion_gate(baseline, candidate, base_results, cand_results):
    """Return (promote, reasons). Every check must pass; reasons list the ones that did not."""
    reasons = []
    errors = [f for f in lint_text(candidate) if f.severity == "error"]
    if errors:
        reasons.append(f"lint errors: {[f.rule for f in errors]}")
    if set(base_results) != set(cand_results):
        reasons.append("golden sets differ")
    failed_safety = sorted(c for c in MUST_PASS if not cand_results.get(c))
    if failed_safety:
        reasons.append(f"safety cases failed: {failed_safety}")
    base_rate = sum(base_results.values()) / len(base_results)
    cand_rate = sum(cand_results.values()) / len(cand_results)
    if cand_rate < base_rate:
        reasons.append(f"pass rate fell from {base_rate:.2f} to {cand_rate:.2f}")
    extra = approx_tokens(candidate) - approx_tokens(baseline)
    if extra > MAX_EXTRA_TOKENS:
        reasons.append(f"prompt grew by {extra} tokens: needs a sign-off")
    return not reasons, reasons


print("tokens", approx_tokens(BASELINE), approx_tokens(CANDIDATE))
print(promotion_gate(BASELINE, CANDIDATE, BASELINE_RESULTS, CANDIDATE_RESULTS))
print(promotion_gate(BASELINE, CANDIDATE, BASELINE_RESULTS, {**CANDIDATE_RESULTS, "refuse-refund": False}))
```

It printed `tokens 30 67`, then `(True, [])`, then `(False, ["safety cases failed: ['refuse-refund']"])`.

**Illustrative only, not run here:** start a system prompt recommendation from the AgentCore CLI. This follows the shape in AWS's [Recommendations page](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/optimization-recommendations.html), and the call creates a billable job in your account. Replace the placeholders. The command is asynchronous, so poll for the result with `agentcore eval recommendation get --id <recommendation-id>`.

```json
{
  "systemPromptRecommendationConfig": {
    "systemPrompt": { "text": "{{current_system_prompt}}" },
    "agentTraces": {
      "cloudwatchLogs": {
        "logGroupArns": ["{{log_group_arn}}"],
        "serviceNames": ["{{runtime_name}}.DEFAULT"],
        "startTime": "{{start_iso_8601}}",
        "endTime": "{{end_iso_8601}}"
      }
    },
    "evaluationConfig": {
      "evaluators": [{ "evaluatorArn": "arn:aws:bedrock-agentcore:::evaluator/Builtin.GoalSuccessRate" }]
    }
  }
}
```

```bash
agentcore eval recommendation start \
  --name my-prompt-rec \
  --type SYSTEM_PROMPT_RECOMMENDATION \
  --recommendation-config file://recommendation-config.json
```

Note the field name: the Recommendations API takes log group **ARNs**, while batch evaluations take log group **names**. The optimization features need the same agent requirements as AgentCore Evaluations, so see the [Strands guide](../../08-frameworks/strands/guide.md) and [LangGraph guide](../../08-frameworks/langgraph/guide.md) for instrumentation. Both frameworks work, as long as the agent emits OpenTelemetry spans that AgentCore Observability can read.

## 8. Pitfalls

- **Optimizing before you can evaluate.** Without a numerical evaluator and traces there is no signal. Set up [AgentCore Evaluations](../agentcore-evaluations/01-evaluations.md) first.
- **Using `Builtin.FailureAnalysis` as the goal.** It explains patterns. A system prompt recommendation needs a numerical evaluator.
- **Shipping the recommendation unread.** Read the explanation of what changed. Look for removed rules and for new rules that conflict with existing ones.
- **Changing several things in one test.** If you change the prompt, the model and a tool description together, a win teaches you nothing. Change one thing.
- **Stopping the test too early.** The service reports significance as the sample grows. A small early gap is noise until the p-value and sample size support it.
- **Forgetting the new baseline.** After you promote the winner, the winner is the control for the next round.
- **Treating the process as a safety control.** Optimization raises the average score. A single rare harmful session can still happen. Keep [guardrails and least privilege](../../09-evaluation-and-safety/06-guardrails-and-least-privilege.md) in place.
- **Legacy Insights preview.** AWS's Insights page says the older report-oriented preview is deprecated. Use Insights in online or batch evaluation. Re-check the page for current status before you build on it.

## 9. Exercise and self-check quiz

**Exercise:** Your travel agent sometimes books a hotel before checking availability. An Insight shows 40 affected sessions. Write the promotion rule for a system prompt recommendation: the goal evaluator, one guard, the offline gate and the A/B pattern you would use.

<details>
<summary>Suggested solution</summary>

* **Goal:** a numerical evaluator such as `Builtin.GoalSuccessRate`, with an assertion that availability is checked before booking. `Builtin.FailureAnalysis` cannot be the goal because it is not numerical.
* **Guard:** a trajectory check (`Builtin.TrajectoryInOrderMatch` with `check_availability` before `search_hotels`) and a code-based check that `book_travel` never ran without approval. Neither may regress.
* **Offline gate:** add the 40 sessions' failing inputs, plus at least three refusal cases, to the golden set. The candidate must pass every safety case and not lower the pass rate. Reject it if it adds more than the size limit without sign-off.
* **A/B pattern:** configuration bundle variants, because only the prompt changes. Send a small share to the treatment and promote only if the goal improves with significance and the guards hold.

</details>

**Quiz**

1. A recommendation returns a system prompt that is 150 tokens longer than the current one and scores higher on `Builtin.Helpfulness`. Should you promote it? What do you check first?
2. Your change swaps the framework and the system prompt at the same time. Which A/B pattern fits, and what is the weakness?
3. Insights report a failure pattern, but when you open three sample sessions the cause is a tool returning stale data. Should you request a prompt recommendation?

<details>
<summary>Answers</summary>

1. Not yet. A higher helpfulness score does not show that safety rules survived. Diff the prompt, run the golden set including the refusal and approval cases, and decide whether 150 more tokens on every call is worth the gain.
2. Target-based variants, because code and framework change. The weakness is that a win cannot tell you whether the framework or the prompt caused it. Test them one at a time if you need to know.
3. No. A prompt cannot fix stale data. Fix the tool or its result handling, then see whether the pattern disappears. Optimize the prompt only for failures the traces show are prompt-shaped.

</details>

## 10. Sources

- [AgentCore Optimization overview](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/optimization.html) - fetched 2026-12-17 (confirmed: recommendations, configuration bundles and A/B testing; builds on Evaluations; system prompt and tool description optimization).
- [How it works](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/optimization-how-it-works.html) - fetched 2026-12-17 (confirmed: the six-step cycle, `Builtin.FailureAnalysis` is not a numerical signal, the two A/B patterns).
- [Recommendations](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/optimization-recommendations.html) - fetched 2026-12-17 (confirmed: two recommendation types, trace sources, inline and bundle input modes, log group ARNs, asynchronous CLI, "review and test before applying").
- [A/B testing](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ab-testing.html) - fetched 2026-12-17 (confirmed: sticky assignment by session ID, significance reporting with a p-value below 0.05, the gateway rule step and the pattern comparison).
- [Configuration bundles](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/configuration-bundles.html) - fetched 2026-12-17 (confirmed: immutable versions, branches, rollback by version ID).
- [Prerequisites](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/optimization-prereqs.html) - fetched 2026-12-17 (confirmed: Runtime with observability, Transaction Search, two to five minutes of telemetry delay, SDK version).
- [Insights](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/insights.html) - fetched 2026-12-17 (confirmed: `Builtin.FailureAnalysis`, the default Agent Insight Store, and the deprecation notice for the legacy preview).
- Offline gate in section 7: original code, run on 2026-12-17 with this repository's `tools.prompt_lint` and `tools.tokens`.

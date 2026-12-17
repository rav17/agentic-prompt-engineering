# AgentCore Runtime: cost and lifecycle

This guide distinguishes code-based Runtime agents from the managed Harness and uses no live AWS resource.

## 1. Why it matters for agents

**In one sentence:** CPU is billed on use and memory while a session lives, so set idle and lifetime limits from measurements and save state before a session ends.

AgentCore Runtime supports agent code in isolated microVM sessions with usage-based CPU and memory billing. Because agents often wait on model or tool responses, CPU time and wall-clock session time are different. Lifecycle controls can limit idle memory time and bound work, but state must be persisted before shutdown. Cost attribution requires both traces and billing data.

## 2. The technique

**At a glance.** Runtime runs your agent code; you pay for active compute and for memory while a session is alive. Each row links to the details below. The labels in the headings say which product a technique applies to ([key](../../reference/glossary.md#tags-used-in-the-lessons)).

| Topic | What to remember | What to do |
|---|---|---|
| [What you pay for](#runtime-metering-dimensions) | CPU and memory are billed per second (1-second and 128 MB minimums). CPU is not billed while the agent waits on I/O; memory is, until the session ends or v2 reclaims it after 120 s idle. | Measure CPU-seconds and memory-time separately. Do not price a session as wall-clock CPU. |
| [How long a session lives](#session-lifecycle-and-stop) | Idle timeout defaults to 900 s, maximum lifetime to 28,800 s (8 h). Session state is lost when it ends. | Call `stop_runtime_session` when done. Save anything durable to Memory or a store first. |
| [Bounding the loop](#bound-agent-loop) | Harness defaults: `maxIterations` 75, `timeoutSeconds` 3,600. Code-based agents have no limits unless you add them. | Set iteration, time and token caps in code, and return a resumable result when one triggers. |
| [Configuration size](#runtime-env-and-prompts) | Environment variables are limited to 4 KB in total. | Keep prompts in versioned files or a prompt store, and secrets in a secrets service. |
| [Seeing the cost](#observe-and-allocate-runtime-costs) | Traces show what ran; only billing data shows what you paid. | Tag resources at creation, trace each stage, and check against Cost Explorer. |


### <a id="runtime-metering-dimensions"></a>Lesson 1 — Runtime metering dimensions [AC-Runtime]

For Runtime microVM consumption, the pricing page documents per-second actual CPU and memory consumption, a **1-second minimum**, a **128 MB minimum memory** and memory reclamation after **120 seconds** idle for Runtime v2. CPU is not billed during I/O wait when no background process consumes CPU; memory remains billable during the session lifecycle until it is reclaimed/terminated. Billing includes system overhead and code storage may be separately charged. Source: [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/), fetched 2026-12-13 while verifying the Runtime technique page.

**Measure:** active CPU-seconds, memory size/time, cold starts, session duration, code artifact storage and data transfer. Verify usage against Cost Explorer/CUR.
**Trade-off:** Runtime traces expose workload, but do not alone prove billed amounts.

### <a id="session-lifecycle-and-stop"></a>Lesson 2 — Session lifecycle and stop [AC-Runtime]

For microVM Runtime, `idleRuntimeSessionTimeout` defaults to **900 seconds** and `maxLifetime` to **28,800 seconds**; permitted values are **60–28,800 seconds**, with idle timeout no greater than max lifetime. Instances compute permits **60–1,209,600 seconds**, subject to its capacity-provider lifetime. `stop_runtime_session` terminates a finished session early. Sources fetched 2026-12-13 for the Runtime technique page: [Runtime lifecycle settings](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-lifecycle-settings.html), [StopRuntimeSession API](https://docs.aws.amazon.com/bedrock-agentcore/latest/APIReference/API_StopRuntimeSession.html) and [Harness cost controls](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-operations.html).

**Measure:** billed memory-time, idle sessions, cold starts and incomplete resume attempts.
**Trade-off:** Shorter idle limits can create more cold starts. Session state is ephemeral; persist needed data separately.

### <a id="bound-agent-loop"></a>Lesson 3 — Bound agent execution [AC-Runtime]

Harness provides `maxIterations`, `timeoutSeconds`, `maxTokens`, and configured lifecycle limits. The documented `maxIterations` default is **75**, `timeoutSeconds` default **3,600**, `idleRuntimeSessionTimeout` default **900**, and `maxLifetime` default **28,800**; verify these in the current service docs before relying on them. Custom code-based agents need their own model/tool loop limits.

**Measure:** limit triggers, completed tasks, retries, tool-call counts, latency and usage.
**Trade-off:** A hard cap may interrupt valid work; return resumable partial state or a clear escalation result.

### <a id="runtime-env-and-prompts"></a>Lesson 4 — Keep runtime environment configuration small [AC-Runtime]

Runtime environment variables have a verified aggregate **4 KB** limit ([AgentCore Runtime quotas](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html), fetched 2026-12-13). Keep secrets in an approved secrets/identity system and use variables for small configuration values. Load large prompt assets by a versioned file or managed prompt reference.

**Measure:** deployment configuration size, prompt load errors, actual prompt duplication and version consistency.
**Trade-off:** External prompt retrieval adds dependency/permissions; packaged files need deployment updates.

### <a id="observe-and-allocate-runtime-costs"></a>Lesson 5 — Observe and allocate costs [AC-Runtime] [Bedrock]

AgentCore Observability provides traces/logs/metrics; Harness emits model/tool/memory activity. Use CloudWatch traces for diagnosis and AWS billing exports for actual charge verification. Apply tags at resource creation and use application inference profiles where supported; Budgets and Cost Anomaly Detection are alerting controls. Recommendations can propose prompt/tool changes from traces and should be evaluated before adoption.

**Measure:** cost per completed task, stage attribution, tool/retry rates and quality.
**Trade-off:** Logging has cost/privacy implications, and tags do not necessarily propagate to resources created separately.

### CLI deployment guidance

The current official AgentCore CLI is installed with `npm install -g @aws/agentcore`; the code-based getting-started guide (fetched 2026-12-13) lists Node.js **20.12 or later**, Python 3.10 or later and `uv` as prerequisites. `agentcore create --name X` with no `--template` creates a managed harness project, and a code-based project needs a `--template` such as `agent-python-strands`. The guide lists Strands, LangChain and the Vercel AI SDK as frameworks for code-based agents, so LangGraph code is brought as user code rather than from a dedicated template. Recheck current CLI docs before deployment.

**No deployment is performed here.** Creating/deploying a Runtime can create billable resources and requires explicit approval.

## 3. Template

**Illustrative policy template—not a complete Harness schema, validated configuration or deployment.** Values are placeholders and no AWS resource is created.

```yaml
# Illustrative Harness lifecycle and execution policy. Set values from measurements.
maxIterations: {{validated_iteration_limit}}
timeoutSeconds: {{task_deadline}}
maxTokens: {{output_budget}}
lifecycle:
  idleRuntimeSessionTimeout: {{idle_limit}}
  maxLifetime: {{session_limit}}
```

For a code-based agent, implement equivalent limits in application code and tool clients. Do not assume a YAML snippet is a deployable complete Harness configuration.

**Where this template sits in the full request:** the YAML is an illustrative lifecycle policy and not prompt text. Lifecycle and iteration limits are Harness or Runtime settings, or equivalent code in your own agent loop, while the system prompt stays a separate field.

## 4. Bad → good

**Bad:** Leave sessions alive until the provider's maximum and estimate CPU cost from elapsed time.

**Good:** Instrument CPU, memory, I/O waits and session idleness, set measured lifecycle limits, stop finished sessions, and verify billed usage in AWS cost data.

## 5. Token and cost impact

Runtime compute is not a prompt-token measurement. Use `python -m tools.cost_model runtime` with active CPU time and memory segments; choose the appropriate plan in the committed [`tools/pricing.yaml`](../../../tools/pricing.yaml). Add model, memory, gateway and storage usage separately. The calculator estimate is not a bill; no dollars or live measurements are stated here.

## 6. Agentic twist

Runtime hosts the agent process; its session lifecycle does not guarantee durable conversation state. Store durable state in Memory or a workflow store before stopping. A model/tool wait can lower CPU consumption while memory remains in use, so profile both dimensions.

## 7. Framework snippets

**Snippet status:** Both fragments are illustrative and not tested verbatim; model/tools/limits are application-provided, and they neither configure nor deploy AgentCore Runtime. There is no corresponding runnable Runtime example; [offline framework mock tests](../../../tests/test_framework_mocks.py) cover selected model/Memory paths, not Runtime lifecycle, deployment or limit enforcement.

**Strands — illustrative fragment, not tested as written**

```python
from strands import Agent
from strands.models import BedrockModel

agent = Agent(
    model=BedrockModel(model_id=model_id, max_tokens=output_limit),
    system_prompt=bounded_agent_policy,
    tools=tools,
)
```

**LangGraph / LangChain — illustrative fragment, not tested as written**

```python
from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware

agent = create_agent(
    model,
    tools=tools,
    system_prompt=bounded_agent_policy,
    middleware=[ModelCallLimitMiddleware(run_limit=run_limit)],
)
```

Application code must separately enforce request deadlines, per-tool timeouts, retries and Runtime session lifecycle.

## 8. Pitfalls

- Runtime v2 idle memory reclamation is not the same setting as session idle timeout.
- CPU I/O-wait behavior does not imply memory is free while the session remains active.
- Lifecycle values/defaults may change; verify official docs before deployment.
- Runtime pricing has v2 and committed-baseline variants; `tools/cost_model.py` selects a configured plan. Legacy v1 usage status remains unresolved in [Q12](../../reference/open-questions.md#not-verified-in-research).
- Environment limits and model output limits are separate.
- No AWS resources or live calls were used in this lesson.

## 9. Exercise and self-check quiz

**Exercise:** Plan a no-deploy experiment for a tool-using agent. Specify telemetry for CPU/memory, idle time, model usage, tool latency, completion and cold-start behavior.

<details><summary>Solution</summary>

Use offline or existing trace data to map each stage and record task timestamps, active CPU/memory, model usage, tool waits and final outcome. Compare with billing exports. Propose lifecycle limits only after identifying normal completion distribution and preserving state required for a resumed task.

</details>

**Quiz**

1. A session runs 10 minutes but spends 9 of them waiting on a model and tools. A teammate prices it as 10 minutes of CPU. What is wrong, and what is still billed during the waits?
2. A user closes the chat after the answer, and the session sits idle with the defaults. For how long can memory stay billable, and what do you change?
3. Your Harness agent hits `maxIterations` halfway through a refund workflow. What should the agent return, and why does it matter that session state is ephemeral?
4. You put a 6 KB system prompt into an environment variable. What happens, and where should it go?

<details><summary>Answers</summary>

1. CPU is not billed during I/O wait when no background process consumes CPU, so the CPU charge covers only active time. Memory is still billed through the waits until the session ends or is reclaimed.
2. Up to the idle timeout, which defaults to 900 seconds (15 minutes), unless Runtime v2 reclaims idle memory sooner (120 seconds). Call `stop_runtime_session` when the work is finished and set an idle timeout from measured behavior.
3. A resumable partial state or a clear escalation result, with the progress saved to Memory or a workflow store first. Session state does not survive the session ending.
4. Environment variables are limited to 4 KB in total, so the deployment fails or the value is rejected. Package the prompt as a versioned file or reference it from a managed store.

</details>

## 10. Sources

- [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/) — fetched 2026-12-13 (confirmed: per-second billing, 1-second and 128 MB minimums, 120-second v2 idle reclaim).
- [Runtime lifecycle settings](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-lifecycle-settings.html) — fetched 2026-12-13 (confirmed: 900 s and 28,800 s defaults, ranges).
- [AgentCore Runtime limits](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html) — fetched 2026-12-13 (confirmed: 4 KB environment variables).
- [AgentCore Harness operations and cost controls](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-operations.html) — fetched 2026-12-13 (confirmed: `maxIterations` 75, `timeoutSeconds` 3,600).
- [AgentCore CLI quickstart](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-get-started-cli.html) — fetched 2026-12-13 (confirmed: npm install, Node.js 20.12, templates).
- [StopRuntimeSession API](https://docs.aws.amazon.com/bedrock-agentcore/latest/APIReference/API_StopRuntimeSession.html) — not re-fetched in this revision.
- [Repository verification log](../../reference/verification-log.md) and [unresolved questions](../../reference/open-questions.md).


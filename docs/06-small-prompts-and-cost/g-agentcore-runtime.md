# G. AgentCore Runtime: avoid idle and runaway agents

## 1. Why it matters for agents

An agent session can spend wall-clock time waiting for model and tool responses while using little CPU. Runtime cost therefore cannot be inferred from request duration alone: CPU consumption and memory duration both matter. Lifecycle settings and stopping conditions can prevent needless idle time or repeated calls, but aggressive timeouts can interrupt useful work. Profile first, then tune against both completion quality and billed usage.

## 2. The technique

### <a id="technique-34-profile-runtime-consumption"></a>Technique 34 — Profile Runtime consumption [AC-Runtime]

**What / how:** AgentCore Runtime microVM consumption pricing is per second with a **1-second minimum** and **128 MB minimum memory**. CPU is billed on actual consumption and is not charged during model/tool I/O wait when no background process consumes CPU; memory remains billable during the session until reclaimed/terminated. Runtime v2 automatically reclaims idle memory after **120 seconds**. These details are in the current [AgentCore pricing page](https://aws.amazon.com/bedrock/agentcore/pricing/), checked 2026-12-13.

**Effect / measure:** Trace active CPU, memory peaks and duration; use AgentCore Observability to locate waits, then compare actual Cost Explorer/CUR data. `tools/cost_model.py runtime` can model CPU-seconds and memory segments with the dated price snapshot.

**Trade-offs:** Runtime telemetry explains activity but is not a billing report. System overhead, code storage, data transfer and other invoked services may add charges. Do not use wall-clock time as CPU time.

### <a id="technique-35-bound-runtime-session-lifetime"></a>Technique 35 — Bound Runtime session lifetime [AC-Runtime]

**What / how:** Configure `idleRuntimeSessionTimeout` and `maxLifetime` for the expected session pattern; call `stop_runtime_session` when the work is actually done. For microVM Runtime, defaults are **900 seconds** idle and **28,800 seconds** maximum lifetime; valid values are **60–28,800 seconds**, with idle timeout no greater than max lifetime. Instances compute supports a longer **60–1,209,600-second** range, subject to the capacity-provider lifetime. (AWS [Runtime lifecycle settings](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-lifecycle-settings.html) and [StopRuntimeSession](https://docs.aws.amazon.com/bedrock-agentcore/latest/APIReference/API_StopRuntimeSession.html), checked 2026-12-13.)

**Effect / measure:** Compare billed memory seconds, cold-start rate and abandoned sessions before/after a setting change.

**Trade-offs:** Shorter idle windows may release resources sooner but cause more cold starts. Runtime session state is ephemeral; persist durable user/workflow state in AgentCore Memory or another store first.

### <a id="technique-36-bound-agent-work"></a>Technique 36 — Bound agent work [AC-Runtime]

**What / how:** Add hard limits for agent iterations, invocation time, model output and tool calls/timeouts. AgentCore Harness documents `maxIterations` (default **75**), `timeoutSeconds` (default **3,600**) and optional `maxTokens`; lifecycle settings include the bounds above. For custom agents, enforce analogous limits in application code and tool clients. (Harness operations docs, checked 2026-12-13.)

**Effect / measure:** Track limit-triggered exits, retries, incomplete tasks, tool calls and model tokens by workflow. Set limits from observed completion distributions and a safe failure path.

**Trade-offs:** A timeout or iteration cap can halt a valid long task; a retry loop can undo the control. Return a clear partial-state result and make retries bounded/idempotent.

### <a id="technique-37-keep-runtime-configuration-lean"></a>Technique 37 — Keep Runtime configuration lean [AC-Runtime]

**What / how:** Keep deployment environment variables for small configuration values, not full prompts or large tool schemas. The verified Runtime configuration limit is **4 KB total** for environment variables; store prompts in versioned files or an appropriate prompt service and load by stable identifier.

**Effect / measure:** Inspect deployment configuration size, prompt load/version and model input sections. Check that the stable prompt is not accidentally appended twice.

**Trade-offs:** Loading prompts remotely can add availability, latency, IAM and versioning requirements. A file packaged into the artifact has its own update/release lifecycle.

### <a id="technique-38-observe-and-allocate-costs"></a>Technique 38 — Observe and allocate costs [AC-Runtime] [Bedrock]

**What / how:** Emit model token usage, tool/retrieval counts, durations and stage identifiers; use AgentCore Observability/CloudWatch traces and logs to explain flow behavior. Use application inference profiles and resource tags where supported, AWS Budgets and Cost Anomaly Detection for alerts, and Cost Explorer/CUR for billing attribution. AgentCore Recommendations can propose prompt/tool-description changes from traces; treat these as candidates for review and evaluation.

**Effect / measure:** Track cost per completed task, per stage, per tenant/team where attribution allows, and correlate changes with quality, latency and error rates.

**Trade-offs:** Telemetry can contain sensitive data and has its own ingestion/storage/query cost. Observability is not a billing report. Tag resources at creation when required; later tag edits may not propagate to already-created managed resources.

### Original example

**Before:** Keep a Runtime session warm indefinitely, allow unbounded tool loops and judge expense by total invocation duration.

**After:** Bound idle and maximum lifetime, cap iterations and tool deadlines, stop completed sessions, persist durable state separately and compare traces with the billed usage report.

## 3. Template

```text
Session idle timeout: {{measured_idle_window}}
Maximum session lifetime: {{business_limit}}
Agent iterations per invocation: {{validated_iteration_cap}}
Invocation timeout: {{task_deadline}}
Model output cap: {{validated_output_cap}}
Tool deadlines/retries: {{per_tool_policy}}
On limit: return resumable partial state or request human help.
```

## 4. Bad → good

The example shows the main distinction: optimize the actual billing dimensions, not wall-clock duration alone. Configure lifecycle values only after measuring idle behavior and preserving any durable session state.

## 5. Token and cost impact

Use `tools/cost_model.py runtime` with observed active CPU seconds and memory usage over time; do not substitute total elapsed time for CPU. The script uses the committed [`tools/pricing.yaml`](../../tools/pricing.yaml). Runtime price snapshot coverage and current rate selection are described in [`tools/README.md`](../../tools/README.md) and the [verification log](../reference/verification-log.md). No dollar amounts or live resource measurements are asserted here.

## 6. Agentic twist

Runtime session lifecycle is distinct from conversation persistence. Stopping a session does not itself produce a durable transcript; store needed state first. For a tool loop, enforce per-tool timeouts and idempotent retries as well as a global invocation deadline. A managed Harness has limits and truncation controls, but those do not cap memory/model/provider charges automatically.

## 7. Framework snippets

**Snippet status:** Both fragments are illustrative and not tested verbatim; their models, tools and limits are application-provided, and they make no AWS calls. There is no corresponding runnable Runtime example; [offline framework mock tests](../../tests/test_framework_mocks.py) cover selected model/Memory paths, not Runtime deployment, lifecycle or limit enforcement.

**Strands — illustrative fragment, not tested as written**

```python
from strands import Agent

agent = Agent(
    model=model,
    tools=tools,
    system_prompt=bounded_agent_prompt,
    # Enforce an application-level loop/deadline policy around invocation.
)
```

**LangGraph / LangChain — illustrative fragment, not tested as written**

```python
from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware

agent = create_agent(
    model,
    tools=tools,
    system_prompt=bounded_agent_prompt,
    middleware=[ModelCallLimitMiddleware(run_limit=run_limit)],
)
```

Runtime lifecycle, Harness controls and application middleware are separate layers. These framework snippets do not create or configure an AWS Runtime resource.

## 8. Pitfalls

- **CPU wait vs memory:** no CPU charge during I/O wait does not mean the whole Runtime session is free.
- The **120-second** idle memory reclamation fact applies to Runtime v2; do not confuse it with a configured session idle timeout.
- Short idle timeouts can increase cold starts; store durable state before stopping.
- Limits need a useful partial result or controlled retry path.
- Runtime pricing has v2 consumption and committed-baseline variants; `tools/cost_model.py` defaults to consumption v2 arm. Runtime v1 legacy rate usage is unresolved in open question Q12.
- Cost Explorer/CUR is the billing authority; traces only explain activity.
- No live AWS calls or resources were created for this content.

## 9. Exercise and self-check quiz

**Exercise:** Given an agent that polls two APIs and then summarizes the result, define a measurement plan for CPU, memory, I/O wait, idle time, model usage and timeout behavior. Choose limits only after gathering the task distribution.

<details><summary>Solution</summary>

Collect per-stage traces and model usage, tool-call counts, active CPU seconds, memory samples and session end/idle events. Compare them with billing data. Select lifecycle limits that cover valid work and provide a resumable partial result; then test slow APIs, failed tools and repeated invocations under the same eval.

</details>

**Quiz**

1. Does Runtime wall-clock duration equal billed CPU seconds?
2. What is the difference between session idle timeout and idle memory reclamation?
3. What report should verify actual billed usage?

<details><summary>Answers</summary>

1. No; CPU is metered by actual consumption, while memory time and other items are separately considered.
2. Idle memory reclamation is a Runtime v2 pricing/lifecycle behavior; session idle timeout is a configurable session lifecycle limit.
3. AWS billing data such as Cost Explorer or the Cost and Usage Report; traces are explanatory telemetry.

</details>

## 10. Sources

- [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/) — checked 2026-12-13.
- [Runtime lifecycle settings](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-lifecycle-settings.html) and [StopRuntimeSession API](https://docs.aws.amazon.com/bedrock-agentcore/latest/APIReference/API_StopRuntimeSession.html) — checked 2026-12-13.
- [AgentCore Harness observability and cost controls](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-operations.html) — checked 2026-12-13.
- [AgentCore Runtime service quotas](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html) — checked 2026-12-13.
- [AWS Well-Architected Generative AI Lens: cost optimization](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/cost-optimization.html) — checked 2026-12-13.
- [Repository verification log](../reference/verification-log.md) and [open questions](../reference/open-questions.md) — reviewed 2026-12-13.


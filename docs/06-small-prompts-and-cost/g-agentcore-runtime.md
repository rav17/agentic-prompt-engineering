# G. AgentCore Runtime: avoid idle and runaway agents

## 1. Why it matters for agents

**In one sentence:** profile active CPU and memory time first, then set idle, lifetime, iteration and deadline limits from measurements so agents neither sit idle nor run away.

An agent session can spend wall-clock time waiting for model and tool responses while using little CPU. Runtime cost therefore cannot be inferred from request duration alone: CPU consumption and memory duration both matter. Lifecycle settings and stopping conditions can prevent needless idle time or repeated calls, but aggressive timeouts can interrupt useful work. Profile first, then tune against both completion quality and billed usage.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Techniques 34 to 38: profile Runtime consumption, bound session lifetime and agent work, keep configuration lean, and observe and allocate costs |
| Inputs | Traces of CPU, memory and duration, and the task deadline |
| Output | Measured limits, with a resumable partial result when one is hit |
| Use when | Sessions sit idle, wait on tools or loop |
| Skip when | A limit would interrupt work that tests show is useful |
| Cost shape | CPU is billed on use and memory while the session lives; telemetry explains activity but is not a bill |

### <a id="technique-34-profile-runtime-consumption"></a>Technique 34 — Profile Runtime consumption [AC-Runtime]

**What / how:** AgentCore Runtime microVM consumption pricing is per second with a **1-second minimum** and **128 MB minimum memory**. CPU is billed on actual consumption and is not charged during model/tool I/O wait when no background process consumes CPU; memory remains billable during the session until reclaimed/terminated. Runtime v2 automatically reclaims idle memory after **120 seconds**. These details are in the current [AgentCore pricing page](https://aws.amazon.com/bedrock/agentcore/pricing/), checked 2026-12-13.

**Effect / measure:** Trace active CPU, memory peaks and duration; use AgentCore Observability to locate waits, then compare actual Cost Explorer/CUR data. `tools/cost_model.py runtime` can model CPU-seconds and memory segments with the dated price snapshot.

**Trade-offs:** Runtime telemetry explains activity but is not a billing report. System overhead, code storage, data transfer and other invoked services may add charges. Do not use wall-clock time as CPU time.

**Quality guard:** None for answer quality: profiling observes without changing behavior. Check only that tracing does not log personal data.

### <a id="technique-35-bound-runtime-session-lifetime"></a>Technique 35 — Bound Runtime session lifetime [AC-Runtime]

**What / how:** Configure `idleRuntimeSessionTimeout` and `maxLifetime` for the expected session pattern; call `stop_runtime_session` when the work is actually done. For microVM Runtime, defaults are **900 seconds** idle and **28,800 seconds** maximum lifetime; valid values are **60–28,800 seconds**, with idle timeout no greater than max lifetime. Instances compute supports a longer **60–1,209,600-second** range, subject to the capacity-provider lifetime. (AWS [Runtime lifecycle settings](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-lifecycle-settings.html) and [StopRuntimeSession](https://docs.aws.amazon.com/bedrock-agentcore/latest/APIReference/API_StopRuntimeSession.html), checked 2026-12-13.)

**Effect / measure:** Compare billed memory seconds, cold-start rate and abandoned sessions before/after a setting change.

**Trade-offs:** Shorter idle windows may release resources sooner but cause more cold starts. Runtime session state is ephemeral; persist durable user/workflow state in AgentCore Memory or another store first.

**Quality guard:** Test a user who returns after the idle timeout: context must come back from durable memory, and pending approvals from their store.

### <a id="technique-36-bound-agent-work"></a>Technique 36 — Bound agent work [AC-Runtime]

**What / how:** Add hard limits for agent iterations, invocation time, model output and tool calls/timeouts. AgentCore Harness documents `maxIterations` (default **75**), `timeoutSeconds` (default **3,600**) and optional `maxTokens`; lifecycle settings include the bounds above. For custom agents, enforce analogous limits in application code and tool clients. (Harness operations docs, checked 2026-12-13.)

**Effect / measure:** Track limit-triggered exits, retries, incomplete tasks, tool calls and model tokens by workflow. Set limits from observed completion distributions and a safe failure path.

**Trade-offs:** A timeout or iteration cap can halt a valid long task; a retry loop can undo the control. Return a clear partial-state result and make retries bounded/idempotent.

**Quality guard:** Count runs that hit a limit in the eval set; a limit that stops correct work on normal cases is too tight. Stopped runs must return the defined fallback message.

### <a id="technique-37-keep-runtime-configuration-lean"></a>Technique 37 — Keep Runtime configuration lean [AC-Runtime]

**What / how:** Keep deployment environment variables for small configuration values, not full prompts or large tool schemas. The verified Runtime configuration limit is **4 KB total** for environment variables; store prompts in versioned files or an appropriate prompt service and load by stable identifier.

**Effect / measure:** Inspect deployment configuration size, prompt load/version and model input sections. Check that the stable prompt is not accidentally appended twice.

**Trade-offs:** Loading prompts remotely can add availability, latency, IAM and versioning requirements. A file packaged into the artifact has its own update/release lifecycle.

**Quality guard:** Re-run the smoke and golden cases on the slimmer deployment; a removed dependency must not break any tool.

### <a id="technique-38-observe-and-allocate-costs"></a>Technique 38 — Observe and allocate costs [AC-Runtime] [Bedrock]

**What / how:** Emit model token usage, tool/retrieval counts, durations and stage identifiers; use AgentCore Observability/CloudWatch traces and logs to explain flow behavior. Use application inference profiles and resource tags where supported, AWS Budgets and Cost Anomaly Detection for alerts, and Cost Explorer/CUR for billing attribution. AgentCore Recommendations can propose prompt/tool-description changes from traces; treat these as candidates for review and evaluation.

**Effect / measure:** Track cost per completed task, per stage, per tenant/team where attribution allows, and correlate changes with quality, latency and error rates.

**Trade-offs:** Telemetry can contain sensitive data and has its own ingestion/storage/query cost. Observability is not a billing report. Tag resources at creation when required; later tag edits may not propagate to already-created managed resources.

**Quality guard:** None for answer quality: tagging and dashboards observe cost without changing behavior. Check that cost tags and per-tenant attribution are present in the metrics.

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

**Where this template sits in the full request:** the template is configuration, not prompt text. Idle timeout and lifetime are Runtime or Harness settings, iteration and tool limits live in your agent loop, and the output cap is an inference setting. The prompt only needs to tell the agent what to do when a limit is reached.

## 4. Bad → good

**Bad:** estimate Runtime cost from how long the session lasted, because the agent "ran for 10 minutes".

**Good:** price what was consumed. AWS's pricing page works through this example, and the quantities below come from it (fetched 2026-12-13). A support agent session lasts 10 minutes (600 seconds), with 90% I/O wait and no background work. Active processing uses 1 vCPU for 60 seconds. Memory is 1 GB for 300 seconds, 2 GB for 150 seconds and 2.5 GB for 150 seconds.

| Billed on | Quantity | Compared with the 600 seconds of wall-clock time |
|---|---:|---|
| CPU | 60 vCPU-seconds | 10% of it. Waiting for the model and tools added no CPU. |
| Memory | 975 GB-seconds (300 x 1 + 150 x 2 + 150 x 2.5) | Counted across the whole session, at the peak memory of each second. |

Multiply each quantity by the current rate to get money. AWS gives the formulas as consumed vCPU-seconds divided by 3,600 and multiplied by the vCPU-hour rate, and the sum of peak GB in each second divided by 3,600 and multiplied by the GB-hour rate. To reproduce the AWS example with the library's price snapshot, run `python -m tools.cost_model runtime --cpu-seconds 60 --vcpu 1 --memory "300x1,150x2,150x2.5" --sessions 1`. This page does not quote the dollar result, because rates change.

**What changed:** CPU followed activity and memory followed the session. A change that shortens a wait changes neither much. Shrinking the time memory is held, for example with a shorter idle timeout or by stopping a finished session, does change the memory line. Configure lifecycle values only after measuring idle behavior and saving any durable session state.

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

1. An agent session lasts 600 seconds, and 540 of them are spent waiting for model and tool responses. A colleague prices the CPU for 600 seconds. What is wrong, and what is still billed during the wait?
2. You cut `idleRuntimeSessionTimeout` from 900 to 60 seconds. Memory time falls, but users now lose their place in conversations. Why, and what should you do?
3. A support agent keeps retrying a failing tool, and only the Harness defaults are set. How long can it run before a limit stops it, and what would you change?

<details>
<summary>Answers</summary>

1. CPU is billed on what is consumed, not on elapsed time, and CPU is not charged during model or tool I/O wait when nothing else is using it. Memory is still billable while the session runs. Price the vCPU-seconds actually used, and the memory by second. Don't use wall-clock time as CPU time.
2. A shorter idle timeout releases resources sooner but causes more cold starts, and Runtime session state is ephemeral. Anything the agent needs after a restart must be saved first, in AgentCore Memory or another store. Choose the timeout from measured gaps between a user's messages, not by guessing.
3. The Harness defaults are 75 iterations (`maxIterations`) and 3,600 seconds (`timeoutSeconds`), and `maxTokens` has no default. So it can make up to 75 reasoning and action cycles, or run for an hour, before a limit stops it, and each cycle spends model tokens. Set lower caps from the observed distribution of valid runs, make retries bounded and idempotent, and return a clear partial result when a limit is hit.

</details>
## 10. Sources

- [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/) — fetched 2026-12-13 (confirmed: per-second billing with a 1-second minimum, the 128 MB memory minimum, idle memory reclaimed after 120 seconds on Runtime v2, agentic workloads typically spending 30 to 70 percent of time in I/O wait, and the 10-minute worked example; other claims on the page not individually re-checked).
- [Runtime lifecycle settings](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-lifecycle-settings.html) and [StopRuntimeSession API](https://docs.aws.amazon.com/bedrock-agentcore/latest/APIReference/API_StopRuntimeSession.html) — lifecycle page fetched 2026-12-13 (confirmed: `idleRuntimeSessionTimeout` default 900 seconds, `maxLifetime` default 28,800 seconds, ranges of 60 to 28,800 seconds for microVMs and 60 to 1,209,600 seconds for Instances, and idle timeout no greater than maximum lifetime); the StopRuntimeSession API page was not re-fetched.
- [AgentCore Harness observability and cost controls](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-operations.html) — fetched 2026-12-13 (confirmed: `maxIterations` default 75, `timeoutSeconds` default 3,600, `maxTokens` with no default, the Runtime cost formulas, and the advice not to estimate CPU from wall-clock time).
- [AgentCore Runtime service quotas](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html) — fetched 2026-12-13 (confirmed: 4 KB total size of environment variables per agent).
- [AWS Well-Architected Generative AI Lens: cost optimization](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/cost-optimization.html) — carried over from the earlier draft; not re-fetched in this revision.
- [Repository verification log](../reference/verification-log.md) and [open questions](../reference/open-questions.md) — reviewed 2026-12-13.


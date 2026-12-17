# Observability: traces, metrics and cost alarms

## 1. Why it matters for agents

**In one sentence:** trace each model and tool call, watch token, throttle and denial metrics, and alarm before the bill or the users notice.

An agent can fail without an error: it answers, but it called the wrong tool, looped twice as long as last week, or doubled its input tokens after a prompt change. HTTP status codes do not show any of that. You need traces of each model and tool call, metrics for tokens and errors, and alarms that fire before the bill or the users notice.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Three signals, traces, metrics and structured logs, with alarms on tokens, throttles and gateway denials |
| Inputs | Spans, Bedrock runtime metrics and your own decision logs |
| Output | Dashboards and alarms for cost, errors and behavior |
| Use when | An agent is in production |
| Skip when | Never in production; keep the dashboard small instead |
| Cost shape | Logs and traces have their own storage cost, so set retention |

**Three signals**

| Signal | What it answers | Source |
|---|---|---|
| Traces | Which model and tool calls did this request make, in what order, how long did each take? | OpenTelemetry spans from Strands, or the agent framework you use |
| Metrics | How many tokens, invocations, errors and throttles per model over time? | Bedrock runtime metrics in CloudWatch, plus your own |
| Structured logs | What did the application decide (approval requested, escalation, gateway denial)? | Your code, as JSON lines in CloudWatch Logs |

**Bedrock runtime metrics** are in the `AWS/Bedrock` namespace with a `ModelId` dimension. They include `Invocations`, `InvocationLatency`, `InputTokenCount`, `OutputTokenCount`, `InvocationClientErrors`, `InvocationServerErrors` and `InvocationThrottles`; streaming calls also report `TimeToFirstToken`. When you call a cross-Region inference profile, the `ModelId` dimension is the profile ID.

**Strands tracing.** `StrandsTelemetry().setup_otlp_exporter()` sends spans with the OpenTelemetry OTLP HTTP exporter, configured by the standard `OTEL_EXPORTER_OTLP_*` environment variables (keyword arguments are passed to the exporter). `setup_console_exporter()` prints spans locally. Both need the OpenTelemetry extra: `pip install 'strands-agents[otel]'`, which this repository does not install by default.

**Application logs.** Log the decisions the gateway and pipeline make: tool, outcome code (`ok`, `needs_approval`, `not_allowed`), model-call count and tokens per request. The `ToolGateway.audit` list in `workforce/policy.py` already has this shape.

## 3. Template

```text
Agent: {{agent_name}}; model ID dimension: {{model_or_profile_id}}
Traces exported to: {{collector_or_observability_backend}}
Per-request log fields: request_id, phase, model_calls, input_tokens, output_tokens, tool outcomes
Dashboards: InputTokenCount and OutputTokenCount per hour; InvocationThrottles; p99 InvocationLatency
Alarms:
  tokens per hour > {{expected_peak}} x 1.5  -> {{notification_target}}
  InvocationThrottles > {{n}} in 5 minutes   -> {{notification_target}}
  gateway "not_allowed" rate > {{percent}}   -> security review
Review: weekly, against the cost estimate from Module 06
```

**Where this template sits in the full request:** the specification is monitoring configuration and not prompt text. It lists the fields your code logs for each request and the dashboards and alarms built on them. The prompt matters only through the prompt version and token counts recorded in each request log.

## 4. Bad → good

**Bad:** log the full prompt and response for every call "to debug later".

That copies user data and secrets into log storage, costs money, and is hard to search.

**Good:** log structured, minimal facts per request, and keep full content only where you have a retention and access policy for it.

```python
# illustrative
import json
import logging

log = logging.getLogger("coordinator")

def log_request(state: dict, usage: dict) -> None:
    log.info(json.dumps({
        "event": "request_done",
        "request_id": state["request_id"],
        "phase": state.get("phase"),
        "model_calls": state["model_calls"],
        "input_tokens": usage["inputTokens"],
        "output_tokens": usage["outputTokens"],
        "outcomes": state["outcomes"],
    }))
```

## 5. Token and cost impact

Token metrics are the earliest cost signal: a prompt change that adds context shows up in `InputTokenCount` within minutes, long before the monthly bill. Compare tokens per request against the estimate from [Module 06](../06-small-prompts-and-cost/customer-cost-estimate.md). Observability has its own cost too: log ingestion, storage and trace volume. Sample traces and set log retention rather than keeping everything forever.

## 6. Agentic twist

Agent-specific measures to track, beyond the standard metrics:

| Measure | What a change tells you |
|---|---|
| Model calls per request | A rise often means the loop does not stop, or a tool keeps failing |
| Gateway denials (`not_allowed`, `duplicate_call`) | Prompt drift, or an injection attempt |
| `needs_approval` without a later approval | Users abandoning the flow, or a broken approval UI |
| Cache read tokens / input tokens | Below expectations means the prompt prefix is not stable |

AgentCore Evaluations can score sampled production sessions from the same traces; see [AgentCore Evaluations](../07-aws/agentcore-evaluations/01-evaluations.md).

## 7. Framework snippets

Strands, illustrative (requires `strands-agents[otel]` and a collector):

```python
import os

from strands.telemetry import StrandsTelemetry

os.environ.setdefault("OTEL_SERVICE_NAME", "meridian-coordinator")
os.environ.setdefault("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4318")  # OTLP over HTTP
StrandsTelemetry().setup_otlp_exporter()
```

A CloudWatch alarm on input tokens, CDK in Python, illustrative:

```python
from aws_cdk import Duration
from aws_cdk import aws_cloudwatch as cloudwatch

cloudwatch.Alarm(
    self,
    "InputTokensHigh",
    metric=cloudwatch.Metric(
        namespace="AWS/Bedrock",
        metric_name="InputTokenCount",
        dimensions_map={"ModelId": model_id},  # the model or inference profile ID you call
        statistic="Sum",
        period=Duration.hours(1),
    ),
    threshold=expected_hourly_peak * 1.5,
    evaluation_periods=1,
)
```

LangGraph and LangChain can export traces through their own tracing integrations or the OpenTelemetry SDK; see the [LangGraph guide](../08-frameworks/langgraph/guide.md).

## 8. Pitfalls

* **Wrong metric names.** The token metrics are `InputTokenCount` and `OutputTokenCount`. A misspelled metric gives an alarm that never fires.
* **Wrong `ModelId`.** With a cross-Region profile the dimension is the profile ID, not the base model ID.
* **Logging secrets and personal data.** Redact before logging, as the gateway does for tool results.
* **No thresholds.** A dashboard nobody watches is not monitoring. Alarm on what would change a decision.

## 9. Exercise and self-check quiz

**Exercise:** Using the capstone's per-request state (`model_calls`, `outcomes`, `phase`) and the fake model's usage, write the JSON log line for the shortfall scenario. Then name one alarm you would set from these logs and its threshold.

<details>
<summary>Suggested solution</summary>

Run `capstone.strands_app.demo("shortfall")` and log `request_id`, `phase="escalated"`, `model_calls=4`, the token counts and the outcomes list (three read tools and `escalate_exception`). A useful alarm is the escalation rate: if more than a set share of requests per hour are escalated, availability data or the extraction step may be broken. Set the threshold from a week of normal traffic.

</details>

**Quiz**

1. Your alarm on `InvocationInputTokens` never fires. Why?
2. You call `global.<model>`. Which `ModelId` value do you filter on?
3. Name one agent-specific measure that standard HTTP metrics do not show.

<details>
<summary>Answers</summary>

1. That metric does not exist. The Bedrock metric is `InputTokenCount`.
2. The inference profile ID you call.
3. Any of: model calls per request, gateway denials, unfinished approvals, cache read ratio.

</details>

## 10. Sources

- [Monitor Amazon Bedrock runtime metrics](https://docs.aws.amazon.com/bedrock/latest/userguide/monitoring-runtime-metrics.html) - doc, 2026-12-14: `AWS/Bedrock` namespace, `ModelId` dimension, `InputTokenCount`, `OutputTokenCount` and the other runtime metrics.
- [Diagnose latency with output tokens per second](https://docs.aws.amazon.com/bedrock/latest/userguide/monitoring-runtime-otps.html) - doc, 2026-12-14: `InvocationLatency`, `OutputTokenCount`, `TimeToFirstToken`.
- [TTFT and quota metrics (AWS ML blog)](https://aws.amazon.com/blogs/machine-learning/improve-operational-visibility-for-inference-workloads-on-amazon-bedrock-with-new-cloudwatch-metrics-for-ttft-and-estimated-quota-consumption/) - 2026-12-14, supplementary: with a cross-Region profile, `ModelId` is the profile ID.
- [Strands Agents: traces](https://strandsagents.com/docs/user-guide/sdk/observability-evaluation/traces/index.md) - 2026-12-14: `StrandsTelemetry().setup_otlp_exporter()` and `setup_console_exporter()`.
- `StrandsTelemetry.setup_otlp_exporter(**kwargs)` passes keyword arguments to `OTLPSpanExporter` (HTTP) - introspect, `strands-agents` 1.69.0, 2026-12-14.

# Observability: tracing, dashboards and cost alarms

## 1. Why it matters

An agent in production can fail silently: the model returns an answer, but it called the wrong tool, used stale memory, or ran 40% more tokens than the week before. Observability tells you when these things happen, not just when the agent crashes.

## 2. OpenTelemetry tracing with Strands

**Illustrative** (requires `PEL_LIVE=1` and an OTLP endpoint):

```python
from strands.telemetry import StrandsTelemetry

tel = StrandsTelemetry()
tel.setup_otlp_exporter(
    endpoint="http://localhost:4317",   # replace with your collector endpoint
    service_name="meridian-coordinator",
)
# tel.setup_console_exporter()  # local development: prints spans to stdout
```

After setup, every `Agent()` call emits spans with `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` and tool call metadata. No code changes to the agent itself.

For LangGraph, use the `langsmith` integration or the OpenTelemetry Python SDK with the LangChain callback.

## 3. CloudWatch structured logging

```python
# In your Lambda handler or AgentCore entrypoint — illustrative
import json, logging, os

logger = logging.getLogger()
logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

def log_event(event_type: str, **fields):
    logger.info(json.dumps({"event": event_type, **fields}))
```

Emit structured JSON so CloudWatch Logs Insights can query:

```sql
fields @timestamp, event, model_calls, input_tokens, total_cost_usd
| filter event = "agent_complete"
| stats avg(input_tokens) by bin(1h)
```

## 4. Cost alarm

Create a CloudWatch alarm on the `AWS/Bedrock` metric `InvocationInputTokens` or the estimated charge metric. Set a threshold based on your expected daily volume times 1.5. Route the alarm to an SNS topic that emails or pages on-call.

```python
# CDK snippet — illustrative
from aws_cdk import aws_cloudwatch as cw, aws_cloudwatch_actions as cwa, aws_sns as sns

alarm = cw.Alarm(
    self, "TokenCostAlarm",
    metric=cw.Metric(
        namespace="AWS/Bedrock",
        metric_name="InvocationInputTokens",
        dimensions_map={"ModelId": "anthropic.claude-3-5-sonnet-20241022-v2:0"},
        statistic="Sum",
        period=Duration.hours(1),
    ),
    threshold=1_000_000,   # 1 M input tokens per hour → review threshold before deploy
    evaluation_periods=1,
    alarm_description="Bedrock input tokens exceeded expected hourly budget",
)
alarm.add_alarm_action(cwa.SnsAction(sns.Topic(self, "AgentAlerts")))
```

## 5. What to monitor

| Metric | Why |
|---|---|
| `inputTokens` per invocation | Main cost driver; spike = bad prompt or loop |
| `model_calls` per session | Spike = model not stopping; check stop conditions |
| `tool_error_rate` | High error rate = schema mismatch or backend issue |
| `needs_approval` rate | High rate = good (human oversight working) or bad (broken flow) |
| `p99 latency` | Tail latency catches stuck tool calls |
| `cache_read_tokens / input_tokens` | Cache hit rate; below 50% means cache keys are unstable |

## 6. Sources

- [Strands telemetry](https://strandsagents.com/latest/user-guide/observability/metrics/)
- [Amazon Bedrock CloudWatch metrics](https://docs.aws.amazon.com/bedrock/latest/userguide/monitoring-cw.html)
- [OpenTelemetry GenAI semantic conventions](https://opentelemetry.io/docs/specs/semconv/gen-ai/)

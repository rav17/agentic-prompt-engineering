# Level 10 — Production-ready Agentic AI on AWS

This module maps the workforce coordinator application to a deployable AWS architecture. Everything here is a *guide*: the CDK snippets show the shape of a deployment; nothing here is deployed automatically.

## Learning objectives

After completing this module you should be able to:

1. Choose essential services from optional ones for your use case.
2. Sketch a Lambda + API Gateway + DynamoDB architecture for a tool-using agent.
3. Understand how AgentCore Runtime simplifies agent deployment versus a raw Lambda.
4. Add OpenTelemetry tracing to a Strands or LangGraph agent.
5. Create a CloudWatch dashboard and an alarm for cost and error rate.
6. Write a minimal CDK stack that synthesises cleanly.

## Contents

| File | Covers |
|---|---|
| `01-architecture.md` | Essential vs optional services; two reference architectures |
| `02-lambda-deployment.md` | Packaging a Strands agent as a Lambda function |
| `03-agentcore-runtime.md` | Deploying to AgentCore Runtime instead of raw Lambda |
| `04-observability.md` | OTel tracing, CloudWatch dashboards, cost alarms |
| `05-cdk-reference.md` | Minimal CDK Python stack (`cdk synth`; no deploy) |

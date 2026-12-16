# Module 11: Production-ready agents on AWS

Level 10 of the learning map. These lessons take the agents built in earlier modules to AWS: which services to use, how to deploy on Lambda or AgentCore Runtime, how to observe them, and how to keep the infrastructure in code.

Nothing in this module deploys resources. Code blocks are marked illustrative; the CDK stack has not been synthesized in this repository. AWS facts were checked against AWS documentation on 2026-12-14; each page lists its sources.

## Learning objectives

1. Choose the essential services, and justify each optional one by a requirement.
2. Deploy a Strands or LangGraph agent on Lambda with validated input, per-request history and bounded runs.
3. Deploy on AgentCore Runtime with the AgentCore CLI, and keep durable context outside the session.
4. Trace model and tool calls, chart Bedrock token metrics, and alarm on cost and errors.
5. Describe the agent's infrastructure and least-privilege IAM in AWS CDK.
6. Apply coding, performance and security practices for Bedrock, AgentCore Runtime and AgentCore Memory before each deployment.

## Lessons

| Lesson | Covers |
|---|---|
| [01 Architecture](./01-architecture.md) | Essential and optional services; Lambda or AgentCore Runtime |
| [02 Lambda deployment](./02-lambda-deployment.md) | Handler shape, packaging limits, SnapStart, approvals across invocations |
| [03 AgentCore Runtime](./03-agentcore-runtime.md) | Entry point, sessions, AgentCore CLI workflow, memory identity |
| [04 Observability](./04-observability.md) | Bedrock runtime metrics, Strands tracing, structured logs, alarms |
| [05 Infrastructure as code](./05-cdk-reference.md) | A reviewed CDK stack with least-privilege model access |
| [06 Best practices on AWS](./06-aws-best-practices.md) | Coding, performance and security practices for Bedrock, AgentCore Runtime and AgentCore Memory; pre-deployment checklist |

**Put it together:** the [capstone deployment guide](../../capstone/DEPLOY.md) runs the same agent on AgentCore Runtime with tools through AgentCore Gateway and state in AgentCore Memory, for both Strands and LangGraph.

Prerequisites: [AWS lessons in Module 07](../07-aws/README.md), [the capstone](../../capstone/README.md) and [security examples](../../examples/m06_security/README.md).

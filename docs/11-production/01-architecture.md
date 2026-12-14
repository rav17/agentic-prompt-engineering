# Production architecture: essential versus optional services

## 1. Why it matters for agents

A production agent needs three things beyond working offline: **somewhere to run** (compute), **somewhere to remember** (state) and **something to observe** (logs, traces, metrics). Every other service is optional until you have evidence you need it.

## 2. Essential services

| Service | Role in the agent system | Alternative |
|---|---|---|
| **Amazon Bedrock** | Model inference via `Converse` | Third-party provider via LangChain |
| **AWS Lambda** or **AgentCore Runtime** | Agent execution | ECS, EC2, Fargate |
| **Amazon DynamoDB** | Conversation state, request tracking | RDS, ElastiCache |
| **AWS IAM** | Least-privilege identity for the agent role | — (always needed) |
| **Amazon CloudWatch** | Logs and metrics | Third-party APM |

## 3. Optional services (add when measured need exists)

| Service | When to add it |
|---|---|
| **API Gateway** | You need an HTTP endpoint facing the internet |
| **Amazon S3** | Large documents, artifacts, audit exports |
| **Bedrock Knowledge Bases** | Policy docs too large or dynamic for the system prompt |
| **AgentCore Memory** | Multi-session memory across conversation threads |
| **Step Functions** | Multi-step approval workflows or long-running processes |
| **SQS / SNS** | Async handoffs, escalation notifications |
| **AWS CDK** | Infrastructure-as-code from Python |

Do not introduce a service until you have a measured need. Each additional service adds latency, cost, operational overhead and a new failure mode.

## 4. Reference architecture A: Lambda + API Gateway

```
User → API Gateway (REST) → Lambda (Strands agent)
                                ↓
                         Bedrock Converse
                                ↓
                         DynamoDB (conversation state)
                                ↓
                         CloudWatch Logs/Metrics
```

IAM: Lambda's execution role gets `bedrock:InvokeModel` for specific model ARNs only. DynamoDB access is row-level by tenant id. No other permissions.

Suitable for: single-agent request/response workflows, low-to-medium traffic.

## 5. Reference architecture B: AgentCore Runtime

```
User → AgentCore Gateway → AgentCore Runtime (Strands agent)
                                ↓
                         Bedrock Converse
                                ↓
                         AgentCore Memory (optional)
```

AgentCore Runtime handles container management, session routing and runtime isolation. The agent code is simpler (no Lambda handler boilerplate). AgentCore Memory is built-in. The tradeoff: less control over scaling and cold-start tuning.

Suitable for: multi-turn stateful agents, teams that prefer managed runtime over raw Lambda.

## 6. Decision guide

1. Start with Lambda + DynamoDB. It is the most transparent option.
2. Move to AgentCore Runtime when you need built-in memory, managed sessions or the Runtime's container model fits your team.
3. Add API Gateway only when you need HTTP ingress. Direct invocation is simpler for internal workflows.
4. Add Knowledge Bases only when documents are too large or change too often for the system prompt.
5. Add Step Functions only when you need approval workflows with durable state across days or weeks.

## 7. Sources

- [AgentCore Runtime developer guide](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime.html)
- [Lambda developer guide](https://docs.aws.amazon.com/lambda/latest/dg/welcome.html)
- [Amazon Bedrock Converse API](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html)

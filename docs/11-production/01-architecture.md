# Production architecture: essential and optional services

## 1. Why it matters for agents

**In one sentence:** start with Bedrock, compute, IAM and CloudWatch, and add another service only when a written requirement calls for it.

An agent that works on a laptop needs three more things in production: somewhere to run, somewhere to keep state, and a way to see what it did. Every extra service beyond those adds cost, latency, permissions to manage and a new way to fail. The skill is to start with the smallest architecture that meets the requirements, and to add a service only when a measured need appears.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | A short list of essential services and a list of optional ones, each added for a stated requirement |
| Inputs | Request shape, state, callers, documents, human steps and run time |
| Output | An architecture record with each optional service tied to a requirement |
| Use when | You are moving an agent from a laptop to production |
| Skip when | A service has no measured need |
| Cost shape | Every extra service adds cost, latency, permissions and a new failure mode |

**Essential for any production agent**

| Need | Service | Why |
|---|---|---|
| Model inference | Amazon Bedrock (`Converse` / `ConverseStream`) | The model calls the examples in this library already make |
| Compute | AWS Lambda, or Amazon Bedrock AgentCore Runtime | Runs the agent code |
| Identity and permissions | AWS IAM | The agent's role limits what a compromised agent can do |
| Logs, metrics, traces | Amazon CloudWatch | Cost, errors and behaviour are invisible without them |

**Add when a requirement calls for it**

| Service | Add it when |
|---|---|
| Amazon DynamoDB | You must keep state between requests yourself (pending approvals, request status) |
| Amazon API Gateway | Clients outside AWS call the agent over HTTP |
| Bedrock Knowledge Bases (with Amazon S3 for the documents) | Answers depend on documents too large or too changeable for the prompt |
| AgentCore Memory | You need conversation and long-term memory managed for you |
| AWS Step Functions | A workflow waits for days, has many approval steps, or must be audited step by step |
| AWS CDK | You deploy more than once (always, in practice): infrastructure as code |

**Choosing compute**

| | Lambda | AgentCore Runtime |
|---|---|---|
| Session length | One invocation, up to 15 minutes | Isolated sessions on microVMs: 15-minute idle timeout and 8-hour maximum by default, both adjustable |
| Session state | You store it (for example in DynamoDB) | Kept within the session; use AgentCore Memory for durable context |
| Best for | Short request/response agents, existing Lambda pipelines | Multi-turn sessions, long tool loops, managed agent hosting |

**Use the essential set alone when** each request is independent and short. **Add services when** a test, a requirement or a measurement shows you need them.

## 3. Template

Write this before choosing services:

```text
Agent: {{agent_name}}
Request shape: {{single_request_or_multi_turn}}; longest expected run: {{minutes}}
State that must survive between requests: {{state_or_none}}
Callers: {{internal_service_or_public_http}}
Documents the agent must consult: {{none_or_document_set_and_size}}
Human steps: {{approvals_and_how_long_they_may_wait}}
Compute: {{lambda_or_agentcore_runtime}} because {{reason}}
Optional services and the requirement each one meets: {{service: requirement}}
```

**Where this template sits in the full request:** the record is a design document and not prompt text. Its answers decide where the prompt runs and what state, documents and approvals it can reach, and none of it goes into a model request.

## 4. Bad → good

**Bad:** API Gateway, Step Functions, DynamoDB, S3, a Knowledge Base and three agents for a single-turn request classifier "to be production ready".

**Good:** one Lambda function with the classifier, IAM limited to one model, CloudWatch logs and metrics. When the business adds a booking step with manager approval, add DynamoDB for the pending approval and nothing else. Each service now maps to a requirement, and each one can be explained in a design review.

## 5. Token and cost impact

Keep two bills apart:

* **Inference:** input, output and cache tokens per model call. The prompt and context techniques in Modules 05 and 06 reduce it.
* **Infrastructure and orchestration:** Lambda duration, Runtime compute, DynamoDB requests, API Gateway requests, log storage, evaluation runs.

An extra agent increases both: more model calls, and more compute time while they run. Use `tools.cost_model` for the AgentCore line items it supports, and the AWS pricing pages for the others. This page quotes no prices.

## 6. Agentic twist

Agents differ from ordinary services in three ways that shape the architecture:

* **Runs are long and variable.** A tool loop can take seconds or minutes, which affects the compute choice.
* **Some steps wait for people.** Approvals need state that outlives one request.
* **Behaviour is not fixed.** You need traces of model calls and tool calls, not only HTTP logs.

## 7. Framework snippets

The capstone shows both human-approval designs:

* Strands (`capstone/strands_app.py`): `run()` returns `phase="awaiting_approval"`. Your application stores the pending state, for example in DynamoDB, and calls `confirm()` later.
* LangGraph (`capstone/langgraph_app.py`): the graph pauses with `interrupt()`. A durable checkpointer (for example from `langgraph-checkpoint-aws`) keeps the state between the pause and `resume()`.

## 8. Pitfalls

* **Services without a requirement.** Each one needs IAM, monitoring and cost tracking.
* **Lambda for multi-hour work.** Lambda stops at 15 minutes; use Runtime or Step Functions.
* **Session state as storage.** Runtime session state is ephemeral; persist what must survive.
* **One IAM role for everything.** Give each function or runtime its own narrow role.

## 9. Exercise and self-check quiz

**Exercise:** The workforce coordinator must (a) answer status queries in under two seconds, (b) plan trips, and (c) wait up to three days for a manager's approval. Choose the compute and optional services, and give the requirement each one meets.

<details>
<summary>Suggested solution</summary>

Lambda for the request handling: each request is short. DynamoDB for pending approvals, because the wait outlives any single invocation. API Gateway only if the requests come from outside AWS. Step Functions is worth it if the approval process has several steps, reminders or an audit requirement; for a single approve/reject decision, a DynamoDB record plus a notification is enough. No Knowledge Base, because the policy fits in the tools.

</details>

**Quiz**

1. Your agent answers one question per request in about four seconds. Is AgentCore Runtime required?
2. A teammate wants a Knowledge Base for five short policy rules. What do you suggest?
3. Why is a separate IAM role for each function safer than one shared role?

<details>
<summary>Answers</summary>

1. No. Lambda fits a short, single-request workload. Runtime helps with long or multi-turn sessions.
2. Put the five rules in the prompt or in a tool that returns them. A Knowledge Base adds cost and latency for a problem that is small.
3. A compromised or misbehaving function can only use its own permissions, so the blast radius stays small.

</details>

## 10. Sources

- [AgentCore quotas: session lifecycle](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html) - doc, 2026-12-14: idle timeout 15 minutes and maximum session 8 hours on microVMs, both adjustable.
- [How AgentCore Runtime works: sessions](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-how-it-works.html) - doc, 2026-12-14: isolated microVM per session; session state is ephemeral, use AgentCore Memory for durability.
- [Lambda quotas](https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html) - not re-fetched; the 15-minute maximum timeout is also stated in [this AWS Compute blog](https://aws.amazon.com/blogs/compute/deploying-ai-models-for-inference-with-aws-lambda-using-zip-packaging/) (2026-12-14).
- Related: [AgentCore Runtime cost and lifecycle](../07-aws/agentcore-runtime/01-runtime-cost-and-lifecycle.md), [the capstone](../../capstone/README.md).

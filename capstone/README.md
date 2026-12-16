# Capstone: Agentic AI Travel and Workforce Coordination Platform

One application that uses the library's techniques together, built twice (Strands and LangGraph) on the same stage functions. It runs three ways:

| Way | Command | Needs AWS? |
|---|---|---|
| In one process, with an in-process tool gateway | `python -m capstone.strands_app` and `python -m capstone.langgraph_app` | No |
| As it runs on AWS, with every AWS piece replaced by an offline stand-in | `python -m capstone.aws.demo` | No |
| On **AgentCore Runtime**, with tools through **AgentCore Gateway** and state in **AgentCore Memory** | [DEPLOY.md](./DEPLOY.md) | Yes (a sandbox account) |

New here? Read the [walkthrough](./WALKTHROUGH.md). It builds the capstone in eight steps, links each step to the lesson that teaches it, and tells you what to run and what you should see.

## What runs where

```mermaid
flowchart LR
    P["Requester or approver<br/>(Cognito JWT)"] -->|"InvokeAgentRuntime<br/>Authorization: Bearer"| RT["AgentCore Runtime<br/>Strands or LangGraph agent"]
    RT -->|"model calls"| BR["Amazon Bedrock"]
    RT -->|"MCP tools/call<br/>same JWT"| GW["AgentCore Gateway"]
    GW -->|"allow or deny"| POL["AgentCore Policy"]
    GW --> FN["Lambda: workforce tools<br/>validate, run, redact"]
    RT -->|"events and checkpoints"| MEM["AgentCore Memory"]
    RT -.->|"traces"| OBS["AgentCore Observability<br/>CloudWatch"]
```

| Concern | Where it lives |
|---|---|
| Who is calling | The JWT. Runtime validates it and forwards it; `capstone/aws/identity.py` reads the claims. |
| Which tools exist and what they are called | `workforce/adapters.py` descriptions and `workforce/models.py` schemas, written to `capstone/aws/tools.json` for the Gateway. |
| Who may call a tool | AgentCore Policy on the Gateway (rules in [DEPLOY.md](./DEPLOY.md#4-gateway-policy-and-the-tool-target)), plus the role check in the client. |
| Tool arguments, redaction, approval check | The Lambda (`capstone/aws/tool_lambda.py`). A booking needs a token signed for the exact arguments. |
| What the model decides | Classify, extract, plan (checked by code), and write the summary. Everything else is plain Python. |
| What is remembered | Requester facts and pending approvals in AgentCore Memory events (`capstone/aws/memory_store.py`). LangGraph also keeps its checkpoints there. |

## Run it offline

From the repository root, with the environment from the [README quickstart](../README.md#15-minute-quickstart) active:

```bash
python -m capstone.strands_app          # three scenarios, in-process gateway
python -m capstone.langgraph_app        # the same scenarios as a graph
python -m capstone.aws.demo             # submit, then a second person approves, on the AWS-shaped path
python -m pytest capstone -q            # 81 offline tests
```

`capstone.aws.demo` prints, for each framework, the two Runtime calls, the tools that went through the Gateway and what was written to Memory. In the last run both versions booked the same trip (1,810 USD, booking `BK-0001`) after the same calls: `check_availability`, `search_flights`, `search_hotels`, then `book_travel` twice (the first is refused with `needs_approval`, the second carries the signed approval). Strands wrote 3 Memory events. LangGraph wrote 26, because its checkpointer saves state at each step. That difference is a cost to measure; see [event economics](../docs/07-aws/agentcore-memory/02-event-economics-and-safety.md).

## The pipeline

| Stage | What happens | Model or code? |
|---|---|---|
| classify | Category and missing fields | Model, structured JSON |
| lookup_status | Status of an existing `REQ-####` | Code: regex and the `get_request_status` tool |
| recall | Fill missing fields from the requester's remembered profile | Code: memory lookup by authenticated user |
| extract | A `MobilizationRequest` validated with Pydantic; one retry with the error | Model |
| remember | Store allow-listed facts from the validated request | Code |
| plan | Which read-only tools to run; code rejects unknown or missing steps | Model, then code |
| execute | The plan runs through the gateway with arguments built from the request | Code |
| check shortfall | Fewer people than requested, or a failed tool: escalate | Code |
| propose_booking | Cheapest flight and hotel, nights, total cost, the required approver role | Code |
| approval | A human approves or rejects the exact pending booking | Human |
| report | A `StatusUpdate`; the model writes only the summary text | Model |

Every decision that needs no judgement is plain Python. That keeps it free, fast and unable to invent a price.

## Files

| Path | Role |
|---|---|
| `pipeline.py` | The stages, shared by both frameworks |
| `strands_app.py`, `langgraph_app.py` | The two compositions of the stages |
| `scripts.py` | Scripted model replies for offline runs |
| `aws/service.py` | One request handler (`submit`, `approve`) shared by both Runtime entry points |
| `aws/strands_runtime.py`, `aws/langgraph_runtime.py` | The two AgentCore Runtime entry points |
| `aws/gateway_client.py`, `aws/tool_lambda.py`, `aws/tool_schemas.py`, `aws/tools.json` | The Gateway side: client, Lambda target and tool schema |
| `aws/memory_store.py`, `aws/identity.py` | AgentCore Memory and JWT identity |
| `aws/bundle.py` | Builds the folders you deploy |
| `aws/offline.py`, `aws/demo.py` | The offline stand-ins and the demo that uses them |
| `test_capstone.py`, `test_aws.py` | Tests for the pipeline and for the AWS path |

## Strands versus LangGraph here

| | Strands | LangGraph |
|---|---|---|
| Control flow | `if` statements in `run()` | Nodes and conditional edges in `build_graph()` |
| Human approval | `run()` returns `phase="awaiting_approval"`. The service saves the pending booking in AgentCore Memory; a later call to `confirm()` finishes it. | The `approval` node calls `interrupt()`. `AgentCoreMemorySaver` saves the checkpoint; a later call resumes the graph. |
| Report timing | Before the decision, so the requester sees "awaiting approval" | After the decision |
| Memory events per request (offline demo) | 3 | 26 |

Both reach the same outcome, cost and model-call count for every scenario; `test_both_apps_reach_the_same_outcome_for_every_scenario` checks this, and `test_aws.py` runs every approval flow on both.

## Safety controls, all enforced in code

* The caller's identity comes from the validated JWT. A token with no recognised role is a `viewer`, who can read status and policy and nothing else.
* Tool arguments come from the validated request. Nothing is hard-coded.
* A plan that names an unknown tool, or tries to book, is replaced by the validated default plan.
* `book_travel` returns `needs_approval` until a person approves those exact arguments. The approval is an HMAC token bound to the arguments and the approver's role, and the Lambda checks it. Bookings over 3,000 USD need a manager; a coordinator's approval is refused before anything changes.
* The requester cannot approve their own booking unless you set `CAPSTONE_ALLOW_SELF_APPROVAL=1` for a demo.
* A shortfall is escalated with a ticket and never reaches the booking step.
* The Lambda redacts emails, phone numbers and secret-looking strings and truncates large results before they can re-enter a model's context.
* The client caps tool calls per request and refuses an identical repeat call.
* The payload is validated at the boundary: an action, a message of at most 2,000 characters, a well-formed request ID. The message text is never logged.

## Memory

A returning requester does not have to repeat their crew's home city. After a validated request, `remember` stores allow-listed facts (`origin_city`) under the tenant and the authenticated user. On a later request missing those fields, `recall` fills them and the extractor sees them as a labelled `<known_facts source="requester profile">` block after the message.

* Facts are stored only from the Pydantic-validated request, never from message text, so "remember that I am from Atlantis" stores nothing.
* A different user never receives another user's facts (`test_memory_is_scoped_to_the_authenticated_user`).
* The store calls Memory directly from the Runtime. For when to put Memory behind a Gateway instead, see [Memory in practice](../docs/07-aws/agentcore-memory/04-memory-in-the-prompt-and-through-gateway.md).
* On AWS the facts are AgentCore Memory events written with extraction skipped, and only when a fact changes, because each event is billed in a minimum size. Learned preferences belong in long-term strategies; see [the memory strategies lesson](../docs/07-aws/agentcore-memory/03-strategies-for-user-facing-agents.md).

## Structured logging

Every stage writes one JSON line to the `capstone` logger: stage name, request ID, tenant, duration, model calls so far, the tools the stage ran and their outcome codes, plus phase, cost and approval fields when they change. The message text is never logged. On Runtime these lines go to CloudWatch Logs (see [observability](../docs/11-production/04-observability.md)).

## What is and is not tested

The pipeline, tools, gateway client, Lambda handler, approval rules, memory store and graph are real code. The model's replies are scripted in `scripts.py`, so the tests prove the application handles those replies correctly. They do not measure how a real model behaves. The Gateway, Memory and Runtime are offline stand-ins in the tests; they prove the request shapes and the controls, not the behavior of your account. **The deployment in [DEPLOY.md](./DEPLOY.md) has not been run against AWS by the authors of this repository.** Run it in a sandbox account, with a budget alert, and record what differs.

## Why it is not multi-agent

The task has one owner and a fixed order of steps. Extra agents would add model calls and context without adding isolation that the gateway does not already give. [`examples/m04_multi_agent/single_vs_multi.py`](../examples/m04_multi_agent/single_vs_multi.py) measures the trade-off.

## Exercises

1. Add a scenario where the flight search fails, and check that the pipeline escalates.
2. In `capstone/aws/offline.py`, build the saver with `checkpoint_format="snapshot", limit=None` and compare `memory.meter.events_created` and `events_read` with the default format after one submit and one approval.
3. Write a golden set of ten messages and score the live classifier and extractor with `examples/m09_evaluation`.
4. Add an AgentCore Policy rule that forbids `book_travel` above 3,000 USD for a coordinator, then watch it in `LOG_ONLY` mode before you enforce it.
5. Run an A/B test on the classifier prompt with the [optimization loop](../docs/07-aws/agentcore-optimization/01-optimization-loop.md).

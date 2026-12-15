# Capstone: Agentic AI Travel and Workforce Coordination Platform

One application that combines the library's techniques: classification, validated extraction, planning, tool calling through a security gateway, deterministic decisions, escalation, human approval, structured status updates, trajectory evaluation and token accounting. It is implemented twice, with Strands and with LangGraph, on the same stage functions.

## Run from the repository root

```bash
python -m capstone.strands_app
python -m capstone.langgraph_app
python -m pytest capstone -q
```

Both commands run three scenarios offline: a one-welder trip that is approved and booked, a shortfall that is escalated, and a request with missing details.

## The pipeline

See the [interactive runtime diagram](../docs/diagrams/capstone-runtime.html) for the same flow, with the source lines behind each component.

| Stage | What happens | Model or code? |
|---|---|---|
| classify | Category and missing fields | Model, structured JSON |
| lookup_status | Status of an existing `REQ-####` | Code: regex and the `get_request_status` tool |
| recall | Fill missing fields from the requester's remembered profile | Code: memory lookup by authenticated user |
| extract | A `MobilizationRequest` validated with Pydantic; one retry with the error | Model |
| remember | Store allow-listed facts from the validated request | Code |
| plan | Which read-only tools to run; code rejects unknown or missing steps | Model, then code |
| execute | The plan runs through `ToolGateway` with arguments built from the request | Code |
| check shortfall | Fewer people than requested, or a failed tool: escalate | Code |
| propose_booking | Cheapest flight and hotel, nights, total cost, the required approver role | Code |
| approval | A human approves or rejects the exact pending booking | Human |
| report | A `StatusUpdate`; the model writes only the summary text | Model |

Every decision that needs no judgement is plain Python. That keeps it free, fast and unable to invent a price.

## Strands versus LangGraph here

| | Strands (`strands_app.py`) | LangGraph (`langgraph_app.py`) |
|---|---|---|
| Control flow | `if` statements in `run()` | Nodes and conditional edges in `build_graph()` |
| Human approval | `run()` returns `phase="awaiting_approval"`; your UI calls `confirm()` later. Your app stores the pending state. | The `approval` node calls `interrupt()`. The checkpointer saves the state; `resume()` continues it. |
| Report timing | Before the decision, so the requester sees "awaiting approval" | After the decision |

Both reach the same outcome, cost and model-call count for every scenario; `test_both_apps_reach_the_same_outcome_for_every_scenario` checks this.

## Safety controls, all enforced in code

* Tool arguments come from the validated request. Nothing is hard-coded.
* A plan that names an unknown tool, or tries to book, is replaced by the validated default plan.
* `book_travel` returns `needs_approval` until a person approves those exact arguments. Bookings over 3,000 USD need a manager; a coordinator's approval is refused.
* A shortfall is escalated with a ticket and never reaches the booking step.

## Expected output (offline, abridged)

```text
=== welder_houston ===
"phase": "travel_booked"     (pending booking approved by a coordinator: 1810 USD)
=== shortfall ===
"phase": "escalated"         (only 2 of 3 welders free for the dates)
=== missing_dates ===
"phase": "needs_info"        (no tool was called)
```

## Memory

A returning requester does not have to repeat their crew's home city. After a validated request, `remember` stores allow-listed facts (`origin_city`) under the authenticated tenant and user. On a later request missing those fields, `recall` fills them and the extractor sees them as a labelled `<known_facts source="requester profile">` block after the message.

* Pass `memory=p.DictProfileStore()` to the Strands app, or `memory=p.LangGraphProfileStore(InMemoryStore())` to `build_graph`. In production, back the same `ProfileStore` interface with DynamoDB or AgentCore Memory.
* Facts are stored only from the Pydantic-validated request, never from message text, so "remember that I am from Atlantis" stores nothing.
* A different user never receives another user's facts (`test_memory_is_scoped_to_the_authenticated_user`).

For the AgentCore Memory strategies and how to put long-term memory into prompts, see [the memory strategies lesson](../docs/07-aws/agentcore-memory/03-strategies-for-user-facing-agents.md).

## Structured logging

Every stage writes one JSON line to the `capstone` logger: stage name, request ID, tenant, duration, model calls so far, the tools the stage ran and their outcome codes, plus phase, cost and approval fields when they change. The message text is never logged. The LangGraph approval pause is not logged as a failure; the booking after the decision is logged as its own stage. Send these lines to CloudWatch Logs to query cost and outcomes per request (see [observability](../docs/11-production/04-observability.md)).

## What is and is not tested

The pipeline, tools, gateway, approval rules and graph are real. The model's replies are scripted in `scripts.py`, so the tests prove the application handles those replies correctly. They do not measure how a real model behaves. Set `PEL_LIVE=1` (see [how to use the library](../docs/00-start-here/how-to-use.md)) to run the same code against Bedrock; this has not been run live.

## Why it is not multi-agent

The task has one owner and a fixed order of steps. Extra agents would add model calls and context without adding isolation that the gateway does not already give. [`examples/m04_multi_agent/single_vs_multi.py`](../examples/m04_multi_agent/single_vs_multi.py) measures the trade-off.

## Exercises

1. Add a scenario where the flight search fails, and check that the pipeline escalates.
2. Replace `InMemorySaver` with a durable checkpointer and resume the approval from a second process.
3. Write a golden set of ten messages and score the live classifier and extractor with `examples/m09_evaluation`.

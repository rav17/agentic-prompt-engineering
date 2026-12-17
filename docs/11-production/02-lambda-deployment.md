# Deploying an agent on AWS Lambda

## 1. Why it matters for agents

**In one sentence:** validate the event, build the model once per environment and the agent once per request, and bound every run by calls and a timeout well under 15 minutes.

Lambda is the simplest place to run a short agent: no servers, and you pay for the time it runs. It has three properties that shape agent code: one invocation can run for at most 15 minutes, the execution environment is reused between invocations, and the package size is limited. Agent code that ignores these is slow on cold starts or times out mid-loop.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Lambda handler patterns: event validation, a module-level model, a per-request agent and bounded runs |
| Inputs | An event contract, a timeout, memory and an execution role |
| Output | A short agent run that does not leak conversations between requests |
| Use when | An agent run is short and request-shaped |
| Skip when | A run needs a long session or more than 15 minutes |
| Cost shape | Cold starts and package size affect latency, and reserved concurrency caps spend |

**Validate the event before the agent sees it.** The event is untrusted input. Check the type and size, and pass only the user text to the agent. Never put raw event fields into the system prompt.

**Create the agent once per execution environment, conversation per request.** Build the model object at module level, so warm invocations reuse it. Create a fresh `Agent` per request (or reset its messages), so one user's conversation never leaks into the next request.

**Bound every run.** Set a call limit in the tool gateway and a Lambda timeout comfortably above your slowest expected run, both well below 15 minutes.

**Package for size.** A `.zip` package (including layers) can be at most 250 MB unzipped. Above that, use a container image (up to 10 GB). Container-image functions do not support layers.

**Reduce cold starts.** Lambda SnapStart supports Python 3.12 and later, on published versions and aliases, and not together with provisioned concurrency. With SnapStart, anything created during initialization is shared by every environment restored from the snapshot; recreate unique values such as random seeds and connections after restore.

**Configuration from the environment.** Model IDs, table names and the log level come from environment variables (the examples read `PEL_MODEL_ID`). Secrets go in AWS Secrets Manager, never in code or in the prompt.

## 3. Template

```text
Function: {{function_name}}
Runtime: python3.12 or later; package: {{zip_or_container}} ({{size}} MB)
Timeout: {{seconds}} (slowest expected run {{seconds}}, hard maximum 900)
Memory: {{mb}}; reserved concurrency: {{limit}} (caps spend and model throughput)
Environment: PEL_MODEL_ID={{model_id}}, {{other_variables}}
Event contract: {"message": string, max {{n}} characters}; anything else is rejected with 400
Agent limits: max {{n}} tool calls per request; output at most {{n}} lines
Execution role: {{statements, see examples/m06_security/iam_policy.py}}
```

**Where this template sits in the full request:** the specification is deployment configuration and not prompt text. The event contract decides what reaches the agent (only the user text, never raw event fields in the system prompt), and the model ID, limits and role come from environment variables and function settings.

## 4. Bad → good

**Bad:** the whole event is pasted into the prompt, and one global `Agent` keeps every user's history.

```python
agent = Agent(model=model, system_prompt=PROMPT)

def lambda_handler(event, context):
    return {"answer": str(agent(json.dumps(event)))}  # untrusted fields + shared history
```

**Good:** validate, then use a fresh conversation for each request.

```python
# handler.py, illustrative
import json
import os

from strands import Agent
from strands.models import BedrockModel

MODEL = BedrockModel(model_id=os.environ["PEL_MODEL_ID"])  # created once per execution environment
SYSTEM_PROMPT = open("coordinator.md", encoding="utf-8").read()


def lambda_handler(event, context):
    message = event.get("message")
    if not isinstance(message, str) or not 0 < len(message) <= 2000:
        return {"statusCode": 400, "body": json.dumps({"error": "message must be 1-2000 characters"})}
    agent = Agent(model=MODEL, system_prompt=SYSTEM_PROMPT, callback_handler=None)  # fresh history
    result = agent(message)
    return {"statusCode": 200, "body": json.dumps({"answer": str(result)})}
```

## 5. Token and cost impact

Lambda bills duration, and an agent spends most of its duration waiting for the model. Every avoidable model call therefore costs twice: once in tokens and once in Lambda time. A fresh `Agent` per request also keeps input tokens flat, because no earlier user's history is re-sent. Reserved concurrency puts a ceiling on how many runs, and so how much spend, can happen at once.

## 6. Agentic twist

A human-approval step cannot wait inside Lambda. Return `awaiting_approval`, store the pending booking (for example in DynamoDB, keyed by request ID), and run a second invocation when the approver decides. This is the Strands design in `capstone/strands_app.py`.

## 7. Framework snippets

LangGraph on Lambda, illustrative: compile the graph once at module level with a durable checkpointer, and pass a `thread_id` per conversation.

```python
GRAPH = build_graph(call_model, gateway, checkpointer=durable_checkpointer)  # module level

def lambda_handler(event, context):
    config = {"configurable": {"thread_id": event["request_id"]}}
    return GRAPH.invoke({"message": event["message"]}, config)
```

`build_graph` is from `capstone/langgraph_app.py`. `InMemorySaver` does not survive between Lambda environments, so use a durable checkpointer such as those in `langgraph-checkpoint-aws`.

## 8. Pitfalls

* **Shared history.** A module-level `Agent` mixes users' conversations.
* **No input validation.** The event is untrusted, like any user input.
* **Timeout equal to the hard limit.** A loop that hits 15 minutes is killed without a clean answer; stop it earlier in code.
* **SnapStart with unique state.** Random seeds, tokens and connections created at init are shared after restore.
* **Packaging past the zip limit.** Move to a container image instead of trimming dependencies by trial and error.

## 9. Exercise and self-check quiz

**Exercise:** Adapt the "good" handler so that a booking request returns `awaiting_approval` with a pending booking ID, and a second event type `{"approve": "<request_id>", "approver": "<user>"}` completes it. Which data must be stored between the two invocations, and where?

<details>
<summary>Suggested solution</summary>

Store the pending booking arguments, the total cost, the required approver role and the request ID, for example in a DynamoDB item keyed by request ID. The second invocation loads the item, checks the approver's role against the stored requirement, approves exactly the stored arguments through the gateway, books, and marks the item done. Nothing about the approval lives in the model's context.

</details>

**Quiz**

1. Why build the `BedrockModel` at module level but the `Agent` inside the handler?
2. Your package is 300 MB unzipped. What are your options?
3. You enable SnapStart. What must you check in your initialization code?

<details>
<summary>Answers</summary>

1. The model object is safe to share and slow to create; the agent holds conversation history, which must not be shared between users.
2. Use a container image (up to 10 GB), or remove dependencies until the zip package is under 250 MB unzipped.
3. Anything that must be unique per environment, such as random seeds or connections, has to be recreated after restore, because the snapshot is shared.

</details>

## 10. Sources

- [Lambda SnapStart](https://docs.aws.amazon.com/lambda/latest/dg/snapstart.html) - doc, 2026-12-14: supports Python 3.12 and later; published versions only; not with provisioned concurrency.
- [Lambda deployment package size (AWS re:Post)](https://repost.aws/knowledge-center/lambda-deployment-package-size) - 2026-12-14: 250 MB unzipped for zip packages; container images up to 10 GB; no layers for images.
- [SnapStart for container images (AWS Compute blog)](https://aws.amazon.com/blogs/compute/get-started-with-aws-lambda-snapstart-for-container-images/) - 2026-12-14: state captured at init is shared by restored environments.
- `BedrockModel` and `Agent` parameters - introspect, `strands-agents` 1.69.0 (see the [verification log](../reference/verification-log.md)).

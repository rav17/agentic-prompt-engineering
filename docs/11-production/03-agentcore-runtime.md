# Deploying an agent on AgentCore Runtime

## 1. Why it matters for agents

**In one sentence:** wrap the agent with an entry point, use a session ID for continuity, and keep durable context in Memory or your own store, because a session is not storage.

Amazon Bedrock AgentCore Runtime hosts agent code in isolated sessions. Each session runs in its own microVM, keeps context across calls within the session, and is terminated with its memory sanitized when it ends. That suits multi-turn agents and long tool loops better than a single Lambda invocation. You trade some control for less infrastructure work. The cost and lifecycle details are in [Runtime cost and lifecycle](../07-aws/agentcore-runtime/01-runtime-cost-and-lifecycle.md); this lesson covers the code and the deployment workflow.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | An entry point on AgentCore Runtime, isolated microVM sessions and a CLI deployment workflow |
| Inputs | A payload contract, a session ID source, idle and lifetime limits and an execution role |
| Output | A hosted agent with session isolation and durable context kept elsewhere |
| Use when | Agents need multi-turn sessions or long tool loops |
| Skip when | A single short Lambda invocation is enough |
| Cost shape | Runtime bills CPU and memory, and limits and state-saving are your design |

**Entry point.** Wrap your agent with `BedrockAgentCoreApp` and an `@app.entrypoint` function that receives the payload and a request context, then call `app.run()`. The context carries the `session_id`.

**Sessions.** A session is identified by a `runtimeSessionId`. By default it ends after 15 minutes idle or 8 hours in total; both limits can be adjusted. A later request with the same ID after termination starts a new environment, so session state is not storage. Keep durable context in AgentCore Memory or your own store.

**Workflow with the AgentCore CLI** (current developer guide):

1. `agentcore create --name MyProject --framework Strands --model-provider Bedrock` creates a project with a Strands agent. Add `--memory shortTerm` for a Memory resource. Older guides use `--template agent-python-strands`; run `agentcore create --help` for the flags your version accepts.
2. `agentcore dev` runs it locally (`--mode browser` opens the Agent Inspector).
3. `agentcore build`, then `agentcore deploy`, creates the cloud resources.
4. `agentcore status` checks them; `agentcore invoke --runtime agent --payload '{"prompt": "..."}'` calls the deployed agent.

**Use Runtime when** sessions are multi-turn or long, or you want managed hosting with session isolation. **Prefer Lambda when** each request is short and independent and you already run Lambda pipelines.

## 3. Template

```text
Agent: {{agent_name}}; template: {{agentcore_template}}
Payload contract: {"prompt": string, max {{n}} characters}
Session ID source: {{who_assigns_runtimeSessionId}}
Idle timeout: {{minutes}} (default 15); maximum lifetime: {{hours}} (default 8)
Durable context: {{agentcore_memory_or_store}}; what is stored: {{facts}}
Model ID: from configuration ({{env_var}})
Execution role reviewed before deploy: {{yes_and_by_whom}}
```

**Where this template sits in the full request:** the record is deployment documentation and not prompt text. It specifies the payload the entry point accepts (which becomes the user message), who assigns the session ID, and where durable facts live, while the system prompt stays in your agent code.

## 4. Bad → good

**Bad:** trust the payload, and keep the user's facts in a module-level dictionary "because the session keeps it".

**Good:** validate the payload, bound the run, and keep durable facts outside the session.

```python
# agent_entrypoint.py, illustrative
import os

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from strands import Agent
from strands.models import BedrockModel

app = BedrockAgentCoreApp()
MODEL = BedrockModel(model_id=os.environ["PEL_MODEL_ID"])


@app.entrypoint
def handle(payload: dict, context) -> dict:
    prompt = payload.get("prompt")
    if not isinstance(prompt, str) or not 0 < len(prompt) <= 2000:
        return {"error": "prompt must be 1-2000 characters"}
    agent = Agent(model=MODEL, system_prompt="You coordinate workforce travel.", callback_handler=None)
    return {"answer": str(agent(prompt)), "session_id": context.session_id}


if __name__ == "__main__":
    app.run()
```

## 5. Token and cost impact

Runtime bills compute while a session is active; see the Runtime cost lesson for how idle and active time are counted. Model tokens are billed separately by Bedrock. Two levers matter most: end or time out sessions you no longer need, and keep the per-turn context small, because a long session that re-sends its whole history pays for it on every turn.

## 6. Agentic twist

A session can live for hours, so an agent can run a long tool loop or wait for a short human decision inside one session. Approvals that may take days still belong outside the session: the session may end before the approver answers.

## 7. Framework snippets

Strands with AgentCore Memory, illustrative. The configuration fields match `bedrock-agentcore` 1.30.0, and `tools/mocks/frameworks.py` uses the same classes offline:

```python
from bedrock_agentcore.memory.integrations.strands.config import AgentCoreMemoryConfig
from bedrock_agentcore.memory.integrations.strands.session_manager import AgentCoreMemorySessionManager

config = AgentCoreMemoryConfig(
    memory_id=os.environ["PEL_MEMORY_ID"],
    session_id=context.session_id,
    actor_id=authenticated_user_id,  # from your identity provider, never from the payload text
)
agent = Agent(model=MODEL, session_manager=AgentCoreMemorySessionManager(config, region_name="us-east-1"))
```

The request context has no user identity field. Take the actor ID from your authentication layer, never from text the user typed. With a `CUSTOM_JWT` authorizer and `Authorization` on the runtime's request header allowlist, Runtime validates the token and forwards the header in `context.request_headers`, so your code can read the `sub` claim from a token it knows was checked. The [capstone](../../capstone/aws/identity.py) does this, and [its deployment guide](../../capstone/DEPLOY.md) shows the setup. LangGraph agents can also be hosted on Runtime; see the [LangGraph guide](../08-frameworks/langgraph/guide.md).

## 8. Pitfalls

* **Session state as storage.** Terminated sessions lose their state.
* **Actor ID from the prompt.** A user could claim to be someone else; bind memory to the authenticated identity.
* **Deploying without reviewing IAM.** Read the execution role the CLI creates and remove what you do not need.
* **Outdated CLI commands.** Older guides use `agentcore configure` from the starter toolkit. Follow the current developer guide.

## 9. Exercise and self-check quiz

**Exercise:** Create a project with the AgentCore CLI's Strands template, replace its agent with the coordinator prompt from `workforce/prompts/coordinator.md`, and run it locally with `agentcore dev`. Before deploying, list every permission in the generated execution role and mark the ones the coordinator needs.

<details>
<summary>Suggested solution</summary>

The coordinator needs model invocation for its configured model (three statements for a global cross-Region profile; see `examples/m06_security/iam_policy.py`), access to its AgentCore Memory resource, and log delivery. Anything else, such as broad wildcards or unrelated services, should be removed before `agentcore deploy`. Running `agentcore dev` first costs no Runtime compute.

</details>

**Quiz**

1. A user returns after 20 minutes of silence with the same session ID. What happens to the in-session state?
2. Where should the actor ID for AgentCore Memory come from?
3. When is Lambda the better choice than Runtime?

<details>
<summary>Answers</summary>

1. With the default 15-minute idle timeout, the session was terminated. The request starts a new environment; only durable stores such as AgentCore Memory still hold the context.
2. From the authenticated identity in your application, not from the payload or the conversation.
3. For short, independent requests, especially when you already deploy and monitor Lambda functions.

</details>

## 10. Sources

- [Get started with AgentCore Runtime using the AgentCore CLI](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-get-started-cli.html) - doc, 2026-12-14: `create`, `dev`, `build`, `deploy`, `status`, `invoke`.
- [AgentCore quotas: session lifecycle](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html) - doc, 2026-12-14: 15-minute idle timeout, 8-hour maximum, both adjustable.
- [How AgentCore Runtime works](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-how-it-works.html) - doc, 2026-12-14: microVM per session, memory sanitized on termination, session state is ephemeral.
- `BedrockAgentCoreApp`, `entrypoint`, `run` and `RequestContext` (fields `session_id`, `request_headers`, `request`) - introspect, `bedrock-agentcore` 1.30.0, 2026-12-14.

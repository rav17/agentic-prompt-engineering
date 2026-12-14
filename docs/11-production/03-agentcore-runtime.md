# AgentCore Runtime deployment

## 1. When to use AgentCore Runtime instead of Lambda

Use AgentCore Runtime when:
- You want built-in session routing without managing DynamoDB session keys.
- You need AgentCore Memory for cross-session facts without writing a custom retrieval layer.
- Your agent runs streaming responses and you want the runtime to manage the connection.

Use Lambda directly when:
- You need fine-grained control over cold-start behaviour.
- You have an existing Lambda CI/CD pipeline.
- Your team is more familiar with Lambda than with AgentCore.

## 2. Entry point shape

The documented entry pattern is `BedrockAgentCoreApp` with a `@app.entrypoint` function:

```python
# agent_entrypoint.py — illustrative
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from strands import Agent
from strands.models import BedrockModel

app = BedrockAgentCoreApp()

@app.entrypoint
def handle(payload: dict, context) -> dict:
    # Validate payload size and shape before passing to the agent
    message = payload.get("message", "")
    if not isinstance(message, str) or len(message) > 2000:
        return {"error": "invalid input"}

    model = BedrockModel(model_id="anthropic.claude-3-5-sonnet-20241022-v2:0")
    agent = Agent(model=model, system_prompt="You coordinate workforce.", callback_handler=None)
    return {"answer": str(agent(message))}

if __name__ == "__main__":
    app.run()
```

## 3. Deployment steps (outline)

The AgentCore CLI provides a Strands template. Follow the current quickstart in the developer guide — CLI commands change between releases.

```bash
# outline only — verify commands against the current CLI docs before running
agentcore init --runtime strands
# review generated IAM, Dockerfile and runtime config
agentcore deploy --name meridian-coordinator --region us-east-1
```

Before running `deploy`:
1. Review the generated IAM role. Remove any actions you do not need.
2. Check the generated `Dockerfile` for the Python version and dependency pins.
3. Confirm the region has AgentCore Runtime available.
4. Estimate the monthly cost from the Runtime pricing page.

## 4. Session and memory

```python
# Injecting AgentCore Memory into the runtime entrypoint — illustrative
from bedrock_agentcore.memory.integrations.strands.session_manager import AgentCoreMemorySessionManager
from bedrock_agentcore.memory.integrations.strands.config import AgentCoreMemoryConfig

memory_config = AgentCoreMemoryConfig(
    memory_id="<your-memory-id>",  # created in the console or CLI, stored in PEL_MEMORY_ID
    session_id=context.session_id,
    actor_id=context.actor_id,
)
session_manager = AgentCoreMemorySessionManager(memory_config, region_name="us-east-1")
agent = Agent(model=model, system_prompt=PROMPT, session_manager=session_manager)
```

The session manager injects retrieved user facts into the latest user message. See `docs/07-aws/agentcore-memory` for details.

## 5. Sources

- [AgentCore Runtime developer guide](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime.html)
- [AgentCore Runtime CLI quickstart](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-deploy-cli.html)
- [AgentCore Memory developer guide](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory.html)

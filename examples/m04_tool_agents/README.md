# Tool-calling agents: Strands and LangGraph on one set of tools

A coordinator agent that checks availability, flights and hotels for a workforce request. The same prompt, tools, policy gateway and scripted decisions run in both frameworks, so you can compare the two without the business logic changing.

| File | What it shows |
|---|---|
| `decide_vs_execute.py` | The boundary between the model **requesting** a tool and your code **executing** it. No framework. A viewer's booking request is refused, a coordinator's needs approval. |
| `strands_agent.py` | `Agent(model, system_prompt, tools)`; Strands runs the loop. |
| `langgraph_agent.py` | `create_agent(model, tools, system_prompt)`; LangGraph runs the loop as a graph. |
| `common.py` | The shared scenario and scripted model decisions. |

The tools live in [`workforce/`](../../workforce). `workforce/policy.py` holds the gateway that validates arguments, blocks repeated calls, limits the number of calls and requires approval.

## Run from the repository root

```bash
python -m examples.m04_tool_agents.decide_vs_execute
python -m examples.m04_tool_agents.strands_agent
python -m examples.m04_tool_agents.langgraph_agent
python -m pytest examples/m04_tool_agents -q
```

## Expected output (abridged, `decide_vs_execute`)

```text
--- role: viewer
 model asked: book_travel({"employee_ids": ["E100"], ...})
 application: not_allowed
--- role: coordinator
 model asked: book_travel({"employee_ids": ["E100"], ...})
 application: needs_approval
```

The agent examples print a JSON summary: the tools the model requested, the tools the application ran, the model call count and token usage. Offline, the "model" is a script, so the answer text is fixed. Set `PEL_LIVE=1` (see [how to use](../../docs/00-start-here/how-to-use.md)) to run the same code against Bedrock.

## What to notice

* The input token count is large for such a small task. Most of it is the seven tool schemas, re-sent on every model call. Try removing tools the task does not need and measure again.
* A `viewer` run offers the model only two tools. The model cannot call what it cannot see, and the gateway refuses it anyway.

Lesson: [Tool descriptions and results](../../docs/04-agentic-prompt-design/tool-descriptions.md).

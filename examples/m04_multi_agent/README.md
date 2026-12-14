# Multi-agent patterns in Strands and LangGraph, and when not to use them

Every example runs the same workforce request on the same tools and gateway, with scripted model decisions, so the frameworks and the architectures can be compared on model calls and tokens.

| File | Pattern |
|---|---|
| `strands_multi.py` | Supervisor and workers with `Agent.as_tool`; a fixed `GraphBuilder` pipeline with step and time limits; a `Swarm` with handoffs |
| `langgraph_multi.py` | Supervisor with workers as tools; a `Command` handoff that passes only the fields the next node needs; `Send` fan-out with a reducer |
| `hierarchical.py` | Two levels: a program manager delegates to a mobilization lead (which has its own workers) and a compliance agent. Both frameworks. |
| `single_vs_multi.py` | The same task as one agent with all tools, one agent with only the needed tools, and a supervisor with workers |

## Run from the repository root

```bash
python -m examples.m04_multi_agent.strands_multi
python -m examples.m04_multi_agent.langgraph_multi
python -m examples.m04_multi_agent.hierarchical
python -m examples.m04_multi_agent.single_vs_multi
python -m pytest examples/m04_multi_agent -q
```

## Expected output (offline)

```text
hierarchical: model calls: {'single_agent': 4, 'flat_supervisor': 8, 'two_level_hierarchy': 13}
single_vs_multi:
            single_all_tools: {'model_calls': 4, 'tokens': 6064}
         single_needed_tools: {'model_calls': 4, 'tokens': 3640}
                 multi_agent: {'model_calls': 8, 'tokens': 2835}
```

Token counts are approximate. The hierarchy also runs a policy check the other two skip, so compare per unit of work done.

## What the tests check

* **Least privilege per level.** In the hierarchy the program manager sees only its two delegates, the lead sees only its workers, and only the workers see business tools.
* **Context isolation in both directions.** A worker receives one task string, not the original conversation. Raw tool output never reaches the top; only each delegate's one-line answer does.
* **Same outcome in both frameworks**, with the same calls in the same order.

## When to use which

| Shape | Use it when | Cost |
|---|---|---|
| One agent, only the tools it needs | Most tasks | Lowest |
| Supervisor and workers | Workers need isolated context, different models, or tools that must be kept apart | Every delegation adds at least two model calls |
| Fixed graph | The order of steps is known; code, not a model, should decide it | No routing calls |
| Swarm or handoffs | Peers must pass control based on what they find | Shared context grows with each handoff |
| Hierarchy | A flat supervisor would need too many delegates or too much context to choose well | Each level adds decision and summary calls |

Measure before adding agents: `single_vs_multi.py` shows that trimming one agent's tool list cuts most of the tokens that splitting into workers does, with half the model calls.

Lesson: [Multi-agent prompts, and when not to use multi-agent](../../docs/04-agentic-prompt-design/multi-agent-prompts.md).

# Individual agent patterns in Strands and LangGraph

Four patterns, each written twice. Every function reports `model_calls`, because the number of model calls is the cost driver.

| Pattern | Strands (`strands_patterns.py`) | LangGraph (`langgraph_patterns.py`) |
|---|---|---|
| **Routing** | Python `if`: regex first, small-model classifier second | `add_conditional_edges` after a deterministic node |
| **Reflection** | `for` loop: writer, critic, reviser, with a round cap | write/critique nodes and a conditional edge that loops or ends |
| **Plan-and-execute** | One planner agent, then a Python loop runs each step through the gateway | `plan` node, then a deterministic `execute` node |
| **Parallelization** | `ThreadPoolExecutor` over independent agents | Two edges out of `START` run both nodes in one step |

Strands gives you the agent and you write the control flow in Python. LangGraph asks you to declare the control flow as a graph, which costs more code and buys inspectability, checkpoints and interrupts. Neither is better in general. See the [comparison](../../docs/08-frameworks/comparison.md).

## Run from the repository root

```bash
python -m examples.m03_patterns.strands_patterns
python -m examples.m03_patterns.langgraph_patterns
python -m pytest examples/m03_patterns -q
```

## Expected output (offline, scripted model)

```text
route: {'category': 'mobilization', 'model_calls': 1} {'category': 'status_query', 'model_calls': 0}
reflect: {'final': 'Welder E100 is planned for Houston. Total cost: 1810 USD.', 'rounds': 2, 'model_calls': 4}
plan-and-execute: {'plan': ['check_availability', 'search_flights', 'search_hotels'], 'outcomes': [...ok...], 'model_calls': 1}
parallel: {'picks': {'flight': 'FL-PNQ-HOU-1', 'hotel': 'HT-HOU-1'}, 'model_calls': 2}
```

## Cost lessons built into the code

* Routing: the regex answered one of two messages with **zero** model calls.
* Reflection: the cap (`max_rounds`) is the stopping condition. Test it with a critic that never approves.
* Plan-and-execute: one model call for any number of steps; a ReAct loop would use one call per step.
* Parallelization saves **time**, not tokens. The call count is the same.

Lessons: [Agentic patterns in frameworks](../../docs/03-reasoning-and-acting/react-tool-loop.md).

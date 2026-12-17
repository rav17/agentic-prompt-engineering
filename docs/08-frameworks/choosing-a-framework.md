# When to use Strands Agents and when to use LangGraph

This lesson helps you pick a framework for an agentic application on AWS. It uses the pinned stack in this repository (Strands Agents 1.69.0, LangGraph 1.3.3, LangChain 1.6.0). AWS and framework facts were checked against the sources in section 10 on 2026-12-14. For a feature-by-feature table, see the [comparison](./comparison.md); this page is about the decision.

## 1. Why it matters for agents

**In one sentence:** pick Strands when the model should drive a loop and LangGraph when you can draw the process, then write down the decision and the evidence that would change it.

The framework decides who owns the control flow. In Strands the model drives a loop: it reads the prompt, picks tools and decides when it is done. In LangGraph you draw the flow as a graph of nodes and edges, and the model only acts inside the nodes you give it. That choice shapes how easy it is to audit a run, resume it after a failure, pause it for a person, and keep deterministic steps out of the model's hands. Changing framework later means porting state, memory, approvals and tests, so make the choice on purpose and write down why.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Questions about the shape of the work, pauses, resumption, audit and team skills lead to a framework choice |
| Inputs | The work shape, pause needs, audit needs, languages and existing code |
| Output | A decision record with reasons and the evidence that would change it |
| Use when | You are starting a new agent or considering a switch |
| Skip when | The framework is already fixed and working |
| Cost shape | Switching later means porting prompts, tools and state |

**Start from the shape of the work, not the framework.** Ask whether the task is open-ended (the model must choose the steps) or a known process (you can draw the steps on a whiteboard). Then check the operational needs: pauses, resumption, audit and team skills.

**Choose Strands when:**

| Signal | Why Strands fits |
|---|---|
| The model should choose tools and steps, and the steps vary per request | The model-driven `Agent` loop handles this with little code: a system prompt, tools and a model |
| You build mainly on Amazon Bedrock and AgentCore | `BedrockModel`, the AgentCore Memory session manager and the AgentCore CLI `Strands` framework option work together with little glue |
| You need a TypeScript agent as well as Python | The AgentCore CLI supports TypeScript for Strands (and Vercel AI) only |
| Multi-agent needs fit a ready-made pattern | Agents as tools, `Swarm` (agents hand off with shared context), `GraphBuilder` and sequential workflows are built in |
| You want approval at the tool call | A `BeforeToolCallEvent` hook can call `event.interrupt()` and the run resumes with the person's answer ([example](../../examples/m04_human_approval/strands_interrupt.py)) |
| The team is new to agents | Fewer concepts to learn before the first working agent |

**Choose LangGraph when:**

| Signal | Why LangGraph fits |
|---|---|
| The process is known: fixed steps, branches, loops, parallel fan-out and joins | `StateGraph` makes each step a node and each branch an edge, so the path is in code, not in the prompt |
| Deterministic and model-driven steps are mixed | Plain Python nodes (validation, lookups, policy checks) sit next to model nodes in one graph, with no model call for the deterministic steps |
| A run must survive restarts or wait a long time for a person | A checkpointer saves state after each step; `interrupt()` pauses and `Command(resume=...)` continues from that node, even in a new process |
| Auditors need to see exactly which branch ran | Typed state and per-node traces show the path; checkpoints let you replay or fork from an earlier step ("time travel") |
| You already use LangChain integrations or LangSmith | You reuse the tools, middleware and tracing you have |

**Either works** for a single tool-using agent with a bounded loop. Both call Bedrock, both use AgentCore Memory, both deploy to AgentCore Runtime (the AgentCore CLI offers `--framework Strands` and `--framework LangChain_LangGraph`), and both support the A2A protocol there. For a plain ReAct agent, LangChain's `create_agent` is as short as a Strands `Agent`.

**What does not decide it:**

* **Security.** Neither framework makes a tool safe. Authorization, approval and argument checks belong in trusted code such as this repository's `ToolGateway` ([`workforce/policy.py`](../../workforce/policy.py)), and in IAM.
* **Token cost.** Cost follows from the number of model calls, the history re-sent each turn, tool schema size and caching. Both frameworks can be cheap or expensive. Measure with the same prompts and cases.
* **Prompt quality.** The same prompt files run in both frameworks here ([`workforce/prompts/`](../../workforce/prompts/)).

**Decision questions, in order:**

1. Can you draw the process as fixed steps that auditors must be able to check? If yes, lean to LangGraph. If the steps are only "agent A then agent B", a Strands workflow or `GraphBuilder` may be enough.
2. Must a run pause for longer than one session, or resume after a crash in the middle? If yes, LangGraph with a durable checkpointer is the direct fit. In Strands, keep pending work in your own store, as the [capstone](../../capstone/strands_app.py) does.
3. Is the task open-ended, with the model choosing among tools? If yes, lean to Strands, or LangChain `create_agent` if the team already uses LangChain.
4. What does the team know, and what code already exists? A familiar framework lowers the risk of subtle state bugs.
5. Still unsure? Build both on one task contract and compare them with the [comparison template](./comparison.md#3-template). This repository's [capstone](../../capstone/README.md) does exactly that.

**Combining them.** A LangGraph node can call any Python function, including a Strands agent. That gives you a LangGraph outer workflow with a model-driven step inside it. Use it only when you need both: it doubles the dependencies, the tracing setup and the upgrade work.

## 3. Template

Record the decision so the next person can check it:

```text
Application: {{name}}
Shape of the work: {{open_ended_or_known_process}}; steps: {{list_or_unknown}}
Pauses: {{none_or_approval_and_longest_wait}}; resume after failure required: {{yes_no}}
Audit need: {{who_checks_which_path}}
Deterministic steps that must not go through the model: {{steps}}
Languages: {{python_typescript}}; existing code or integrations: {{langchain_strands_none}}
Team experience: {{framework_and_level}}
Decision: {{strands_or_langgraph}} because {{reasons_tied_to_the_rows_above}}
Evidence that would change the decision: {{measurement_or_requirement}}
Prototype comparison done: {{yes_with_link_or_no_and_why}}
```

**Where this template sits in the full request:** the record is a decision document and not prompt text. It never goes in a request. It records who owns control flow, which steps must not pass through the model, and how pauses and resumption are handled, and those answers then decide where each prompt is placed.

## 4. Bad → good

**Bad:** "LangGraph is more powerful, so we use it for the FAQ bot." The bot answers one question with one retrieval tool. The team now maintains a graph, a state schema and a checkpointer for a two-step loop.

**Bad:** "Strands is simpler, so we use it for refunds." The refund flow has five fixed steps, a manager approval that can take two days and an auditor who must see each step. The prompt now carries the process rules, and the pending approval lives in a dictionary.

**Good:** The FAQ bot uses a Strands `Agent` with one tool and a call limit. The refund flow uses a LangGraph `StateGraph`: deterministic nodes validate the claim and check policy, a model node drafts the reply, `interrupt()` waits for the manager, and a durable checkpointer keeps the run. Both decisions are written down with the template, and both enforce refund permissions in code.

## 5. Token and cost impact

The framework changes cost only through the calls and context it produces:

* **Model calls for routing.** If the model decides every next step, each decision is a model call. A LangGraph edge, or plain Python around a Strands agent, makes deterministic routing free.
* **History re-sent each turn.** A long loop re-sends the growing transcript. Both frameworks offer trimming or summarizing (Strands `context_manager`; LangGraph `trim_messages` or middleware). Use them.
* **Tool schemas.** Every registered tool is sent on every call. Give each agent or node only the tools it needs.
* **Extra agents.** Each added agent adds calls and context. Measure first with [`single_vs_multi.py`](../../examples/m04_multi_agent/single_vs_multi.py).

Count the real requests with `tools/cost_model` and the framework's usage fields. This page quotes no prices.

## 6. Agentic twist

Agents fail in ways that ordinary services do not: they loop, call the wrong tool, or follow instructions hidden in retrieved content. Pick the framework in which your team can most easily see and stop these failures. In LangGraph the possible paths are declared, so an unexpected path is a bug you can test for. In Strands the path is decided at run time, so put the limits around the loop: a call budget, an allow-list per agent and approval hooks. In both, the model proposes and your code decides.

## 7. Framework snippets

The same rule, "manager approval above a cost limit", written both ways. Illustrative; the tested versions are in the [capstone](../../capstone/README.md).

Strands: the model runs the loop, and plain Python decides whether to pause:

```python
# illustrative
plan = planner_agent(request, structured_output_model=TripPlan).structured_output
if plan.estimated_cost > APPROVAL_LIMIT:
    return {"phase": "awaiting_approval", "plan": plan.model_dump()}  # store it; resume later
return {"phase": "done", "result": booker_agent(f"Book this plan: {plan.model_dump_json()}")}
```

LangGraph: the branch is an edge, and the pause is an interrupt saved by the checkpointer:

```python
# illustrative
graph = StateGraph(TripState)
graph.add_node("plan", plan_node)
graph.add_node("approve", approve_node)  # calls interrupt({...}) and waits
graph.add_node("book", book_node)
graph.add_edge(START, "plan")
graph.add_conditional_edges("plan", lambda s: "approve" if s["cost"] > APPROVAL_LIMIT else "book")
graph.add_edge("approve", "book")
graph.add_edge("book", END)
app = graph.compile(checkpointer=checkpointer)
```

Runnable versions of the same patterns: [`strands_patterns.py`](../../examples/m03_patterns/strands_patterns.py) and [`langgraph_patterns.py`](../../examples/m03_patterns/langgraph_patterns.py).

## 8. Pitfalls

* **Choosing by popularity or a demo.** A demo shows the easy path. Test approvals, resumption and failure paths before deciding.
* **Process rules in the prompt.** If a step must always happen, put it in code (a node or a Python check), whichever framework you use.
* **Multi-agent because the framework makes it easy.** Built-in swarms and graphs still add calls and context. Start with one agent.
* **A checkpointer that is not durable.** `InMemorySaver` loses paused runs on restart. Use a durable saver in production.
* **Session state as the approval store.** An AgentCore Runtime session ends after its idle timeout or maximum lifetime; approvals that may take days need a durable store.
* **Porting without a test suite.** Migrate only with the same evaluation cases passing in both versions.

## 9. Exercise and self-check quiz

**Exercise:** Pick a framework for each application and give the decision-question number that settled it. (a) An internal assistant that answers HR questions with a search tool and a leave-balance tool. (b) Invoice processing: extract fields, validate them against the purchase order, route exceptions to a person who may take three days, then post to the ERP system. (c) A support agent that must ship in both a Python backend and a TypeScript service.

<details>
<summary>Suggested solution</summary>

(a) Strands, by question 3: the task is open-ended over two tools, and a model-driven loop with a call limit is the least code. LangChain `create_agent` is equally fine for a LangChain team. (b) LangGraph, by questions 1 and 2: the steps are fixed and auditable, validation is deterministic, and the three-day pause needs a durable checkpointer. (c) Strands, by question 4: the AgentCore CLI supports TypeScript for Strands, so both services share one framework and its concepts. In every case the ERP posting, HR data access and approvals are enforced in code and IAM, not by the framework.

</details>

**Quiz**

1. A teammate says "LangGraph is safer, so the refund tool does not need its own checks." How do you respond?
2. Your Strands agent follows a fixed five-step process written in the system prompt, and sometimes skips step 3. What do you change?
3. A LangGraph app pauses for approval with `InMemorySaver`. After a deployment, users report that approved requests never finish. Why?

<details>
<summary>Answers</summary>

1. The framework does not authorize anything. The refund tool needs checks in trusted code (role, amount limit, approval bound to the exact arguments) and least-privilege IAM, whichever framework calls it.
2. Move the process out of the prompt. Either call the steps from Python around the agent, or model the process as a LangGraph graph or a Strands workflow, so step 3 always runs.
3. The in-memory checkpointer lost the paused state when the process restarted, so `resume` has nothing to continue from. Use a durable checkpointer.

</details>

## 10. Sources

- [LangGraph overview](https://docs.langchain.com/oss/python/langgraph/overview) - doc, 2026-12-14: low-level orchestration runtime for long-running, stateful agents; use it for explicit control over state and control flow; higher-level loops are LangChain agents.
- [LangGraph interrupts](https://docs.langchain.com/oss/javascript/langgraph/interrupts) and [time travel](https://docs.langchain.com/oss/python/langgraph/use-time-travel) - doc, 2026-12-14: state is saved at an interrupt and the run waits until resumed; replay and fork from checkpoints.
- [Strands Graph pattern](https://strandsagents.com/latest/documentation/docs/user-guide/concepts/multi-agent/graph/) and [workflow pattern](https://strandsagents.com/latest/documentation/docs/user-guide/concepts/multi-agent/workflow/) - doc, 2026-12-14: deterministic multi-agent graphs and sequential workflows.
- [AgentCore CLI frameworks](https://github.com/aws/agentcore-cli/blob/main/docs/frameworks.md) and [command reference](https://github.com/aws/agentcore-cli/blob/main/docs/commands.md) - repository docs, 2026-12-14: `--framework` values include `Strands` and `LangChain_LangGraph`; TypeScript only for Strands and Vercel AI; A2A for Strands, Google ADK and LangChain_LangGraph.
- Pinned behavior: [Strands guide](./strands/guide.md), [LangGraph guide](./langgraph/guide.md), [verification log](../reference/verification-log.md).

# Tree of thoughts: search in code, prompts as generator and evaluator

## 1. Why it matters for agents

**In one sentence:** let the model propose and score candidate steps, but keep the frontier, the budget and goal validation in code, and use it only for small searchable spaces.

Some steps an agent must take do not fall out of a left-to-right answer: choosing among refactor strategies, packing items into constraints, or finding an arithmetic combination that hits a target. A single pass commits to its first move and defends it. [Chain of thought](./chain-of-thought.md) makes the one path visible; [self-consistency](./self-consistency.md) samples several independent paths and votes; [reflection](./reflection-self-critique.md) reviews a finished draft. Tree of thoughts (ToT) generalizes these into an explicit search: generate candidate intermediate steps, evaluate them, keep the promising ones, and backtrack when a branch dies.

For agents, the production-ready reading of ToT is architectural, not textual. Keep the model as the candidate generator and the value estimator, and put the search itself - the frontier, the width and depth caps, the budget, the backtracking - in code you can test and stop. This lesson covers the concept because it completes the reasoning family, and it is labeled what it is: an experimental technique for a narrow class of tasks, not a default pattern.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Generator and evaluator prompts feed a search that code owns, with pruning and backtracking |
| Inputs | A task, a step unit, a scoring guide, width and depth caps and a node budget |
| Output | A validated goal state, or an honest no-answer within budget |
| Use when | The space is small and scoreable, a reliable evaluator exists and one-shot attempts miss |
| Skip when | The task is routine, no reliable evaluator exists, or the search would call mutating tools |
| Cost shape | Calls grow with width times depth, plus evaluator calls |

ToT frames problem solving as search over a tree of "thoughts" (coherent intermediate steps). Four pieces, from the paper:

1. **Thought decomposition.** Define the unit of a step: one arithmetic combine, one paragraph of a plan, one candidate configuration.
2. **Thought generator.** A prompt that proposes one or a few next candidates from the current partial state.
3. **State evaluator.** A prompt (or a deterministic function) that scores or ranks partial states and prunes weak ones.
4. **Search procedure.** BFS or DFS with backtracking, run by the application, with a node budget and a stop condition.

The paper reports large gains on three deliberately hard tasks (Game of 24, creative writing, mini crosswords), for example 74% against 4% for chain-of-thought promptings on Game of 24 with the model they tested ([Yao et al., 2023](https://arxiv.org/abs/2305.10601), abstract fetched 2026-12-18). The same abstract notes the tasks require non-trivial planning or search. Those are benchmark claims on adversarial puzzles, not a statement about support tickets; the paper's own framing positions ToT for tasks needing exploration and lookahead.

| | ToT | [Self-consistency](./self-consistency.md) | [Reflection](./reflection-self-critique.md) | Code-owned search |
|---|---|---|---|---|
| Structure | Tree with pruning and backtracking | Flat parallel samples | One draft, one review | Any algorithm you write |
| Who evaluates | Model or function, per node | Majority vote at the end | Model rubric, once | Deterministic scorer |
| Calls | Width x depth generations plus evaluations | k samples | 2 | Your budget |
| Backtracks | Yes | No | No | Yes |
| Best for | Small, scoreable search spaces | Steady tasks with a checkable majority | Drafts with known defect classes | Spaces you can enumerate |

**Use it when** the task is a small search over combinations (numbers to a target, slot assignments, short plans), a cheap scorer exists (exact match, a linter, a validator, a model rubric you have already evaluated), and a miss is worth the extra calls: hard instances where one-shot passes fail.

**Avoid it when** the task is routine generation, classification or retrieval (the paper's own baseline point: standard prompting handles these); when you cannot afford width-times-depth calls inside one user-visible step; when no reliable evaluator exists, because pruning on a bad score is worse than not pruning; and when the "search" would really be tool calls against live state - that is a bounded [ReAct loop](./react-tool-loop.md), not a thought tree. Never let search nodes call mutating tools; search is read-only over candidates, and the selected branch proceeds through the normal approval path.

## 3. Template
**Thought generator prompt:**

```text
You propose the next step for one partial solution. You do not finish the task.
Task: {{task}}
Current partial solution: {{partial_state}}
Step unit: {{thought_unit_definition}}

Propose {{k}} different next steps. Each must be valid for the step unit and use only the facts given.
Return JSON: {"candidates": [{"step": "...", "uses": ["{{fact_id}}"]}]}.
If no valid next step exists, return {"candidates": [], "reason": "..."}.
Return the JSON only.
```

**State evaluator prompt:**

```text
You score partial solutions for the task below. You do not solve the task.
Task: {{task}}
Scoring guide: {{scoring_guide}}

For each candidate partial solution, judge whether it can still reach a valid final answer.
Return JSON: {"scores": [{"step": "...", "keep": true | false, "reason": "one sentence"}]}.
Base keep only on the scoring guide and the facts given. Do not invent facts.
Return the JSON only.
```

Notes on the placeholders:
- `{{k}}` and the depth cap are the budget. Set both in the prompt and enforce both in code; the prompt's numbers are advisory.
- `{{thought_unit_definition}}` must be small and checkable ("combine exactly two remaining numbers with one operator"). A vague unit makes every candidate look fine.
- `{{scoring_guide}}` should be mechanical where possible. Where a model scores, evaluate the scorer itself first; an unevaluated evaluator prunes good branches.

**Where this template sits in the full request:** the generator prompt and the evaluator prompt are two separate calls inside one application loop, and the loop, the node budget and the goal check are code. The task and scoring guide are stable and cacheable, while the partial state changes at every node. Search stays read-only, and the chosen branch leaves through the normal approval path.

## 4. Bad -> good
**Bad:**
```text
Think of several possible approaches for combining the numbers 4, 7, 8 and 8 with +, -, * and / to reach exactly 24, then pick the best one and give the expression.
```
One call, no tree, no caps, no evaluator. "Several approaches" is whatever crosses the model's mind, nothing prunes a dead branch, and "pick the best" is unverifiable.

**Good (generator prompt, filled in):**
```text
You propose the next step for one partial solution. You do not finish the task.
Task: Combine the numbers 4, 7, 8 and 8 with +, -, * and / to reach exactly 24.
Current partial solution: starts from one unused number, then combines one new number per step.
Step unit: combine the running value with one unused number using one operator.

Propose 3 different next steps. Each must be valid for the step unit and use only the facts given.
Return JSON: {"candidates": [{"step": "...", "uses": ["{{fact_id}}"]}]}.
If no valid next step exists, return {"candidates": [], "reason": "..."}.
Return the JSON only.
```

The evaluator prompt stays as the template above, with `{{scoring_guide}}` filled as "keep a partial expression only if some completion using the remaining numbers can still reach 24; prefer expressions closer to the target". Your code then runs the loop: seed states from each number, expand with the generator (or, for a toy space like this one, with plain arithmetic), prune with the evaluator or a deterministic distance, and stop at a goal or the budget. Section 7 shows that loop in runnable form.

**What changed:**
- The search parameters (candidates per node, depth, budget) became explicit and enforceable.
- Evaluation moved from "pick the best" prose to a repeated judgment tied to a scoring guide.
- Backtracking and pruning live in code, so a dead branch costs one node, not the whole answer.
- The final expression is found by a procedure you can rerun and test, not asserted by a single completion.

## 5. Token and cost impact
Counts use `tools.tokens.approx_tokens` (offline **approx.**, about 4 characters per token). They are not a bill, and no model or price is assumed.

| Piece | Tokens (approx.) |
|---|---:|
| Bad: one-shot search request | 42 |
| Thought generator template | 113 |
| Thought generator prompt, filled in | 152 |
| State evaluator template | 102 |

**Calls grow multiplicatively.** With width `k` and depth `d`, a full expansion makes on the order of `k x d` generator calls and at least `k x d` evaluator calls, each resending its prompt prefix plus the growing partial state. A 3-by-4 configuration is already around 24 model calls where a one-shot prompt makes 1; that is the technique's price and the reason it is not a default.

**Where the real cost comes from.** Each node's prompt repeats the task and the partial state; the evaluator doubles the call count; and a search that misses still spends its whole budget. Latency compounds too: nodes that depend on a parent cannot run in parallel.

Ways to keep it small:
- Enumerate when you can. If the step space is enumerable (as the arithmetic toy is), expand nodes with code and reserve model calls for scoring or generation you cannot enumerate.
- Cap width, depth and a total node budget, and return "no candidate within budget" as a legitimate result.
- Keep the task, scoring guide and prompt scaffolding in a cacheable prefix ([prompt caching](../07-aws/bedrock/02-prompt-caching.md)); the varying part is the partial state.
- Use a smaller model for generation and the stronger one only for final selection ([right-size the model](../06-small-prompts-and-cost/d-model-choice.md)).

**Quality guard.** Before deploying, measure the two failure rates that matter: a search that finds wrong "solutions" (validate every goal node deterministically), and a search that misses within budget (count misses per difficulty level on a [golden set](../09-evaluation-and-safety/03-golden-datasets.md)). Compare against one-shot and self-consistency baselines with the same call budget; if ToT does not beat them at equal spend, drop it.

## 6. Agentic twist
- **Code owns the frontier.** The application stores candidate states, applies the evaluator, prunes, backtracks and enforces the budget. The model proposes and scores; it never learns it is "running" a search.
- **Deterministic checks at every goal.** A goal node is only accepted after a code check (evaluate the expression, validate the configuration against the schema). A model's "this reaches 24" is a claim; your evaluator is the fact.
- **Search is read-only.** Nodes may call read-only tools to gather facts for scoring. Mutating tools stay outside the search; the selected branch's action goes through the normal [human confirmation](../04-agentic-prompt-design/human-confirmation.md) gate with its real arguments.
- **Stop condition.** The search ends on goal, budget exhaustion or an empty frontier, and each ending is reportable. "No candidate within budget" is an honest answer to surface, not a retry loop.
- **Observability.** Log nodes expanded, nodes pruned with reasons, and budget consumed per request; a ToT step that quietly burns its budget is a cost incident ([observability](../11-production/04-observability.md)).
- **Security.** Candidate text comes from the model; scoring text may quote documents or tool results. Treat both as data, and let nothing inside a node alter the scoring guide, the budget or the tool set. See [prompt injection](../09-evaluation-and-safety/04-prompt-injection.md).

## 7. Framework snippets
**Runnable (standard library only, no AWS):** the code side of ToT for the arithmetic toy - a depth-first search with an explicit node budget, memoization on (remaining numbers, value), and a legitimate no-answer outcome. I ran this snippet.

```python
from __future__ import annotations

TARGET = 24


def search(numbers: list[int], node_budget: int) -> tuple[str | None, int]:
    seen: set[tuple[tuple[int, ...], float]] = set()
    nodes = 0
    exhausted = False

    def walk(remaining: tuple[int, ...], expr: str, value: float) -> str | None:
        nonlocal nodes, exhausted
        if exhausted:
            return None
        nodes += 1
        if nodes > node_budget:
            exhausted = True
            return None
        if not remaining:
            return expr if value == TARGET else None
        key = (tuple(sorted(remaining)), value)
        if key in seen:
            return None
        seen.add(key)
        for i, n in enumerate(remaining):
            rest = remaining[:i] + remaining[i + 1 :]
            for op in "+-*/":
                new_value = {"+": value + n, "-": value - n, "*": value * n, "/": value / n}[op]
                found = walk(rest, f"({expr}{op}{n})", new_value)
                if found:
                    return found
        return None

    for i, n in enumerate(numbers):
        found = walk(tuple(numbers[:i] + numbers[i + 1 :]), str(n), float(n))
        if found:
            return found, nodes
    return None, nodes


print("easy:", search([2, 6, 8, 8], node_budget=2000))
print("needs subtraction and multiplication:", search([4, 7, 8, 8], node_budget=2000))
print("same instance, budget of 5 nodes:", search([4, 7, 8, 8], node_budget=5))
```

Output when I ran it:

```text
easy: ('(((2+6)+8)+8)', 4)
needs subtraction and multiplication: ('(((4+7)-8)*8)', 11)
same instance, budget of 5 nodes: (None, 6)
```

The toy expands nodes with arithmetic instead of model calls. To make it a ToT agent, replace the expansion with the generator prompt and the pruning with the evaluator prompt, keep the budget and the memoization, and validate each goal node in code exactly as `value == TARGET` does here.

**Illustrative only, not run in CI:** the two prompts as a LangGraph graph and a Strands loop. Setup, credentials and model IDs are omitted.

```python
# LangGraph: nodes for propose and score; code decides keep/expand/backtrack.
from langgraph.graph import StateGraph, END

graph = StateGraph(dict)
graph.add_node("propose", propose_step)      # calls the thought-generator prompt
graph.add_node("score", score_states)        # calls the state-evaluator prompt
graph.set_entry_point("propose")
graph.add_edge("propose", "score")
graph.add_conditional_edges("score", frontier_router, {"propose": "propose", "goal": "goal", "stop": END})
```

```python
# Strands Agents: one agent proposes, one scores; your loop owns the frontier.
from strands import Agent

generator = Agent(system_prompt=GENERATOR_PROMPT)
evaluator = Agent(system_prompt=EVALUATOR_PROMPT)
```

In both sketches, `frontier_router`, the budget counter and goal validation live in your code, not in the model's judgment. See the [Strands guide](../08-frameworks/strands/guide.md) and [LangGraph guide](../08-frameworks/langgraph/guide.md) for current API details, and verify them against your pinned versions.

## 8. Pitfalls
- **Using ToT as a prompt phrase.** "Explore several approaches" in one completion is not ToT; it is a one-shot answer with extra words.
- **No budget.** Width times depth grows fast; without a node cap a miss can burn unbounded calls before failing anyway.
- **Pruning with an unevaluated evaluator.** A weak scorer discards good branches early and confidently. Test the scorer before trusting the tree.
- **Trusting model-claimed goals.** Accept a goal node only after a deterministic check of the claim.
- **Mutating tools inside the search.** Backtracking does not undo a deployed change. Search is read-only; actions leave the search through approval.
- **Routine tasks.** The paper's own baselines note standard prompting suffices for ordinary generation and classification. Deploying ToT there multiplies cost for nothing.
- **Hidden latency.** Dependent nodes serialize. A user-visible step that quietly runs 24 model calls needs a budget alarm, not a hope.

## 9. Exercise and self-check quiz
**Exercise:** Your agent assigns three jobs to two workers; each job has a fixed cost per worker, and the goal is a total under a limit, or a report that no assignment qualifies. Define the thought unit, write the scoring guide for the evaluator prompt, and state what the code must do when the budget is exhausted. Then name the one deterministic check every goal node must pass before the answer is shown.

<details>
<summary>Suggested solution</summary>

Thought unit: one assignment of a single unassigned job to one worker. The evaluator's guide: keep a partial assignment only if its cost so far plus the cheapest completion of the remaining jobs stays under the limit; otherwise prune. On budget exhaustion, the code stops, reports "no assignment found within budget", and keeps the best partial for diagnosis - it does not retry silently or widen the budget on its own. Every goal node must pass a code-side recomputation of the total from the raw cost table, comparing it against the limit, before the assignment is presented or any schedule change is proposed for approval.

</details>

**Quiz**
1. A ToT run finds a goal node, and the model's evaluation text says it satisfies the constraint. The deterministic validator disagrees. What happens, and what does this tell you about where truth lives?
2. Two designs cost the same per call: width 5, depth 2 versus width 2, depth 5. For finding a short arithmetic expression, which do you try first, and what measurement decides the final choice?
3. The search returns "no candidate within budget" on a hard instance that a one-shot prompt sometimes solves. Should you always widen the budget? What are you trading?

<details>
<summary>Answers</summary>

1. The node is rejected and the search continues or ends as budgetted. Truth lives in the code check; the model's evaluation is advisory scoring that prunes and prioritizes, never verification of a final claim.
2. Try width 5, depth 2 first: the expression is four numbers long, so depth beyond the remaining combination count cannot help, while more candidates per level improve the chance that a viable early branch survives pruning. The final choice comes from measuring solve rate and average nodes at equal budget against a one-shot and a self-consistency baseline.
3. Not always. Widening spends more calls and latency on the whole class of instances, including the ones that keep missing. You are trading cost and response time for a probability of finding a solution; decide per instance class with measured miss rates, and surface the honest no-answer when the budget is the better business choice.

</details>

## 10. Sources
- [Tree of Thoughts: Deliberate Problem Solving with Large Language Models (Yao et al., 2023)](https://arxiv.org/abs/2305.10601) - abstract fetched 2026-12-18 (confirmed: title, authors, the framing of token-level left-to-right limits, thoughts as intermediate steps with exploration, self-evaluation, lookahead and backtracking, the three benchmark tasks, and the reported Game of 24 result of 74% for ToT against 4% for chain-of-thought promptings on the tested model).
- [Chain-of-Thought Prompting Elicits Reasoning in Large Language Models (Wei et al., 2022)](https://arxiv.org/abs/2201.11903) - abstract checked 2026-12-13; cited as the baseline ToT generalizes.
- Library pages [chain of thought](./chain-of-thought.md), [self-consistency](./self-consistency.md), [reflection and self-critique](./reflection-self-critique.md), [plan-and-execute](./plan-and-execute.md) and [error recovery and stopping](../04-agentic-prompt-design/error-recovery-stopping.md) hold the neighboring guidance, including the stop-condition and budget rules this lesson reuses.
- [Anthropic: Effective context engineering for AI agents](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents) - fetched 2026-12-13 (confirmed: context as a finite resource, minimal high-signal context, compaction and sub-agents; other claims on the page not individually re-checked).

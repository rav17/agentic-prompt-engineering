# Zero-shot, one-shot and few-shot: how many examples to send

## 1. Why it matters for agents

**In one sentence:** start with no examples, add one targeted example only for a measured failure, and keep it only if the golden-set pass rate rises enough to pay for tokens that are re-sent on every call.

The number of worked examples in a prompt is one of the few prompt decisions with a cost you can calculate in advance. Every example is re-sent on every model call. An agent that makes four calls per task sends each example four times. Examples can also fix a real accuracy problem that no amount of instruction wording solves. This lesson shows how to decide with numbers instead of habit.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Worked examples in the prompt show the format or a boundary decision |
| Inputs | Instructions, allowed labels and a golden set with failures grouped by kind |
| Output | A classification or answer that follows the examples' decision pattern |
| Use when | A golden set shows a repeated failure that instructions or a schema did not fix |
| Skip when | A schema enforces the format, or the categories explain themselves |
| Cost shape | Examples ride on every call, so price the extra tokens per extra correct case |

**Zero-shot** means the prompt has instructions and the new input, but no worked examples. **One-shot** adds one example. **Few-shot** adds several (usually two to eight). The example shows the model the format and the decision you want; the instruction says it in words.

| Variant | Best for | Weak at |
|---|---|---|
| Zero-shot | Clear tasks with well-named categories, structured output enforced by a schema | Boundary cases the instruction does not describe |
| One-shot | Showing an exact output format once | Teaching a decision: one example can be over-copied |
| Few-shot | Boundary cases, unusual labels, tool-choice patterns | Token cost; the model may copy surface details of the examples |

**Use more examples when** a golden set shows the model repeatedly failing the same kind of case, and better instructions or a schema did not fix it.

**Use fewer examples when** structured output (a schema or `response_format`) already enforces the format, the categories are self-explanatory, or the prompt is re-sent many times per task.

How to choose, in order:

1. Start zero-shot with a clear instruction and, where possible, a schema for the output.
2. Run a golden set. Group the failures by kind.
3. Add one example that targets the commonest failure kind, not a random easy case.
4. Re-run the golden set. Keep the example only if the pass rate rises.
5. Compute the extra prompt tokens per extra correct case, then multiply by your call volume.

The runnable example [`examples/m03_shot_count`](../../examples/m03_shot_count/README.md) applies this to the workforce desk classifier. On its scripted replies, the prompt grows from 43 to 75 to 145 approximate tokens as you go from zero to one to four examples, and the extra cost is about 32 to 35 prompt tokens per additional correct case. Those pass rates are scripted to show the method; measure your own model before you rely on them.

## 3. Template

**Zero-shot** (start here):

```text
{{task_instruction}}
Categories: {{allowed_labels}}.
Return only JSON: {"{{output_field}}": "<one label>"}

Message: {{new_input}}
```

**Targeted few-shot** (add only examples that cover a measured failure):

```text
{{task_instruction}}
Categories: {{allowed_labels}}.
Return only JSON: {"{{output_field}}": "<one label>"}

Examples:
Message: {{boundary_case_example}}
Answer: {"{{output_field}}": "{{boundary_case_label}}"}
Message: {{contrasting_example}}
Answer: {"{{output_field}}": "{{contrasting_label}}"}

Message: {{new_input}}
```

**Where this template sits in the full request:** both blocks are prompt text. In an agent they sit in the stable part of the system prompt when they matter on every turn, in a tool description when they show one tool's arguments, or in a separate classifier call that runs once per task. The new input always comes last, after the examples.

## 4. Bad → good

**Bad:** four easy examples copied from documentation, one per category.

```text
Examples:
Message: Send welders to Houston.        Answer: mobilization
Message: Status of REQ-1001?             Answer: status_query
Message: Something went wrong.           Answer: exception
Message: Tell me a joke.                 Answer: out_of_scope
```

The model already gets these right zero-shot. The examples add tokens on every call and teach nothing about the cases it actually gets wrong.

**Good:** one targeted pair that contrasts the confusing boundary.

```text
Examples:
Message: Where are we with REQ-1002?
Answer: {"category": "status_query"}
Message: The flight for REQ-1001 was cancelled and the crew is stuck.
Answer: {"category": "exception"}
```

Both messages mention a request ID. The pair shows that the ID alone does not decide the category; what happened to the request does. That is the mistake the golden set exposed.

## 5. Token and cost impact

Extra input per task ≈ (tokens per example × number of examples) × model calls per task.

In the example, four examples add about 102 approximate tokens to a 43-token prompt. In a four-call agent loop that is about 408 extra input tokens per task. Use `python -m tools.cost_model` with your model and volume to turn that into a monthly figure. Two ways to reduce it without losing the examples:

* Put examples in the stable prefix of the system prompt, so prompt caching can serve them on later calls (see [prompt caching](../07-aws/bedrock/02-prompt-caching.md)).
* Classify in a separate, single small-model call, so examples are sent once per task instead of once per loop iteration.

## 6. Agentic twist

In an agent, examples can live in three places, with different costs:

| Place | Sent | Use for |
|---|---|---|
| System prompt | Every call | Behaviour that matters on every turn |
| Tool description | Every call that offers the tool | How to fill one tool's arguments |
| A separate classifier or router call | Once per task | Decisions made only at the start |

The router pattern in [`examples/m03_patterns`](../../examples/m03_patterns/README.md) uses the third option: examples for classification never enter the main agent's context.

## 7. Framework snippets

Strands, illustrative:

```python
from strands import Agent

agent = Agent(model=model, system_prompt=build_prompt(shots=1), callback_handler=None)
```

LangChain / LangGraph, illustrative:

```python
from langchain.agents import create_agent

agent = create_agent(model, tools=[], system_prompt=build_prompt(shots=1))
```

`build_prompt` is the helper from `examples/m03_shot_count/shot_count.py`. Neither framework changes the cost rule: examples in the system prompt are sent on every model call the agent makes.

## 8. Pitfalls

* **Easy examples.** They cost tokens and fix nothing. Pick examples from your failure list.
* **Unbalanced examples.** Three "mobilization" examples and one of everything else tilt the model towards "mobilization".
* **Copied surface details.** If every example mentions Houston, the model may treat Houston as a signal. Vary irrelevant details.
* **No re-measurement.** An example that helped one model version may not help the next. Keep it in the golden-set regression run.
* **Examples instead of a schema.** If the problem is output format, a schema or `response_format` fixes it more reliably and with fewer tokens.

## 9. Exercise and self-check quiz

**Exercise:** In `examples/m03_shot_count/shot_count.py`, change the `few-shot` variant to use only the two examples that contrast `status_query` and `exception`. Script replies in which it passes five of six cases. Run the script and report the prompt tokens, pass rate and extra tokens per extra pass compared with one-shot. Would you ship it?

<details>
<summary>Suggested solution</summary>

Set `VARIANTS["few-shot"]` to use the second and third examples (for instance by reordering `EXAMPLES` so those two come first and using `shots=2`). The prompt drops to roughly the one-shot size plus one example. With five of six passes, it gains one correct case over one-shot for about 30 to 35 extra tokens. Ship it only if a live run on your model confirms the gain, and if the monthly cost of those tokens is below the cost of the misclassifications it prevents.

</details>

**Quiz**

1. Your zero-shot classifier passes 19 of 20 golden cases. A teammate wants to add six examples "to be safe". What do you ask for before agreeing?
2. Adding four examples raised the pass rate from 0.80 to 0.82 and the agent makes five calls per task. Is that a good trade?
3. The output format is wrong in 30% of cases. Should you add examples?

<details>
<summary>Answers</summary>

1. Evidence: which failing case the examples target, and a re-run showing the pass rate improves. With 19 of 20 passing, six examples can only fix one case, and they will be re-sent on every call.
2. Probably not. The gain is within the noise of a small golden set, and the examples are paid five times per task. Enlarge the golden set to confirm the gain, or move classification to a single call so the examples are sent once.
3. Try a schema first (structured output, or `response_format`). It enforces the format in code. Add one format example only if the schema is not available for your model.

</details>

## 10. Sources

- Concept adapted from the course few-shot patterns in `learning materials/` (Coursera, Dr. Jules White). Examples and wording here are original.
- [Language Models are Few-Shot Learners (Brown et al., 2020)](https://arxiv.org/abs/2005.14165) - the original zero-, one- and few-shot evaluation setting.
- [Anthropic: Prompting best practices](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices) - guidance on using examples and keeping them varied.
- Related lessons: [few-shot examples for tool use](./few-shot-tool-use.md), [routing](./routing.md), [structured output in agents](../04-agentic-prompt-design/structured-output-agents.md).

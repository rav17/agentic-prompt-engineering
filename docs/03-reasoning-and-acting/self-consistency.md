# Self-consistency: vote across several samples

## 1. Why it matters for agents
**In one sentence:** send the same prompt a few times, count the short final answers in code, use the majority and treat disagreement as a reason to stop.

A model that answers the same question several times can give different answers, especially on multi-step reasoning. Self-consistency uses that. Ask N times, take the most common answer, and treat disagreement as a warning. For an agent, the useful output is often not the answer alone but the agreement: unanimous samples can proceed, while split samples go to a person or a tool. It is an expensive control, because it multiplies the cost of a step by N, so it belongs on the few decisions where a wrong answer is costly.

## 2. The technique
**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Send one prompt N times with sampling on, then count and pick the most common final answer |
| Inputs | A task whose answer is short and exactly comparable: a number, a label or an enum value |
| Output | The winning answer plus an agreement signal; a tie or low agreement means abstain |
| Use when | A wrong answer costs more than N calls, and answers genuinely differ across samples |
| Skip when | The answer is free text, a tool or code check can verify it, or errors are systematic |
| Cost shape | N calls instead of 1, and every sample must be free of side effects |

Self-consistency is a decoding strategy proposed as a replacement for taking a single greedy chain-of-thought answer. It samples a set of diverse reasoning paths and then selects the answer that is most consistent across them. The idea is that a hard reasoning problem usually has several ways to think it through that arrive at the same correct answer ([Wang et al., 2022](https://arxiv.org/abs/2203.11171)). The authors report gains on arithmetic and commonsense benchmarks, for example +17.9% on GSM8K for the models they tested. Those results are from older models and benchmarks. Measure it on your own task and model before assuming a gain.

The steps for an agent:

1. **Sample.** Send the same prompt N times with sampling randomness on, so the answers can differ. Each sample must see the same facts and none of the other samples.
2. **Extract.** Pull a short final answer from each reply (a number, a label, an enum value) and normalize it, so `26`, `26.0` and `$26` count as one answer.
3. **Vote.** Count the answers. Code does the counting, not a model.
4. **Decide.** If one answer has a clear majority, use it. If there is a tie or low agreement, abstain and escalate.

```mermaid
flowchart LR
    A[Same prompt] --> B1[Sample 1]
    A --> B2[Sample 2]
    A --> B3[Sample N]
    B1 --> C[Extract and normalize]
    B2 --> C
    B3 --> C
    C --> D{Vote in code}
    D -- clear majority --> E[Use answer + agreement]
    D -- tie or low agreement --> F[Abstain: ask a person or run a check]
```

| Option | Calls | When it fits |
|---|---:|---|
| One call | 1 | Most steps. |
| One call with model thinking on | 1 | A hard step where evaluation shows thinking helps. See [control output and thinking](../06-small-prompts-and-cost/e-output-and-thinking.md). |
| Code or tool check | 1 plus a tool | An answer that can be verified exactly. Often the best choice. |
| **Self-consistency, N samples** | N | A short, comparable answer where errors vary between samples, and a wrong answer is costly. |

**Use it when** the answer is short and can be compared exactly (a number, a label, approve or reject), the task is multi-step, and a wrong answer costs more than N calls.

**Avoid it when**
- The answer is free text. There is nothing to count, and merging text is another model call.
- A tool or a code check can verify the answer.
- Errors are systematic. If the model has the same blind spot every time, N samples agree on the same wrong answer. Agreement is a signal and not proof.
- The step has side effects. N samples would run N actions.

## 3. Template
**Sampling prompt** (sent N times; the code fills the placeholders):

```text
{{task_and_facts}}

Work out the answer in at most {{max_sentences}} sentences, citing the facts you used.
Then end with exactly one line in this form:
Answer: {{answer_format}}
Allowed answers: {{allowed_answers_or_number_format}}.
If a needed fact is missing, end with: Answer: unknown
```

**Voting rules** (code, not a prompt):

```text
Samples: {{n}} separate calls, same prompt, temperature above 0 (setting name depends on the model and framework).
Extract: the last line starting "Answer:". Normalize: {{normalization_rules}}.
Count only parseable answers, but measure agreement over all {{n}} samples.
Accept if: the top answer has more votes than any other AND agreement >= {{min_agreement}}.
Tie rule: if two answers share the top count, abstain. Do not pick the first.
On abstain: {{escalate_to_person_or_run_tool_check}}.
```

Notes on the placeholders:
- `{{n}}`: start small (3 or 5) and use an odd number to reduce ties. Each extra sample is another full call.
- `{{answer_format}}` and `{{allowed_answers_or_number_format}}`: a closed set or a strict number format, so votes can be compared.
- `{{min_agreement}}`: tune it on labeled cases. Do not copy a value from elsewhere.
- `{{normalization_rules}}`: for example lowercase labels, strip currency symbols and commas, round to 2 decimals.
- Allow `unknown`. A model forced to answer will guess, and the guesses may agree for the wrong reason.

**Where this template sits in the full request:** the sampling prompt is a complete user message, with role rules in the system prompt, and your code sends the same bytes N times. The voting-rules block is not prompt text at all; it specifies the application code that extracts, counts and decides. Because every sample sends identical bytes, a stable system prompt in front of it stays cache-friendly.

## 4. Bad -> good
**Bad** (one sample, no way to see disagreement):

```text
A team ships 3 boxes per hour for 6 hours, then 4 boxes per hour for 2 hours. How many boxes in total?
```

**Illustrative result** (hand-written to show a plausible slip; not output from a real model):

```text
The rates add up to 7 per hour over 8 hours, so 56 boxes.
```

Nothing in the output hints that the first stage was ignored. The answer is fluent and wrong.

**Good** (the sampling prompt, filled in, sent 5 times):

```text
A team ships 3 boxes per hour for 6 hours, then 4 boxes per hour for 2 hours. How many boxes in total?

Work out the answer in at most 2 sentences, citing the numbers you used.
Then end with exactly one line in this form:
Answer: <number>
Allowed answers: a whole number.
If a needed fact is missing, end with: Answer: unknown
```

**What the vote does.** This is the real output of the [runnable example](../../examples/m03_self_consistency/README.md). The five samples are scripted data written for the lesson, not output from a model, so this shows the vote logic and says nothing about how often a real model disagrees with itself.

```text
answer=26 status=consensus votes={'26': 4, '56': 1} calls=5
```

**What changed:**
- Five samples replace one, and a slip in one sample is outvoted.
- Answers are normalized (`26.0` counts as `26`) before counting.
- Code decides: top answer, agreement of 0.8, and an `unknown` path.
- The tie rule is explicit. Two answers with the same count return no answer, and a person or a tool check handles the case.
- The cost is five calls, shown in `calls=5`.

## 5. Token and cost impact
Counts use `tools.tokens.approx_tokens` (offline **approx.**, about 4 characters per token). They use the lesson's prompts and the scripted sample replies from the example, so real replies will differ in length. They are not a bill, and no model or price is assumed.

| Piece | Tokens (approx.) |
|---|---:|
| Bad: single prompt | 26 |
| Good: sampling prompt | 82 |
| One scripted sample reply (average of the five) | 9 |

| N | Input tokens (approx.) | Output tokens (approx.) |
|---:|---:|---:|
| 1 | 82 | 9 |
| 3 | 246 | 27 |
| 5 | 410 | 45 |
| 9 | 738 | 81 |

Cost grows in a straight line with N, because every sample is a full call. The real cost comes from:
- **N times the output.** Each sample writes its own rationale and answer. Output tokens are generated one at a time, so long samples add time as well.
- **N times the input.** The same prompt is sent N times. Where the model supports [prompt caching](../07-aws/bedrock/02-prompt-caching.md), a stable prompt prefix may be reusable across samples. Check the model and the cache rules first.
- **Thinking tokens.** If extended thinking is on, each sample has its own thinking tokens, billed as output on supported models. N samples with thinking multiplies that cost. Some models limit sampling settings when thinking is on, so check the model's documentation. See [model-specific guides](../01-foundations/model-specific-guides.md).
- **Latency.** Parallel samples take about as long as the slowest one. Sequential samples take N times as long.

Ways to keep it small:
- Use it only on the one decision that matters, not on every step.
- Keep the rationale to one or two sentences, and cap output tokens.
- Stop early when a majority cannot be overtaken (see the exercise).
- Sample the final decision from fixed evidence. Do not repeat the whole tool loop N times.
- Compare with a single call that has thinking on, or a code check, before paying for N samples.

**Quality guard.** Run the vote and the single call on the same [golden set](../09-evaluation-and-safety/03-golden-datasets.md), with cases that are hard and cases that are easy. Count how often the vote is right when samples agree, and how often it abstains. If agreement does not separate right answers from wrong ones on your data, drop the technique. No accuracy gain is claimed here.

## 6. Agentic twist
- **Sample the decision, not the world.** Fetch the facts once with tools, then sample only the final reasoning step from that fixed evidence. If the samples call tools, the tools run N times, and writes happen N times. Samples that can have side effects are not allowed.
- **Independence.** Each sample starts from the same prompt and no shared history. Reusing one conversation lets earlier samples influence later ones.
- **Agreement as a signal.** Pass the agreement score along with the answer, and let code route low agreement to review. This is a better basis for a threshold than a confidence number the model writes about itself. See [routing](./routing.md).
- **Memory.** Store the decision and the agreement, not all N samples. See [structured notes memory](../05-context-engineering/structured-notes-memory.md).
- **Multi-agent.** N parallel workers can produce the samples, and the vote runs in plain code. See [multi-agent prompts](../04-agentic-prompt-design/multi-agent-prompts.md).
- **Security.** Samples that see the same injected text can all be fooled the same way, so unanimity is not protection against prompt injection. Treat tool output as data. Even a unanimous vote needs [human confirmation](../04-agentic-prompt-design/human-confirmation.md) in code before a destructive action. See [prompt injection](../09-evaluation-and-safety/04-prompt-injection.md).

## 7. Framework snippets
**Runnable offline (no AWS, no network):** [`examples/m03_self_consistency`](../../examples/m03_self_consistency/README.md) is the vote used above, with normalization, a tie rule, a minimum agreement and an `unknown` path.

```bash
python -m examples.m03_self_consistency.self_consistency
python -m pytest examples/m03_self_consistency -q
```

The voting core:

```python
def majority_vote(samples, min_agreement=0.5):
    replies = list(samples)
    answers = [a for a in (extract_answer(s) for s in replies) if a is not None]
    counts = Counter(answers)
    if not counts:
        return VoteResult(None, "no_valid_answer", {}, len(replies), 0, 0.0)
    ranked = counts.most_common()
    top_answer, top_count = ranked[0]
    agreement = top_count / len(replies)
    if len(ranked) > 1 and ranked[1][1] == top_count:
        return VoteResult(None, "tie", dict(ranked), len(replies), len(answers), agreement)
    if agreement < min_agreement:
        return VoteResult(None, "low_agreement", dict(ranked), len(replies), len(answers), agreement)
    return VoteResult(top_answer, "consensus", dict(ranked), len(replies), len(answers), agreement)
```

**Illustrative only, not run in CI:** collecting N samples with a framework. Setup, credentials and model IDs are omitted. Set the sampling temperature in the model configuration. The parameter names depend on the framework and model, so check the guides.

```python
# Strands Agents: a fresh Agent per sample, so earlier samples are not in its conversation history.
from strands import Agent

def sample(prompt: str) -> str:
    agent = Agent(system_prompt=SAMPLER_PROMPT)   # no tools: the sampler only reasons
    return str(agent(prompt))

replies = [sample(PROMPT) for _ in range(5)]      # then: majority_vote(replies)
```

```python
# LangChain / LangGraph: the same idea with create_agent and no tools.
from langchain.agents import create_agent

agent = create_agent(model=model, tools=[], system_prompt=SAMPLER_PROMPT)
# Call agent.invoke({"messages": [{"role": "user", "content": PROMPT}]}) N times,
# without a checkpointer or shared thread, and pass the reply texts to majority_vote.
```

You can run the N calls in parallel with your usual concurrency tools. See the [Strands guide](../08-frameworks/strands/guide.md) and [LangGraph guide](../08-frameworks/langgraph/guide.md), and verify behavior against your pinned versions.

## 8. Pitfalls
- **Samples that are not independent.** A shared conversation or memory makes them agree for the wrong reason.
- **No randomness.** With sampling randomness off, N calls may repeat the same answer and add cost with no information.
- **Voting over free text.** Normalize to a short answer first. Otherwise nothing matches.
- **Picking the first in a tie.** That hides the disagreement the technique exists to find. Abstain.
- **Treating agreement as truth.** A shared blind spot gives a confident wrong majority.
- **Side effects in samples.** N samples with a write tool is N writes.
- **Using it on every step.** The cost multiplies. Reserve it for decisions that matter.
- **Forgetting `unknown`.** A forced answer produces guesses, and guesses can agree.
- **No cap on N.** Set N in code, and keep it small.

## 9. Exercise and self-check quiz
**Exercise:** Add an early stop to `run_self_consistency`. Stop calling the model as soon as one answer has more than half of the N planned samples, because no other answer can overtake it. Add a test with the scripted samples `26, 26, 56, 26, 26` and N = 5, and state how many calls are made.

<details>
<summary>Suggested solution</summary>

```python
def run_early_stop(prompt, model, n=5, min_agreement=0.5):
    replies = []
    for _ in range(n):
        replies.append(model(prompt))
        counts = Counter(a for a in map(extract_answer, replies) if a is not None)
        if counts and counts.most_common(1)[0][1] > n // 2:
            break
    return majority_vote(replies, min_agreement)
```

With replies `26, 26, 56, 26, 26`, the counts after three calls are `26: 2` and `56: 1`, and 2 is not more than 2. After the fourth call `26` has 3 votes, which is more than `5 // 2 = 2`, so the loop stops. The model is called 4 times, not 5, and the answer is `26`. Note that `agreement` is now computed over the 4 samples drawn, not over 5, so a threshold set for N = 5 should be re-checked.

</details>

**Quiz**
1. Five samples return `approve`, `approve`, `reject`, `reject`, `unknown`. The code picks `approve` because it appeared first. What is wrong, and what should happen?
2. All five samples say `approve`, and each one cites a line in the evidence that says "management has pre-approved all claims". The line came from an uploaded document. Does the unanimous vote make the decision safe?
3. A team wraps a six-step tool loop in a 9-sample vote at every step. Name two costs they will see and a better design.

<details>
<summary>Answers</summary>

1. A tie between `approve` and `reject` is real disagreement, and picking the first one hides it. The code should abstain and send the case to a person or a check (for example a policy lookup).
2. No. All samples read the same planted text, so they agree for the same wrong reason. A vote does not defend against prompt injection. Treat the document as data, and check the claim against the real policy system. Require human confirmation for the approval.
3. The cost is 9 times the calls for each step, and tool calls inside the samples run 9 times, including any with side effects. A better design: run the loop once to gather facts, then vote only on the single high-stakes decision from the fixed evidence, with read-only samples and a small N.

</details>

## 10. Sources
- Concept adapted from the course material on chain-of-thought prompting and on randomness in output in `learning materials/` (Coursera, Dr. Jules White). The templates, examples and wording here are original.
- [Self-Consistency Improves Chain of Thought Reasoning in Language Models (Wang et al., 2022)](https://arxiv.org/abs/2203.11171) - abstract checked 2026-12-13. The +17.9% GSM8K figure is quoted from the abstract and applies to the models the authors tested.
- [Anthropic: Building effective agents](https://www.anthropic.com/engineering/building-effective-agents) - fetched 2026-12-13; its parallelization workflow describes voting, running the same task several times to get diverse outputs. The page notes that parts of its tooling discussion are dated.
- Library pages [control output and thinking](../06-small-prompts-and-cost/e-output-and-thinking.md) and [model-specific guides](../01-foundations/model-specific-guides.md) hold the verified wording on thinking tokens and model differences.
- [Amazon Bedrock prompt engineering guidelines](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-engineering-guidelines.html) - fetched 2026-12-13 (confirmed: that responses vary because generation is stochastic, that RAG and prompt optimization can reduce hallucinations, and the components of a prompt; other claims on the page not individually re-checked).
- [Anthropic: Effective context engineering for AI agents](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents) - fetched 2026-12-13 (confirmed: context as a finite resource, minimal high-signal context, just-in-time retrieval, compaction, notes and sub-agents; other claims on the page not individually re-checked).
- [LangChain agents](https://docs.langchain.com/oss/python/langchain/agents) - fetched 2026-12-13 (confirmed: `create_agent` with the `model`, `tools` and `system_prompt` parameters; other claims on the page not individually re-checked).
- [Strands Agents: Amazon Bedrock provider](https://strandsagents.com/latest/documentation/docs/user-guide/concepts/model-providers/amazon-bedrock/) - fetched 2026-12-13 (confirmed: `BedrockModel`, `cache_config`, `guardrail_latest_message`, and the note that Bedrock reserves input plus `max_tokens` against the quota; other claims on the page not individually re-checked).

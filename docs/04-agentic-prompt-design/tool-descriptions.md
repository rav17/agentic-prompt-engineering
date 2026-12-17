# Writing tool descriptions

## 1. Why it matters for agents

**In one sentence:** describe each tool as you would hand it to a new teammate, with its purpose, when and when not to use it, its effect, argument formats, return size and errors, and give each tool one job.

The model never sees your tool code. It sees a name, a description and an argument schema, and nothing else. From those it decides whether to call a tool, which one, and with what arguments. A vague description produces wrong calls, repeated calls and calls to the wrong tool. Anthropic's engineering team reports that small refinements to tool descriptions can change results a lot, so this text deserves the same care as the system prompt. It is also sent on every model call, so it has a cost.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | A name, purpose, use-when and do-not-use-when, effect, arguments, returns and errors for each tool |
| Inputs | The tool boundary, the formats it expects and the neighbors it could be confused with |
| Output | Correct tool choice and well-formed arguments |
| Use when | A tool has side effects, a similar neighbor or a formatted identifier |
| Skip when | The tool is one obvious read with one argument; one line is enough |
| Cost shape | Sent on every call, so remove a tool before trimming its description |

Write each description as if explaining the tool to a new teammate who cannot see the code. Make explicit what you would otherwise assume: formats, units, which identifier to use, and what the tool does not do.

**What a good description contains**

| Part | Question it answers | Example |
|---|---|---|
| Name | What object and what action? | `orders_cancel`, not `update` |
| Purpose | What does it do in one sentence? | "Cancel one order that has not shipped." |
| Use when / do not use when | How do I choose between this and its neighbor? | "No order ID yet? Use `orders_find`." |
| Effect | Does it read or change data? Can it be undone? | "Changes data. Cannot be undone." |
| Arguments | What exactly goes in each? | `order_id` (string, like `A-1042`) |
| Returns | What comes back, how big, how do I get more? | "Up to 5 rows and a `next_cursor`." |

Design guidance from Anthropic's [Writing effective tools for agents](https://www.anthropic.com/research/writing-tools-for-agents), paraphrased:
- **Fewer, higher-impact tools.** A tool for each API endpoint is a common mistake. Prefer a tool that matches a task, such as searching for a contact, over one that lists everything and makes the model read it all.
- **Distinct purposes and clear names.** Overlapping tools distract the agent. Group related tools under a shared prefix (`orders_find`, `orders_get`). Which prefix style works best varies by model, so test it.
- **Unambiguous parameter names.** Use `customer_email`, not `user`.
- **Return meaningful, readable fields.** Names and statuses help the model more than internal IDs and technical fields.
- **Let the tool shorten its own output.** Pagination, filters and sensible defaults keep results small. See [tool results, pagination and errors](./tool-results-pagination-errors.md).

**Use this** whenever a tool has side effects, has a neighbor with a similar purpose, or takes an identifier in a specific format.
**Skip heavy description writing when** the tool is one obvious read with one argument. A one-line description is enough, and extra text is paid for on every call.

A test for the boundary: if a person reading two descriptions cannot tell which tool to use for a request, the model cannot either. Fix the tool boundary first, then the wording.

## 3. Template
```text
Name: {{namespace}}_{{verb}}_{{object}}

{{one_sentence_purpose}}.
Use when: {{situation}}. Do not use when: {{situation}}; use {{other_tool}} instead.
Effect: {{read-only | changes data: what changes | cannot be undone}}. {{confirmation_rule}}
Arguments:
- {{arg_name}} ({{type}}, {{required|optional}}): {{meaning, format, one example}}.
- {{arg_name}} ({{type}}, {{required|optional}}): {{meaning, allowed values, default}}.
Returns: {{fields, maximum size}}. {{how_to_get_more_or_narrow}}
Errors: {{common_error_and_how_to_fix}}
```

Notes on the placeholders:
- `{{namespace}}_{{verb}}_{{object}}`: pick one scheme for the whole tool set and keep it. The verb should say whether the tool reads (`find`, `get`) or changes (`cancel`, `send`).
- `{{confirmation_rule}}`: write what the model should do when the application blocks the call, for example "If the result says the call needs confirmation, tell the user and stop." Also enforce it in code. See [human confirmation](./human-confirmation.md).
- `{{how_to_get_more_or_narrow}}`: name the cursor or filter argument.
- Drop any line that has nothing useful to say. An empty "Errors:" line costs tokens and teaches nothing.

**Where this template sits in the full request:** each filled-in description belongs in the tool configuration of the request (the tool spec description and its input schema), not in the system prompt, and it is sent with every call that offers the tool. Keep descriptions static and free of user data so they stay in the cacheable prefix, and put a rule that spans several tools in the system prompt once.

## 4. Bad -> good
**Bad (three tools):**
```text
search(q): Searches.
get(id): Gets a thing.
update(id, data): Updates a record.
```

**Good (the same job, as three tools with distinct purposes):**
```text
orders_find
Find a customer's orders when you do not have an order ID. Returns up to 5 rows as
"order_id | placed_on | status", newest first, and a next_cursor if there are more.
Use when: you have only an email or a date. Do not use when: you have an order ID; use orders_get.
Effect: read-only.
Arguments:
- customer_email (string, required): the customer's email, for example dana@example.com.
- placed_after (string, optional): date as YYYY-MM-DD.
- cursor (string, optional): next_cursor from the previous call, passed back unchanged.

orders_get
Read one order. Returns status, items, delivery date and carrier tracking text.
Use when: you have an order ID such as A-1042. Do not use when: you only have an email; use orders_find.
Effect: read-only.
Arguments:
- order_id (string, required): letter, hyphen, four digits, for example A-1042.
Errors: "error: no order ..." means the ID is wrong. Ask the user to confirm it.

orders_cancel
Cancel one order that has not shipped. Returns "cancelled" or the reason it could not be cancelled.
Use when: the user has asked to cancel and orders_get shows status "processing".
Effect: changes data and cannot be undone. The application asks the user to confirm first.
If the result says confirmation is needed, tell the user it is waiting and stop. Do not retry.
Arguments:
- order_id (string, required): letter, hyphen, four digits, for example A-1042.
```

**Illustrative result** (hand-written to show the shape; not output from a real model). The user writes: "Please cancel the order I placed yesterday. I'm dana@example.com."

| | With the bad set | With the good set |
|---|---|---|
| Likely first call | Unclear. `search`, `get` or `update` all look possible. | `orders_find(customer_email="dana@example.com", placed_after="...")` |
| Next call | May call `update` with a guessed `id` and `data`. | `orders_get(order_id=...)` to confirm the status is `processing`. |
| Risky call | `update` runs with no stated effect or confirmation rule. | `orders_cancel` returns a "needs confirmation" result and the agent tells the user it is waiting. |

**What changed:**
- Each tool has one job, and each description says which neighbor to use instead.
- Argument names say what they hold (`customer_email`, `order_id`) and show a format.
- The one tool that changes data says so, says it cannot be undone, and says what to do when the application blocks it.
- Return size and the way to get more are stated, so the model does not expect a full table.

## 5. Token and cost impact
Counts use `tools.tokens.approx_tokens` (offline **approx.**, about 4 characters per token) on the description text above. A real request also sends a JSON schema for each tool, so real counts are higher. Nothing here is a bill and no model or price is assumed.

| Tool set | Tokens per call (approx.) |
|---|---:|
| Bad: 3 one-line tools | 20 |
| Good: 3 full descriptions | 350 |

**Tool definitions are sent on every model call.** For a task that takes 6 model calls:

| Tool set | Per call | 6 calls |
|---|---:|---:|
| Bad | 20 | 120 |
| Good | 350 | 2,100 |

The good set adds about 1,980 input tokens over the run (approx.). That is the price of fewer wrong calls. One wrong call with a verbose result can cost more than the extra description text, because the result is re-sent on every later call. See [tool results](./tool-results-pagination-errors.md).

Ways to keep descriptions small:
- Remove a tool before trimming its description. A tool the agent never needs costs tokens on every call.
- Keep long guidance in the system prompt only if it applies to several tools. Do not say it twice.
- Move rarely used tools to a specialist agent. See [multi-agent prompts](./multi-agent-prompts.md).
- Stable tool definitions at the start of the request are what [prompt caching](../07-aws/bedrock/02-prompt-caching.md) can reuse.

**Quality guard.** Do not shorten a description until you have test tasks that check tool choice and arguments, including a case that tempts the wrong neighbor. Compare tool-call traces before and after. See [golden datasets](../09-evaluation-and-safety/03-golden-datasets.md).

## 6. Agentic twist
- **Tool loop.** Descriptions are read again on every iteration, so the agent's choice at step 4 is steered by the same text as at step 1. If a tool's result style changes (for example, adds a `next_cursor`), update the description in the same change. See [the ReAct tool loop](../03-reasoning-and-acting/react-tool-loop.md).
- **Memory.** A description should not contain facts about a user or a session. Keep it static, so it stays cacheable and does not leak data between users.
- **Multi-agent.** Give each agent only the tools for its job. A specialist with 3 well-described tools usually has an easier choice than a generalist with 30. See [multi-agent prompts](./multi-agent-prompts.md).
- **Security.** A description is a claim, not a guarantee. If it says "read-only", the code must be read-only, and the credentials behind it must not be able to write. Treat descriptions from third-party tool servers as text you did not write, and review them before use. Tool output is data, not instructions. See [guardrails and least privilege](../09-evaluation-and-safety/06-guardrails-and-least-privilege.md). Anthropic also notes that MCP tool annotations can disclose which tools make destructive changes.

## 7. Framework snippets
**Runnable (plain Python, no AWS):** a small lint that checks tool descriptions against the template before you ship them. It catches missing effect statements, one-word argument names and a missing "Use when".

```python
import re

GENERIC_ARGS = {"id", "q", "data", "name", "value", "input", "user"}


def lint(description: str, args: list[str]) -> list[str]:
    problems = []
    if len(description.split()) < 12:
        problems.append("description is too short to separate this tool from its neighbors")
    if not re.search(r"read-only|changes data", description, re.I):
        problems.append("state whether the tool is read-only or changes data")
    if "use when" not in description.lower():
        problems.append("add a 'Use when' line")
    problems += [f"rename generic argument '{a}'" for a in args if a in GENERIC_ARGS]
    return problems


print(lint("Searches.", ["q"]))
print(lint(
    "Cancel one order that has not shipped. Use when the user asked to cancel. "
    "Effect: changes data and cannot be undone.", ["order_id"]))
```

I ran this snippet. The first call printed four problems (too short, no effect statement, no "Use when", generic argument `q`). The second printed `[]`.

**Illustrative only, not run in CI:** the same description in a framework. In Strands the `@tool` docstring becomes the model-facing description. In LangChain, define the tool with its tool decorator and check the current docs for how the description is taken. Setup, model configuration and function bodies are omitted.

```python
# Strands Agents
from strands import Agent, tool

@tool
def orders_get(order_id: str) -> str:
    """Read one order. Returns status, items, delivery date and tracking text.

    Use when you have an order ID such as A-1042. Read-only.

    Args:
        order_id: Letter, hyphen, four digits, for example A-1042.
    """
    ...

agent = Agent(system_prompt="You answer order questions. Use tools; do not guess.", tools=[orders_get])
```

```python
# LangChain / LangGraph
from langchain.agents import create_agent

# orders_get here is the same function defined as a LangChain tool.\nagent = create_agent(model=model, tools=[orders_get], system_prompt="You answer order questions.")
```

See the [Strands guide](../08-frameworks/strands/guide.md) and [LangGraph guide](../08-frameworks/langgraph/guide.md) for current tool-definition details, and verify them against your pinned versions.

## 8. Pitfalls
- **One tool per API endpoint.** This often produces many overlapping tools. Design around tasks.
- **A tool that returns everything.** The model reads it all, and the result is re-sent on every later call.
- **Generic argument names** (`id`, `q`, `data`). The model has to guess what they hold.
- **Cryptic identifiers in results.** Return a name and a status next to the ID so the model can reason about it.
- **Hidden side effects.** A tool named `get_report` that also sends an email is a trap. Name and describe what it does.
- **A description that contradicts the code.** "Read-only" on a tool that can write is a safety bug, not a typo.
- **Changing names without rerunning tests.** Tool names appear in the system prompt, examples and traces. Keep them consistent.
- **Copying one model's tuned descriptions to another.** Behavior varies by model and release. Test the exact deployment.
- **Prompt text is not access control.** Enforce permissions and confirmation in the tool.

## 9. Exercise and self-check quiz
**Exercise:** This tool description is in an agent for a team calendar: `calendar(action, data): manages the calendar.` Split it into three tools with distinct purposes using the template. One of them must change data. Give each a name, a one-sentence purpose, an effect line and named arguments.

<details>
<summary>Suggested solution</summary>

```text
calendar_find_free_slots
Find times when all listed people are free. Returns up to 5 slots as "start | end", earliest first.
Use when: the user wants a meeting time. Effect: read-only.
Arguments:
- attendee_emails (list of strings, required): up to 10 emails.
- duration_minutes (integer, required): 15 to 240.
- earliest_date (string, optional): YYYY-MM-DD, default today.

calendar_get_event
Read one event: title, time, attendees, location. Use when: you have an event ID. Effect: read-only.
Arguments:
- event_id (string, required): ID returned by calendar_find_events.

calendar_create_event
Create one event and invite the attendees. Use when: the user has chosen a slot from
calendar_find_free_slots. Effect: changes data and sends invitations. The application asks the user
to confirm first. If the result says confirmation is needed, tell the user and stop.
Arguments:
- title (string, required), start (string, required): ISO 8601 date and time,
  attendee_emails (list of strings, required).
```

The split gives each tool one job, names the neighbor, and marks the one tool that sends invitations.

</details>

**Quiz**
1. Your agent keeps calling `search_docs` with the full user message as the query and gets huge, irrelevant results. List two changes to the tool (not the system prompt) that would help.
2. A tool is described as "read-only" but the underlying credential has write permission. Which statement is the real control, and what should you change?
3. Trimming descriptions cut the tool set from 900 to 500 tokens per call (approx.), and the agent now calls `orders_find` when it already has an order ID. Was the trim a good trade? What do you do next?

<details>
<summary>Answers</summary>

1. State in the description what a good query looks like (short keywords, with an example) and add a result limit or filters with defaults, so a bad query returns a short page and not a flood. Renaming the argument from `q` to something like `search_keywords` can also help.
2. The credential is the real control. Give the tool a read-only credential so it cannot write whatever the model asks, then keep the description accurate.
3. Not by itself. Cheaper tokens do not help if the tool choice is now wrong, and wrong calls cost more calls. Restore the "Use when / Do not use when" line for `orders_find` (or trim a different part), and rerun a test that includes a request with an order ID.

</details>

## 10. Sources
- [Anthropic: Writing effective tools for agents](https://www.anthropic.com/research/writing-tools-for-agents) - checked 2026-12-13 (fetched this revision). Basis for the guidance on tool selection, namespacing, meaningful returns, token-efficient results, clear parameter names, and prompt-engineering tool descriptions. Paraphrased; the examples are original.
- [LangChain agents](https://docs.langchain.com/oss/python/langchain/agents) - fetched 2026-12-13 (confirmed: `create_agent` with the `model`, `tools` and `system_prompt` parameters; other claims on the page not individually re-checked).
- [Strands Agents: Amazon Bedrock provider](https://strandsagents.com/latest/documentation/docs/user-guide/concepts/model-providers/amazon-bedrock/) - fetched 2026-12-13 (confirmed: `BedrockModel`, `cache_config`, `guardrail_latest_message`, and the note that Bedrock reserves input plus `max_tokens` against the quota; other claims on the page not individually re-checked).
- [Strands guide](../08-frameworks/strands/guide.md) and [LangGraph and LangChain guide](../08-frameworks/langgraph/guide.md) in this repository, for the `@tool` docstring and `create_agent(...)` usage shown above.

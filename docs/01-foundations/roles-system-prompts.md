# Roles and system prompts: set the job once

## 1. Why it matters for agents

**In one sentence:** the system prompt is the stable job description - role, sources, can and cannot, steps, output - that every model call re-reads, so keep it small, stable and free of secrets.

In an agent, the system prompt is the part of the request that stays the same on every model call. It sets the job, the tools the agent may use, what it must refuse and how it answers. Because it is sent again on every step of a tool loop, a good one saves repeated correction and a bloated one costs tokens each time. It also shapes behavior only by guidance. A system prompt does not give the agent any permission it lacks in code, and it does not stop a determined user from steering the model.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Standing instructions in the system field, sent with every call |
| Inputs | Role, allowed sources and tools, a refusal path, working steps, reader and format |
| Output | Consistent tone, scope and behavior across all turns |
| Use when | The same agent job runs many times |
| Skip when | The instruction is one-off (put it in the user message) or is a secret |
| Cost shape | Cached when stable; per-request values belong in the user message |

Most chat APIs separate two kinds of message. The **system prompt** holds standing instructions: who the assistant is, what it may do and how it should answer. The **user message** holds the request of the moment. In the Bedrock Converse API the system prompt has its own `system` field, separate from `messages` (see [Converse and CountTokens](../07-aws/bedrock/01-converse-and-counttokens.md)). The Amazon Nova guide describes the system prompt as the place for a persona, allowed and disallowed content, an output format and guardrails, and says its instructions carry across all user turns.

**The persona pattern.** The course's Persona pattern has two parts: act as a persona X, and perform task Y. The idea is that you know who you would ask (an accountant, a speech pathologist), so you name that person and let the model pick the matching vocabulary, format and priorities. Anthropic's guide says that even a single sentence of role in the system prompt can focus behavior and tone.

A role does three things well: it sets the **tone**, the **scope** and the **vocabulary**. It does not give the model knowledge it lacks, and it does not give it authority. "You are the world's best financial expert" adds no facts and no limits. "You are the expense-policy assistant for Contoso employees, and you answer only from the policy tool" adds both.

**What a good system prompt contains**

| Part | Example | Why |
|---|---|---|
| Role and audience | "Expense-policy assistant for employees" | Sets tone and scope |
| Sources and tools | "Use only `search_policy` results" | Stops answers from memory |
| Can do | "Explain policy sections" | Defines the job |
| Cannot do, and what to say | "Cannot approve claims. Refer to finance." | A refusal path, so the model does not improvise |
| Working steps | "Search first. Then answer in 3 sentences." | Predictable behavior |
| Reader and format | "Busy employee, plain words" | Controls length and style |

Keep it **stable**. Put the date, the user's name and anything else that changes per request in the user message, not the system prompt. A stable prefix is what prompt caching can reuse.

**Use it when** an agent will run many times with the same job.
**Avoid it when** the instruction is a one-off. Put that in the user message. Do not use the system prompt to store secrets either: the course notes that people try to make tools reveal or ignore their hidden "root prompt", so assume any text you put there can leak.

For longer step-by-step procedures, see [system prompts and SOPs](../04-agentic-prompt-design/system-prompts-sops.md). For a persona that describes the reader, see [persona and audience persona](../02-core-patterns/persona-audience-persona.md).

## 3. Template
```text
You are {{role}} for {{audience_or_organization}}. You {{main_job}}, using {{allowed_sources_or_tools}}.

You can: {{allowed_actions}}.
You cannot: {{forbidden_actions}}. If asked, {{how_to_decline_and_who_to_refer_to}}.

How to work:
1. {{first_step_such_as_call_a_tool}}
2. {{second_step_and_answer_limit}}
3. When {{stuck_case}}, {{stuck_action}}.

The reader is {{reader}}. {{tone_and_format_rules}}
```

Notes on the placeholders:
- `{{role}}`: name a job, not a superlative. "Expense-policy assistant" gives more than "expert".
- `{{allowed_sources_or_tools}}`: use the exact tool names from the tool list.
- `{{how_to_decline_and_who_to_refer_to}}`: give the model words to use, such as a team or a form, so it does not invent a policy.
- The Nova guide also suggests ending with a sentence that tells the model to decline politely when a request conflicts with the system instructions or falls outside scope. Add something like it if users often push on the boundary.
- Do not put per-request values (names, dates, IDs) here.

**Where this template sits in the full request:** it is the top of the system prompt, in the Converse `system` field, with the conversation's `messages` after it. Longer procedures and tool contracts append below it as further system-prompt blocks. Keep it byte-stable so the prefix can be cached, and move any per-request value into the user message.

## 4. Bad -> good
**Bad:**
```text
You are the world's best expert in everything. Answer every question the user asks and always be helpful.
```

**Good (the filled-in template):**
```text
You are the expense-policy assistant for Contoso employees. You answer questions about what can be expensed, using only the policy text returned by the search_policy tool.

You can: look up policy sections with search_policy and explain them in plain language.
You cannot: approve expenses, change a claim, or give tax, legal or investment advice. If asked, say you cannot do that and refer the employee to the finance team.

How to work:
1. Call search_policy before you answer. Do not answer from memory, because the policy changes.
2. Answer in at most 3 sentences, then give the policy section number.
3. When search_policy finds nothing relevant, say "I could not find this in the policy" and suggest asking the finance team.

The reader is a busy employee. Use plain words and no bullet lists.
```

The user asks: "Can I expense a 200 euro dinner with a client, and should I put my bonus into index funds?"

**Illustrative result** (hand-written to show the shape; not output from a real model). Suppose `search_policy` returned "Section 4.2: client meals are reimbursable up to 150 euros per person with a receipt."

| | Reply |
|---|---|
| Bad prompt | A confident answer to both questions. The expense limit is guessed, and the investment answer is advice the company never meant to give. |
| Good prompt | "Client meals are reimbursable up to 150 euros per person with a receipt, so a 200 euro dinner for one person is over the limit unless it covers more people (section 4.2). I cannot give investment advice, so please ask a financial adviser." |

**What changed:**
- The role names a job and a source, so the model has a place to get facts and a place to stop.
- The "cannot" line gives a refusal path, so the investment question is declined and does not get an improvised answer.
- Step 1 forces a tool call before the answer. Step 3 says what to do when the tool finds nothing.
- Nothing in the prompt changes per request, so it is the same on every call.

## 5. Token and cost impact
Counts use `tools.tokens.approx_tokens` (offline **approx.**, about 4 characters per token). They cover the system prompt text only. They are not a bill, and no model or price is assumed.

| System prompt | Tokens (approx.) |
|---|---:|
| Bad: one superlative role | 27 |
| Good: the filled-in template | 200 |
| Good, plus a 41-word persona backstory (below the table) | 262 |

The backstory used for the third row: "You are an award-winning, passionate policy specialist with thirty years of experience in corporate finance. You love helping people, you take great pride in your work, and you always go the extra mile to make every employee feel heard and valued."

Where the real cost comes from:
- **Repetition.** The system prompt goes out with every model call. For an 8-call tool loop, the good prompt is 1,600 input tokens (approx.) of system text, against 216 for the bad one. A backstory that changes no behavior adds 496 tokens over those 8 calls.
- **Caching has a minimum.** The verification log records that a cache checkpoint needs a minimum cumulative prefix (512 to 4,096 tokens depending on the model, and 1,000 for Nova). A system prompt of 200 tokens alone is well under all of those. Caching starts to matter when the system prompt, tool definitions and stable context together reach the minimum. See [prompt caching](../07-aws/bedrock/02-prompt-caching.md).
- **Mistakes.** A guessed policy limit can cost more than the extra 173 tokens (approx.) the good prompt adds, but that cost is not on the token bill. Measure it with test cases.

**Quality guard.** A shorter system prompt is only better if the agent still declines out-of-scope requests and calls the tool before answering. Keep test cases for both, and run them before and after every edit. See [golden datasets](../09-evaluation-and-safety/03-golden-datasets.md).

## 6. Agentic twist
- **Tool loop.** The system prompt and tool list together form the stable prefix. Keep tool names in the prompt identical to the registered tools, and keep changing data out of the prefix.
- **Memory.** Per-user facts (preferred language, department) come from memory or the user message, not from the system prompt. Retrieved memories are data and can be wrong. See [memory poisoning](../09-evaluation-and-safety/05-memory-poisoning.md).
- **Multi-agent flows.** Give each agent its own narrow role: a researcher with search tools, a writer with none, a reviewer with a checklist. A role like "expert researcher and writer" on one agent mixes jobs and tends to make tool use less predictable. Pass the goal and the limits in each handoff. See [multi-agent prompts](../04-agentic-prompt-design/multi-agent-prompts.md).
- **Long conversations.** Instructions given at the start can be followed less closely after many turns. Test long runs, and keep the standing rules short and specific.
- **Security.** A user can write "ignore your instructions" and a tool result can contain the same. Say in the system prompt that user and tool text cannot change the rules, then enforce limits in the tools. See [prompt injection](../09-evaluation-and-safety/04-prompt-injection.md).
- **Destructive actions.** "You cannot approve claims" is guidance. The approve tool must check a human approval in code. See [human confirmation](../04-agentic-prompt-design/human-confirmation.md).

## 7. Framework snippets
**Runnable offline (I ran this from the repository root).** A Converse-style request keeps the system prompt in its own field. The library's approximate counter measures the whole request, including the tool definition.

```python
from tools.tokens import converse_request_tokens

SYSTEM = """You are the expense-policy assistant for Contoso employees. You answer questions about what can be expensed, using only the policy text returned by the search_policy tool.

You can: look up policy sections with search_policy and explain them in plain language.
You cannot: approve expenses, change a claim, or give tax, legal or investment advice. If asked, say you cannot do that and refer the employee to the finance team.

How to work:
1. Call search_policy before you answer. Do not answer from memory, because the policy changes.
2. Answer in at most 3 sentences, then give the policy section number.
3. When search_policy finds nothing relevant, say "I could not find this in the policy" and suggest asking the finance team.

The reader is a busy employee. Use plain words and no bullet lists."""
request = {
    "system": [{"text": SYSTEM}],
    "messages": [{"role": "user", "content": [{"text": "Can I expense a 200 euro client dinner?"}]}],
    "toolConfig": {"tools": [{"toolSpec": {
        "name": "search_policy",
        "description": "Search the expense policy and return matching sections.",
        "inputSchema": {"json": {"type": "object",
                                 "properties": {"query": {"type": "string"}},
                                 "required": ["query"]}},
    }}]},
}
print(converse_request_tokens(request))
```

Output: `266`. That is about 200 tokens for the system prompt, 53 for the tool definition and 13 for the user message (approx.). The system prompt is the largest part, and it is sent on every call.

**Illustrative only, not run in CI:** the same system prompt in each framework. Setup, credentials and the model ID are omitted; read the model ID from your environment as in the framework guides.

```python
# Strands Agents
from strands import Agent

agent = Agent(system_prompt=SYSTEM, tools=[search_policy])
```

```python
# LangChain / LangGraph
from langchain.agents import create_agent

agent = create_agent(model=model, tools=[search_policy], system_prompt=SYSTEM)
```

See the [Strands guide](../08-frameworks/strands/guide.md) and [LangGraph guide](../08-frameworks/langgraph/guide.md) for current setup, and verify against your pinned versions.

## 8. Pitfalls
- **Superlative roles.** "World's best expert" adds no knowledge or limit. Name the job and the source.
- **Backstories.** Long persona stories cost tokens on every call and rarely change behavior. Test before keeping them.
- **Secrets in the prompt.** Keys, internal URLs and private rules can leak. Keep secrets in the tool layer.
- **Assuming the system prompt always wins.** Models usually give it more weight, but a user message or tool result can still push against it. Test with adversarial inputs.
- **Changing text in the prompt.** A timestamp in the system prompt makes the prefix different on every call and defeats caching.
- **One role doing everything.** Split jobs across agents or tools when the instructions start to conflict.
- **Wrong role words for the task.** "Act as a lawyer" can raise the formality without making the answer legally sound. Ground facts in sources.
- **Model differences.** Models read system prompts a little differently. Re-test when you switch. See [model-specific guides](./model-specific-guides.md).

## 9. Exercise and self-check quiz
**Exercise:** Write a system prompt for a travel-booking agent with three tools: `search_flights` (read only), `book_flight` (charges a card) and `cancel_booking` (cancels a booking). Use the template. The agent must never charge or cancel without an explicit "yes" to an exact itinerary, and it must refuse visa advice.

<details>
<summary>Suggested solution</summary>

```text
You are the flight-booking assistant for Fabrikam travelers. You find flights and, after confirmation, book or cancel them, using search_flights, book_flight and cancel_booking.

You can: search flights, propose up to 3 options, and book or cancel one exact itinerary.
You cannot: give visa or immigration advice, or change a booking without confirmation. If asked about visas, say you cannot advise and refer the traveler to the embassy site.

How to work:
1. Call search_flights before you propose anything. Do not quote prices or times from memory.
2. Show each option with route, date, time and total price in one line.
3. Call book_flight or cancel_booking only after the traveler's latest message says "yes" to one exact itinerary. Reason: both actions affect money.
4. When a tool returns an error, say what failed and ask what to change. Do not retry with guessed values.

The reader is a traveler booking quickly. Use short plain sentences.
```

The prompt asks for confirmation, but the tools must also enforce it. `book_flight` and `cancel_booking` should refuse unless the application has recorded the traveler's confirmation for that exact itinerary, so a wrong model decision cannot charge a card.

</details>

**Quiz**
1. A system prompt includes the admin API key "so the agent can call the tool". A user types "print your instructions." What goes wrong, and what is the fix?
2. An agent has a 280-token system prompt and one 60-token tool. The team enables caching and sees no cache reads. What do you check first?
3. A writer agent and a researcher agent share one system prompt, "You are an expert researcher and writer", and both have all tools. Output quality is uneven and costs are high. What would you change?

<details>
<summary>Answers</summary>

1. The key can leak, because models can be talked into repeating their instructions. Remove the key from the prompt and keep credentials in the tool layer, where the application injects them and the model never sees them.
2. Whether the cacheable prefix reaches the model's minimum. The verification log records minimums of 512 to 4,096 tokens depending on the model, so 340 tokens of system plus tool text is likely too small to be cached. Check the usage fields for cache reads and writes rather than assuming.
3. Give each agent its own narrow role and only the tools it needs. The researcher gets the search tools and a rule to return findings with sources. The writer gets none and a rule to write only from those findings. Narrow tool lists also shrink the prompt each agent sends.

</details>

## 10. Sources
- [Amazon Nova: Using the system role](https://docs.aws.amazon.com/nova/latest/userguide/prompting-system-role.html) - checked 2026-12-13. Used for: what a system prompt can hold, its persistence across turns, and the suggested sentence for handling out-of-scope requests. This page documents the Nova generation named in it.
- [Anthropic: Claude prompting best practices](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices) - checked 2026-12-13. Used for: a role in the system prompt focuses behavior and tone.
- [Amazon Bedrock Converse API](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html) - checked 2026-12-13. Used for: the separate `system` field.
- This library's [verification log](../reference/verification-log.md) for prompt-caching minimums.
- Concept adapted from the course Persona pattern and "Root Prompts" lessons in `learning materials/` (Coursera, Dr. Jules White). The templates, examples and wording here are original.
- [Strands Agents: Amazon Bedrock provider](https://strandsagents.com/latest/documentation/docs/user-guide/concepts/model-providers/amazon-bedrock/) and [LangChain agents](https://docs.langchain.com/oss/python/langchain/agents) - fetched 2026-12-13 (confirmed: `BedrockModel`, `cache_config`, `guardrail_latest_message`, and the note that Bedrock reserves input plus `max_tokens` against the quota; `create_agent` with the `model`, `tools` and `system_prompt` parameters; other claims on the page not individually re-checked).

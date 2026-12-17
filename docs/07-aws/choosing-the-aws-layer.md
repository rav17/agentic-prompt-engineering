# Choosing the AWS layer for an agent, and what each choice means for your prompts

## 1. Why it matters for agents

**In one sentence:** decide who owns the agent loop, where the system prompt lives and how tools and identity reach the agent, and record what each choice means for your prompts.

Before you can optimize a prompt, you need to know where it lives, who runs the loop around it and where its traces end up. AWS offers several ways to run an agent, and the answer differs for each. A prompt you wrote for a framework you run in Lambda is not the same artifact as a system prompt in a managed harness, or a set of stage prompts in a service that is now closed to new customers. This lesson maps the options so you can choose one on purpose and then apply the right lessons from this library.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Compare running the loop in your code, a managed Harness and a code-defined agent on Runtime |
| Inputs | Your needs for versioning, tools, identity, enforced rules and traces |
| Output | A design-review record naming the loop owner and the home of each prompt |
| Use when | You are choosing where an agent runs |
| Skip when | The platform is already fixed and documented |
| Cost shape | Each option changes where traces end up and what you pay for beyond model tokens |

**Three ways to own the agent loop**

| Option | Who runs the loop | Where your prompt lives | Status |
|---|---|---|---|
| **Bedrock model APIs plus your code** (Converse, with Strands or LangGraph, on Lambda or elsewhere) | Your code | In your repository, sent on each call | Fully supported. The default path in this library. |
| **AgentCore Harness** | A managed agent loop. You declare the model, system prompt and tools, and call one API. | In the harness configuration | Current. AWS recommends it as the closest replacement for Agents Classic. |
| **Code-defined agent on AgentCore Runtime** | Your framework (Strands, LangGraph, OpenAI Agents SDK, a custom loop) | In your repository, deployed to Runtime | Current. Use it when you need stage-specific prompts, supervisors or custom orchestration. |
| **Bedrock Agents Classic** | A managed loop with four stage prompts (pre-processing, orchestration, knowledge-base response generation, post-processing) | In the agent's prompt templates | In maintenance mode. Closed to new customers from 2026-07-30. |

On Agents Classic, AWS states that accounts with Bedrock Agents activity in the past twelve months are unaffected. Other accounts get an `AccessDeniedException` on `CreateAgent` and `InvokeInlineAgent`. Existing agents keep working, and Knowledge Bases and Guardrails are not affected. No new models or features are planned for it ([maintenance mode page](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html)). If you inherit an agent built there, the lessons here still apply to its prompt templates. If you start a new agent, choose one of the other three.

**One prompt consequence of moving off Classic.** Classic lets you override the prompt at four stages. The Harness has one system prompt, and AWS says stage-specific overrides for pre-processing, knowledge-base response generation and post-processing are not directly replicated. To get that behavior you combine the system prompt with tools or your own code, or you choose a code-defined agent. Plan this before you migrate, not after.

**The AgentCore building blocks.** Each one is usable on its own, with any framework and any model. AWS lists them in the [AgentCore overview](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html).

| Block | What it does | What it changes for your prompts | Lesson |
|---|---|---|---|
| Runtime | Serverless hosting with isolated sessions | Session limits and idle time decide how long a loop can run | [Runtime cost and lifecycle](./agentcore-runtime/01-runtime-cost-and-lifecycle.md) |
| Memory | Short-term events and long-term records | Memory text enters the prompt as data, so label it and size it. Gateway can front it (the `agentcore-memory` connector) when per-user isolation must be enforced by policy | [Memory strategies](./agentcore-memory/03-strategies-for-user-facing-agents.md), [Memory in practice](./agentcore-memory/04-memory-in-the-prompt-and-through-gateway.md) |
| Gateway | Turns APIs, Lambda functions and MCP servers into tools | Tool descriptions are prompt text. Semantic search can load only the tools a turn needs | [Gateway and Harness](./agentcore-gateway-harness/01-gateway-and-harness.md) |
| Identity | Agent identity, access and credentials, with your identity provider | Credentials and tokens stay out of prompts and logs. User identity must reach the gateway | [AWS best practices](../11-production/06-aws-best-practices.md) |
| Code Interpreter | A sandbox where the agent runs code (Python, JavaScript, TypeScript) | Lets the agent compute instead of reasoning in its head. Put the instruction "calculate, do not estimate" in the prompt, and treat file contents as untrusted | This lesson |
| Browser | A managed cloud browser for the agent to navigate pages and fill forms | Page content is untrusted text that can carry injected instructions | [Prompt injection](../09-evaluation-and-safety/04-prompt-injection.md) |
| Observability | Traces in OpenTelemetry format, viewed in CloudWatch | You cannot optimize what you cannot see. Traces feed evaluation and optimization | [Observability](../11-production/04-observability.md) |
| Evaluations | Scores sessions with built-in and custom evaluators | The numerical signal for a prompt change | [AgentCore Evaluations](./agentcore-evaluations/01-evaluations.md) |
| Optimization | Recommendations, configuration bundles and A/B tests | A managed loop for improving system prompts and tool descriptions | [Optimization loop](./agentcore-optimization/01-optimization-loop.md) |
| Policy | Deterministic allow or deny on every gateway tool call | Moves limits out of the prompt | [Policy and prompt rules](./agentcore-policy/01-policy-and-prompt-rules.md) |
| Registry | A governed catalog of agents, MCP servers, tools and skills | Shared tool descriptions become shared prompt text, so review them | This lesson |
| Payments | Lets an agent pay for or accept payment for services | A consequential action. Gate it with Policy, spending limits and approval | This lesson |

**A decision sequence**

1. Do you need a managed loop and no custom orchestration? Start with the Harness.
2. Do you need stage prompts, a supervisor, a custom loop or an existing framework codebase? Use a code-defined agent, on Runtime or on Lambda.
3. Is each request short and independent? Lambda with Converse is enough. See [production architecture](../11-production/01-architecture.md).
4. Do tools sit behind several APIs or MCP servers, or must limits apply to every agent? Add Gateway, then Policy.
5. Does the agent act for a person? Add Identity so the gateway sees the person, not just the agent.
6. Is the agent live? Add Observability, then Evaluations, then Optimization, in that order.

**Use this lesson when** you are picking a platform or reading AWS documentation and cannot tell which product a page is about.
**Avoid adopting a block** you cannot name a requirement for. Each one adds cost, permissions and a way to fail.

## 3. Template

Write this down in your design review. It records the choice and the prompt consequences.

```text
Agent: {{agent_name}}
Loop owner: {{your_code_or_harness}} because {{reason}}
Where the system prompt lives: {{repository_or_harness_config_or_bundle}}   Versioned by: {{mechanism}}
Stage prompts needed (pre-processing, post-processing, router): {{none_or_list}} -> handled by {{system_prompt_tool_or_code}}
Tools reach the agent through: {{in_process_tools_or_gateway_or_mcp}}
Rules enforced outside the prompt by: {{policy_or_tool_code}}
User identity reaches the tools through: {{identity_mechanism_or_not_needed}}
Traces go to: {{observability_target}}   Prompt changes are scored by: {{evaluators}}
Blocks deliberately not used, and why: {{list}}
```

**Where this template sits in the full request:** the record is a design-review document and not prompt text. It decides where the system prompt will live (your repository, the Harness configuration or a configuration bundle) and which rules are enforced outside the prompt, so it shapes the prompt without being part of any request.

## 4. Bad → good

**Bad:** "We will use every AgentCore service because we are on AWS." The team enables Browser, Code Interpreter and Payments for a support agent that only reads an order table. It adds permissions the agent never needs, and each one is a surface for a prompt injection.

**Good:** a design record that names a requirement for each block.

```text
Agent: order-status
Loop owner: Harness because the agent needs one prompt, three tools and memory, with no custom stages
Tools reach the agent through: Gateway (order lookup, carrier status)
Rules enforced outside the prompt by: Policy (read-only tools only)
Traces go to: Observability; scored by Builtin.GoalSuccessRate and a trajectory check
Blocks deliberately not used: Browser, Code Interpreter, Payments (no requirement)
```

**What changed:** the agent has the smallest set of capabilities that does the job, and each choice can be defended in review. This is the same argument as [production architecture](../11-production/01-architecture.md), applied to the agent platform.

## 5. Token and cost impact

The platform choice changes what you pay for beyond tokens: Runtime compute, Memory events, Gateway calls and evaluation runs. It also changes the tokens you control. On the Harness, AWS notes that the managed loop adds no separate orchestration charge. AWS also says the harness is more token-efficient than the internal prompts of Agents Classic, so customers may see comparable or lower inference cost. That is AWS's statement and it is not measured here. Measure it on your own agent with `tools.token_budget` and the [cost playbook](../06-small-prompts-and-cost/00-summary.md). This lesson quotes no prices. See [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/) and [`tools.cost_model`](../../tools/README.md).

## 6. Agentic twist

- **Tool descriptions are shared prompts.** A tool exposed through Gateway or listed in a Registry is read by every agent that uses it. A vague description misleads all of them. Version and review it like code. See [tool descriptions](../04-agentic-prompt-design/tool-descriptions.md).
- **Sandboxes are not a trust boundary for text.** Code Interpreter isolates execution. The files it reads and the output it returns can still contain instructions. Treat both as untrusted data.
- **Page text is untrusted.** A Browser session returns whatever the page says. An agent that fills forms for a user can be steered by a hidden line on the page. Limit the sites it may visit and gate actions that change something.
- **MCP and A2A.** Gateway exposes tools over the Model Context Protocol. Runtime also supports MCP and Agent-to-Agent (A2A) as protocols. A remote tool or agent is outside your control, so its text is data and its permissions need a gate.
- **Payments.** Treat any tool that can spend money as a consequential action. Combine spending limits, approval and Policy, and never rely on the prompt.

## 7. Framework snippets

The AgentCore CLI scaffolds a Harness or a code-defined agent. This is the shape AWS shows for declaring a harness with a model, a system prompt and tools. It creates cloud resources, so it is **illustrative only, not run here**.

```bash
agentcore add harness \
  --name {{harness_name}} \
  --model-id {{model_id_from_your_config}} \
  --system-prompt "{{short_system_prompt}}" \
  --tools {{tool_names}}
agentcore deploy
```

For a code-defined agent, the framework guides apply unchanged: the [Strands guide](../08-frameworks/strands/guide.md) and the [LangGraph guide](../08-frameworks/langgraph/guide.md) show how the prompt, tools and loop are written, and [choosing a framework](../08-frameworks/choosing-a-framework.md) helps you pick one.

**Runnable offline:** whichever option you choose, each model call carries the same parts: system prompt, tool definitions, history and tool results. The request anatomy example prints them for a scripted conversation, with no AWS calls.

```bash
python -m examples.m00_request_anatomy.request_anatomy
```

## 8. Pitfalls

- **Building on Agents Classic in a new account.** Creation is refused for accounts without recent Agents activity. Choose another option.
- **Expecting stage prompts on the Harness.** It has one system prompt. Check whether your design needs more before you choose it.
- **Treating model IDs in AWS examples as current.** Documentation examples show specific model IDs that age. Read your model ID from configuration and check availability for your Region. See [models](../reference/models.md).
- **Adding a block because it exists.** Every block is another permission and another place for text to enter the prompt.
- **Mixing up Policy and Guardrails.** Policy decides whether a tool call is allowed. A Bedrock Guardrail filters content. They solve different problems.
- **Forgetting that features differ by Region.** AgentCore is not in every Region. Check the Region list before you design around a block.

## 9. Exercise and self-check quiz

**Exercise:** An insurer wants a claims agent that reads a claim file from S3, calls two internal APIs, never pays more than a set limit without a supervisor, and must be auditable. Pick the loop owner and the blocks you would use, and name two you would leave out.

<details>
<summary>Suggested solution</summary>

* **Loop owner:** the Harness if one system prompt and three tools suffice. A code-defined agent on Runtime if the claim flow needs fixed stages, such as extract, verify, then draft, which this library teaches as [prompt chaining](../03-reasoning-and-acting/prompt-chaining.md).
* **Blocks:** Gateway for the two internal APIs, Policy for the payment limit and supervisor rule, Identity so the supervisor role reaches the gateway, Observability and Evaluations for the audit trail and quality scores.
* **Leave out:** Browser (no web interaction needed) and Payments (the agent proposes a payment, a person triggers it). Code Interpreter only if the agent must calculate over files.

</details>

**Quiz**

1. A colleague says, "Let's build the new agent in Bedrock Agents so we get the four stage prompts." Your AWS account has never used the service. What do you tell them?
2. Your Harness agent needs a post-processing step that rewrites every answer into a fixed template. Where can that live?
3. A Registry entry describes a `send_email` tool as "sends messages". Four agents use it. Why is this a prompt-engineering problem?

<details>
<summary>Answers</summary>

1. Creation is likely to be refused. AWS says accounts without Agents activity in the past twelve months get `AccessDeniedException` on `CreateAgent`. Use the Harness, or a code-defined agent if stage prompts are essential.
2. Not as a stage prompt. Put the template in the system prompt and validate the output in code, or use a code-defined agent with an explicit second step. See [structured output in agents](../04-agentic-prompt-design/structured-output-agents.md).
3. The description is prompt text that all four agents read, so a vague one makes all four choose and use the tool badly. It should say what the tool does, who may receive mail, and when not to use it, and a change to it needs review and a golden-set run.

</details>

## 10. Sources

- [What is Amazon Bedrock AgentCore?](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html) - fetched 2026-12-17 (confirmed: the service list covering Harness, Runtime, Memory, Gateway, Identity, Code Interpreter, Browser, Observability, Payments, Evaluations, Optimization, Policy and Registry; works with any framework and model; MCP and A2A on Runtime).
- [Amazon Bedrock Agents Classic maintenance mode](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html) - fetched 2026-12-17 (confirmed: closed to new customers from 2026-07-30, the twelve-month allowlist, `AccessDeniedException`, the harness and code-defined migration paths, the single system prompt versus four stage prompts, no new models or features, the token-efficiency statement).
- [Bedrock Agents](https://docs.aws.amazon.com/bedrock/latest/userguide/agents.html) - fetched 2026-12-17 (confirmed: the "no longer sign up" notice and the four prompt-template stages).
- [Code Interpreter](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/code-interpreter-tool.html) and [Browser](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/browser-tool.html) - fetched 2026-12-17 (confirmed: sandboxed code execution in Python, JavaScript and TypeScript, and isolated, ephemeral browser sessions with live view and recording).
- The decision sequence and the design record are original guidance for this library, not AWS recommendations.

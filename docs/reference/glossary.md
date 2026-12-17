# Glossary

Plain-language definitions of the terms the lessons use, in alphabetical order. Each entry points to the lesson that teaches it. If a term is missing, add it here and link it from the lesson that first uses it.

| Term | Meaning | Learn more |
|---|---|---|
| **A/B test** | Sending a share of sessions to a changed version (treatment) and the rest to the current one (control), then comparing scores. | [Regression and A/B tests](../09-evaluation-and-safety/02-regression-and-ab.md) |
| **A2A (Agent-to-Agent)** | A protocol for one agent to call another agent over a network. The other agent's output is data you do not control. | [Choosing the AWS layer](../07-aws/choosing-the-aws-layer.md) |
| **Adaptive thinking** | A mode where the model decides how much to reason before it answers. The reasoning tokens are billed as output. | [Chain of thought](../03-reasoning-and-acting/chain-of-thought.md) |
| **Agent** | An application in which a model can select tools, receive their results and continue toward a goal. | [ReAct](../03-reasoning-and-acting/react-tool-loop.md) |
| **AgentCore** | The set of AWS services for building, running and operating agents: Harness, Runtime, Memory, Gateway, Identity, Code Interpreter, Browser, Observability, Evaluations, Optimization, Policy, Registry and Payments. | [Choosing the AWS layer](../07-aws/choosing-the-aws-layer.md) |
| **AgentCore Memory** | AWS service capabilities for short-term session events and long-term extracted or managed records. | [Memory fundamentals](../07-aws/agentcore-memory/01-memory-fundamentals-and-retrieval.md) |
| **Agents Classic** | The earlier Amazon Bedrock Agents service, now in maintenance mode and closed to new customers. | [Choosing the AWS layer](../07-aws/choosing-the-aws-layer.md) |
| **Approx. and real counts** | This library labels character-based token estimates **approx.** and counts from the CountTokens API **real**. | [Tokens 101](../00-start-here/tokens-101.md) |
| **Audience persona** | Telling the model who the reader is, so it adjusts depth and wording. | [Persona](../02-core-patterns/persona-audience-persona.md) |
| **Cache checkpoint** | A marker that tells Bedrock to reuse the prompt text before it. | [Prompt caching](../07-aws/bedrock/02-prompt-caching.md) |
| **Cache read and cache write** | Input tokens served from a cache, and input tokens stored into a cache. Both are priced differently from normal input. | [Tokens 101](../00-start-here/tokens-101.md) |
| **Chain of thought (CoT)** | Asking the model to work through intermediate steps before the answer. | [Chain of thought](../03-reasoning-and-acting/chain-of-thought.md) |
| **Compaction** | Replacing old conversation turns with a shorter summary that keeps the facts the task needs. | [Compaction](../05-context-engineering/compaction-summarization.md) |
| **Configuration bundle** | A versioned, immutable snapshot of agent configuration, such as the system prompt and tool descriptions. | [Optimization loop](../07-aws/agentcore-optimization/01-optimization-loop.md) |
| **Context window** | The model's input and output token capacity for a request or conversation. | [Context budget](../05-context-engineering/context-budget.md) |
| **Control and treatment** | The two sides of an A/B test: the current version and the changed version. | [Regression and A/B tests](../09-evaluation-and-safety/02-regression-and-ab.md) |
| **Converse API** | The Bedrock API with one request shape for many models: messages, system prompt, tools and inference settings. | [Converse and CountTokens](../07-aws/bedrock/01-converse-and-counttokens.md) |
| **Delimiter** | A label such as an XML tag that separates parts of a prompt. A label is not a security boundary. | [Delimiters and XML](../01-foundations/delimiters-xml.md) |
| **Evaluator** | A function or model that scores an output or a whole session. | [AgentCore Evaluations](../07-aws/agentcore-evaluations/01-evaluations.md) |
| **Few-shot** | Putting a small number of worked examples in the prompt. Zero-shot uses none, one-shot uses one. | [Zero, one and few shot](../03-reasoning-and-acting/zero-one-few-shot.md) |
| **Gateway (AgentCore)** | A service that exposes APIs, Lambda functions and MCP servers to agents as tools. | [Gateway and Harness](../07-aws/agentcore-gateway-harness/01-gateway-and-harness.md) |
| **Golden dataset** | A small fixed set of inputs with the expected behavior, run after every prompt change. | [Golden datasets](../09-evaluation-and-safety/03-golden-datasets.md) |
| **Grounding** | Tying an answer to supplied evidence and allowing "I don't know" when the evidence is missing. | [Uncertainty and grounding](../01-foundations/uncertainty-and-grounding.md) |
| **Guardrail (Bedrock)** | A configurable filter on model input and output, such as content, denied topics or sensitive data. It does not authorize tool calls. | [Guardrails and least privilege](../09-evaluation-and-safety/06-guardrails-and-least-privilege.md) |
| **Hallucination** | Output that sounds confident and is not supported by the input or by fact. | [Uncertainty and grounding](../01-foundations/uncertainty-and-grounding.md) |
| **Harness (AgentCore)** | A managed agent loop. You declare the model, system prompt and tools, and call one API. | [Gateway and Harness](../07-aws/agentcore-gateway-harness/01-gateway-and-harness.md) |
| **HITL** | Human-in-the-loop review or approval at a selected point in an agent workflow. | [Human confirmation](../04-agentic-prompt-design/human-confirmation.md) |
| **Inference parameters** | Settings such as temperature, top-p, maximum output tokens and stop sequences. | [Inference parameters](../01-foundations/inference-parameters.md) |
| **Inference profile** | A Bedrock resource that routes a model request, for example across Regions. Model IDs often need one. | [Models](./models.md) |
| **Insight (AgentCore)** | A recurring failure pattern found in live or batch evaluation, with root causes and sample sessions. | [Optimization loop](../07-aws/agentcore-optimization/01-optimization-loop.md) |
| **Least-to-most** | Reducing a task to ordered subquestions and solving them one at a time, feeding each answer to the next solve call. | [Least-to-most](../03-reasoning-and-acting/least-to-most.md) |
| **LLM-as-judge** | Using a model to score another model's output against a rubric. Check its scores against human labels. | [LLM-as-judge](../09-evaluation-and-safety/01-llm-as-judge.md) |
| **MCP (Model Context Protocol)** | An open protocol for connecting tools and data sources to models. | [Gateway and Harness](../07-aws/agentcore-gateway-harness/01-gateway-and-harness.md) |
| **Meta-prompting** | Asking a model to critique or rewrite a prompt. Treat the result as a candidate and test it. | [Prompt iteration loop](../09-evaluation-and-safety/07-prompt-iteration-loop.md) |
| **Multi-agent** | Several model-driven agents with separate prompts and context that hand work to each other. | [Multi-agent prompts](../04-agentic-prompt-design/multi-agent-prompts.md) |
| **Observability** | Traces, logs and metrics that show what an agent did and what it cost. | [Observability](../11-production/04-observability.md) |
| **Output contract** | The format and length a reply must follow, checked in code. | [Output control](../01-foundations/output-control.md) |
| **Policy (AgentCore)** | Rules that allow or deny each tool call at the gateway, outside the agent's code. | [Policy and prompt rules](../07-aws/agentcore-policy/01-policy-and-prompt-rules.md) |
| **Prefill** | Starting the model's reply for it. Newer Claude models no longer support it. | [Output control](../01-foundations/output-control.md) |
| **Prompt cache** | A service-side reuse mechanism for an eligible repeated prompt prefix. It is not conversation memory. | [Prompt caching](../07-aws/bedrock/02-prompt-caching.md) |
| **Prompt injection** | Text in the input, a document or a tool result that tries to change what the agent does. | [Prompt injection](../09-evaluation-and-safety/04-prompt-injection.md) |
| **Prompt prefix** | The ordered prompt content before a cache checkpoint, including applicable tool definitions, system instructions and messages. | [Prompt caching](../07-aws/bedrock/02-prompt-caching.md) |
| **Question refinement** | A pattern where the model suggests a better question or asks for missing details before answering. | [Question refinement](../02-core-patterns/question-refinement.md) |
| **ReAct** | Reason and act: the loop where the model asks for a tool, the application runs it and the model reads the result. | [ReAct](../03-reasoning-and-acting/react-tool-loop.md) |
| **Recommendation (AgentCore)** | A model-generated rewrite of a system prompt or tool descriptions, based on real traces. Review and test it. | [Optimization loop](../07-aws/agentcore-optimization/01-optimization-loop.md) |
| **Reflection** | Asking the model to review its own draft against a rubric, once, before it is used. | [Reflection](../03-reasoning-and-acting/reflection-self-critique.md) |
| **Retrieval-augmented generation (RAG)** | Retrieving relevant source material at request time and providing it to a model for grounded generation. | [RAG best practices](../07-aws/bedrock/06-rag-prompt-best-practices.md) |
| **Routing** | Sending a request to a different prompt, tool set or model according to its category. | [Routing](../03-reasoning-and-acting/routing.md) |
| **Runtime (AgentCore)** | Serverless hosting for agents, with isolated sessions. | [Runtime cost and lifecycle](../07-aws/agentcore-runtime/01-runtime-cost-and-lifecycle.md) |
| **Self-consistency** | Sampling several answers and choosing the most common. It costs several calls. | [Self-consistency](../03-reasoning-and-acting/self-consistency.md) |
| **Session** | One run of conversation and tool calls under a session ID. Evaluation and policy both group by it. | [Runtime cost and lifecycle](../07-aws/agentcore-runtime/01-runtime-cost-and-lifecycle.md) |
| **Slot filling** | Asking for each missing required field until the request is complete. Also called flipped interaction. | [Flipped interaction](../02-core-patterns/flipped-interaction.md) |
| **SOP** | A standard operating procedure written as agent instructions: steps, scope and stop conditions. | [System prompts and SOPs](../04-agentic-prompt-design/system-prompts-sops.md) |
| **Stop condition** | The rule, enforced in code, that ends an agent loop: a final answer, an iteration cap or an error. | [Error recovery](../04-agentic-prompt-design/error-recovery-stopping.md) |
| **System prompt** | Instructions that set role, rules and output format for every call in a conversation. | [Roles and system prompts](../01-foundations/roles-system-prompts.md) |
| **Temperature** | A setting that controls how random sampling is. Lower is steadier, not guaranteed identical. | [Inference parameters](../01-foundations/inference-parameters.md) |
| **Token** | A model's unit of text or multimodal input and output accounting. Character-based offline counts are estimates, not model tokenization. | [Tokens 101](../00-start-here/tokens-101.md) |
| **Tool definition** | The name, description and input schema the model reads to decide whether to call a tool. | [Tool descriptions](../04-agentic-prompt-design/tool-descriptions.md) |
| **Tool result** | Data returned to an agent after an application or service executes a tool call. Treat it as untrusted input. | [Tool results](../04-agentic-prompt-design/tool-results-pagination-errors.md) |
| **Trajectory** | The ordered list of tool calls an agent made in a session. Evaluators can compare it with an expected order. | [AgentCore Evaluations](../07-aws/agentcore-evaluations/01-evaluations.md) |
| **Tree of thoughts (ToT)** | Search over intermediate steps with candidate generation, evaluation and backtracking, with the search loop owned by code. Experimental for agents. | [Tree of thoughts](../03-reasoning-and-acting/tree-of-thought.md) |
| **TTL (cache)** | How long a cached prefix stays available. | [Prompt caching](../07-aws/bedrock/02-prompt-caching.md) |
| **Zero-shot** | A prompt with instructions and no examples. | [Zero, one and few shot](../03-reasoning-and-acting/zero-one-few-shot.md) |

## Tags used in the lessons

Some headings and tables end with labels in square brackets. They say where a technique applies, so you can skip what does not match your stack.

| Tag | Applies to |
|---|---|
| `[Any]` | Any model, framework or platform |
| `[Bedrock]` | Amazon Bedrock model APIs (Converse, CountTokens, caching, Knowledge Bases, Guardrails) |
| `[AC-Runtime]` | Amazon Bedrock AgentCore Runtime or Harness |
| `[AC-Memory]` | Amazon Bedrock AgentCore Memory |
| `[Strands]` | Strands Agents SDK |
| `[LangGraph]` | LangGraph and LangChain |


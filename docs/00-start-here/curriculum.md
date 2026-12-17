# Curriculum

This is the full module and lesson list. Every lesson uses the [lesson template](../../CONTRIBUTING.md#lesson-template). A ▶ marks a lesson linked to a runnable offline example or test; code fragments marked illustrative are not standalone programs. For a guided progression, follow the zero-to-advanced path below in order; the other paths are shortcuts for learners with a specific goal or prior experience.

## Learning paths

| Path | For | Modules | Time |
|---|---|---|---|
| **Zero to advanced agent builder** | Learners who want the complete path, from first prompt through production-minded agent design | 00 → 01 → 02 → 03 → 04 → 05 → 06 → 07 → 08 → 09 → 10 → 11 | Follow the stages below; practice time depends on project scope |
| **Prompt fundamentals** | New to prompting | 00 → 01 → 02 → 03 | ~6 h |
| **Agent builder** | Building agents with tools | 00 → 03 → 04 → 05 → 08 | ~10 h |
| **Cost optimizer** | Has an agent and a bill | 00 → 05 → 06 → 07 → 10 | ~8 h |
| **AWS track** | Deploying on Bedrock and AgentCore | 00 → 07 (start with [choosing the AWS layer](../07-aws/choosing-the-aws-layer.md)) → 08 → 09 → 10 → 11 | ~12 h |

### Ten-level learning map

| Level | Modules | Skill you gain |
|---|---|---|
| **1 Prompt fundamentals** | 01, 02 | Write clear, testable instructions with roles, constraints and output control |
| **2 System prompt engineering** | 04 (system-prompts-sops) | Design agent instructions, define scope, avoid common mistakes |
| **3 Tool-calling agents** | 03 (ReAct), 04 (tool-descriptions, tool-results), examples/m04_tool_agents | Build agents that call tools; understand model decides vs app executes |
| **4 Context and memory** | 05, examples/m05_framework_memory | Budget context, summarise history, inject memory, retrieve from RAG |
| **5 Agentic design patterns** | 03, examples/m03_patterns | Implement routing, reflection, plan-execute and parallelisation |
| **6 Multi-agent applications** | 04 (multi-agent-prompts), examples/m04_multi_agent | Build supervisor/worker, graph, swarm; know when NOT to use multi-agent |
| **7 Security and guardrails** | 09, examples/m06_security | Inject-proof your agent, add IAM least privilege, use Bedrock Guardrails |
| **8 Prompt evaluation** | 09, examples/m09_evaluation | Write golden sets, run trajectory and LLM-judge evals, do A/B testing |
| **9 Cost-efficient AI** | 06, examples/m10_cost_exercise | Measure tokens, optimise prompts and tools, model-route, add caching |
| **10 Production on AWS** | 07, 08, 11, capstone | Deploy, observe and operate a production agent on Bedrock and Lambda |

### Zero-to-advanced milestones

| Stage | Study | You should be able to |
|---|---|---|
| 1. Understand the request | Module 00 | Identify the system prompt, tools, history, memory, retrieved context, user message and output that make up an agent request. |
| 2. Write clear prompts | Modules 01–02 | Turn a vague task into concise, testable instructions with the right role, constraints, examples, clarification behavior and output format. |
| 3. Add reasoning and actions | Module 03 | Choose between tool use, routing, planning, decomposition (least-to-most), bounded search (tree of thoughts), chaining and reflection; describe the loop, observations and stop condition. |
| 4. Design a dependable agent | Module 04 | Specify tool contracts, structured results, error recovery, human approval and bounded actions. |
| 5. Control context | Module 05 | Measure, select, retrieve, summarize and isolate context without losing task-critical facts or trust boundaries. |
| 6. Optimize with evidence | Module 06 | Reduce repeated prompt and context cost while checking quality, estimate cost per conversation and enforce limits. |
| 7. Implement on AWS | Modules 07–08 | Relate the design to Bedrock, AgentCore Memory and Runtime, then implement it with Strands or LangGraph. |
| 8. Evaluate and secure | Module 09 | Test prompt changes against a golden set and address injection, memory poisoning, permissions and consequential actions. |
| 9. Demonstrate the whole skill | Module 10 | Adapt a case study and explain the prompt choices, context flow, safeguards, evaluation results and cost assumptions. |

Use the [how-to guide](./how-to-use.md) to set up the offline-first workflow. For the capstone, pick a [case study](../10-case-studies/README.md), reproduce its offline checks, then propose one change and show both its quality result and measured or explicitly approximate cost impact.

## 00 Start here
1. [How to use this library and the learning paths](./how-to-use.md)
2. [Choose a prompt pattern for your scenario](./pattern-selector.md)
3. [Tokens 101: what you pay for (input, output, cache read and cache write)](./tokens-101.md) ▶
4. [Anatomy of an agent's prompt: system, tools, memory, history, retrieved data, user and output](./prompt-anatomy.md) ▶
5. [Prompt review checklist: review any agent prompt before it ships](./prompt-review-checklist.md)
6. [Self-assessment: five levels, ten scenarios and a graded capstone](./self-assessment.md)
7. [Glossary](../reference/glossary.md) and [troubleshooting by symptom](../reference/troubleshooting.md)

## 01 Foundations
1. [Be clear and direct: explain the reason behind each rule](../01-foundations/clarity-and-rules.md)
2. [Structure with delimiters and XML tags](../01-foundations/delimiters-xml.md) ▶
3. [Roles and system prompts](../01-foundations/roles-system-prompts.md)
4. [Output control: format, length, and why prefill is legacy](../01-foundations/output-control.md) ▶
5. [Reduce hallucinations: "I don't know" permission and quoting first](../01-foundations/uncertainty-and-grounding.md) ▶
6. [Inference parameters: temperature, top-p, max tokens and stop sequences](../01-foundations/inference-parameters.md)
7. [Model-specific guides: Claude and Nova differences](../01-foundations/model-specific-guides.md)

## 02 Core patterns, translated for agents
1. [Persona and audience persona → the agent's role](../02-core-patterns/persona-audience-persona.md)
2. [Question refinement → a clarify-before-act step](../02-core-patterns/question-refinement.md)
3. [Cognitive verifier → decomposition and planners](../02-core-patterns/cognitive-verifier.md)
4. [Flipped interaction → slot-filling agents](../02-core-patterns/flipped-interaction.md) ▶
5. [Template pattern → structured output schemas](../02-core-patterns/template-pattern.md) ▶
6. [Game play → engagement design (and its limits)](../02-core-patterns/game-play-engagement.md)
7. [Introducing new information → grounding and context windows](../02-core-patterns/introducing-new-information.md)

## 03 Reasoning and acting
1. [Zero-shot, one-shot and few-shot: how many examples to send](../03-reasoning-and-acting/zero-one-few-shot.md) ▶
2. [Few-shot prompting and tool-use examples](../03-reasoning-and-acting/few-shot-tool-use.md) ▶
3. [Chain of thought, extended thinking and adaptive thinking: what they cost](../03-reasoning-and-acting/chain-of-thought.md)
4. [Least-to-most prompting: solve the subproblems you generated](../03-reasoning-and-acting/least-to-most.md) ▶
5. [ReAct, the tool-calling loop (built by hand, then with a framework)](../03-reasoning-and-acting/react-tool-loop.md) ▶
6. [Prompt chaining](../03-reasoning-and-acting/prompt-chaining.md) ▶
7. [Plan-and-execute](../03-reasoning-and-acting/plan-and-execute.md)
8. [Reflection and self-critique](../03-reasoning-and-acting/reflection-self-critique.md)
9. [Tree of thoughts: search in code, prompts as generator and evaluator](../03-reasoning-and-acting/tree-of-thought.md) ▶
10. [Routing](../03-reasoning-and-acting/routing.md) ▶
11. [Self-consistency (and why it's expensive)](../03-reasoning-and-acting/self-consistency.md) ▶

## 04 Agentic prompt design
1. [Agent system prompts and SOPs: scope, rules and stop conditions](../04-agentic-prompt-design/system-prompts-sops.md)
2. [Writing tool descriptions (concise vs detailed `response_format`)](../04-agentic-prompt-design/tool-descriptions.md)
3. [Designing tool results: pagination, truncation and errors that steer](../04-agentic-prompt-design/tool-results-pagination-errors.md) ▶
4. [Structured output in agents](../04-agentic-prompt-design/structured-output-agents.md)
5. [Multi-agent prompts, and when not to use multi-agent](../04-agentic-prompt-design/multi-agent-prompts.md)
6. [Human in the loop: confirm before destructive actions](../04-agentic-prompt-design/human-confirmation.md) ▶
7. [Error recovery, retries and stopping conditions](../04-agentic-prompt-design/error-recovery-stopping.md) ▶
8. [Evaluator-gated agent actions](../04-agentic-prompt-design/llm-as-judge-evaluations.md) — see the full [LLM-as-judge evaluation lesson](../09-evaluation-and-safety/01-llm-as-judge.md).

## 05 Context engineering
1. [Context is a budget: measure it by section](../05-context-engineering/context-budget.md) ▶
2. [Write, select, compress, isolate](../05-context-engineering/write-select-compress-isolate.md) ▶
3. [Just-in-time retrieval: reference by ID, not by paste](../05-context-engineering/just-in-time-retrieval.md) ▶
4. [Compaction and summarization](../05-context-engineering/compaction-summarization.md) ▶
5. [Structured notes and memory outside the window](../05-context-engineering/structured-notes-memory.md) ▶
6. [Failure modes: poisoning, distraction, confusion and clash](../05-context-engineering/context-failure-modes.md)

## 06 Small prompts, small bills (the playbook)
1. [Summary table: 38 techniques with tags and effects to measure](../06-small-prompts-and-cost/00-summary.md)
2. [A. Write less (techniques 1–6)](../06-small-prompts-and-cost/a-write-less.md)
3. [B. Reuse instead of resend: caching (7–8)](../06-small-prompts-and-cost/b-reuse.md) ▶
4. [C. Send less: context hygiene (9–16)](../06-small-prompts-and-cost/c-context-hygiene.md)
5. [D. Spend tokens on the right model (17–20)](../06-small-prompts-and-cost/d-model-choice.md)
6. [E. Control output and thinking (21–24)](../06-small-prompts-and-cost/e-output-and-thinking.md)
7. [F. AgentCore Memory: keep memory prompts small (25–33)](../06-small-prompts-and-cost/f-agentcore-memory.md)
8. [G. AgentCore Runtime: avoid idle or runaway agents (34–38)](../06-small-prompts-and-cost/g-agentcore-runtime.md)
9. [Measure and decide without losing quality](../06-small-prompts-and-cost/measurement-and-decision.md)
10. [From prompt size to a customer cost estimate: cost per conversation, monthly range and enforced ceilings](../06-small-prompts-and-cost/customer-cost-estimate.md)

## 07 AWS
See the [AWS service guide index](../07-aws/README.md).

**Bedrock**
1. [Converse and CountTokens](../07-aws/bedrock/01-converse-and-counttokens.md)
2. [Prompt caching in depth](../07-aws/bedrock/02-prompt-caching.md) ▶
3. [Prompt Management and Prompt Optimization](../07-aws/bedrock/03-prompt-management-and-optimization.md)
4. [Models, RAG and Guardrails](../07-aws/bedrock/04-models-rag-and-guardrails.md)
5. [Prompt building for agentic RAG with Knowledge Bases](../07-aws/bedrock/05-agentic-rag-prompt-building.md) ▶
6. [RAG prompt-building best practices: a checklist from documents to answer](../07-aws/bedrock/06-rag-prompt-best-practices.md) ▶
7. [Multimodal prompting: images and documents](../07-aws/bedrock/07-multimodal-prompting.md) ▶
8. [Latency and streaming: time to first token](../07-aws/bedrock/08-latency-and-streaming.md) ▶

**AgentCore Memory**
1. [Concepts, strategies and retrieval](../07-aws/agentcore-memory/01-memory-fundamentals-and-retrieval.md)
2. [Event economics and safety](../07-aws/agentcore-memory/02-event-economics-and-safety.md)
3. [Strategies for user-facing agents, and memory in prompts](../07-aws/agentcore-memory/03-strategies-for-user-facing-agents.md) ▶
4. [Memory in practice: what a record looks like, tags in the prompt, direct access or Gateway](../07-aws/agentcore-memory/04-memory-in-the-prompt-and-through-gateway.md)

**AgentCore Runtime**
1. [Runtime cost and lifecycle](../07-aws/agentcore-runtime/01-runtime-cost-and-lifecycle.md)

**Gateway and Harness**
1. [Gateway tools, context and cost](../07-aws/agentcore-gateway-harness/01-gateway-and-harness.md)

**AgentCore Evaluations**
1. [On-demand, batch and online evaluation; CI quality gates](../07-aws/agentcore-evaluations/01-evaluations.md) ▶

**AgentCore Optimization**
1. [Improve a prompt with traces, recommendations and A/B tests](../07-aws/agentcore-optimization/01-optimization-loop.md) ▶

**AgentCore Policy**
1. [Which rules belong in the prompt and which at the gateway](../07-aws/agentcore-policy/01-policy-and-prompt-rules.md)

**Choosing a platform**
1. [Choosing the AWS layer: Harness, Runtime, Converse, Agents Classic and the AgentCore blocks](../07-aws/choosing-the-aws-layer.md)

## 08 Frameworks
- [Strands Agents guide](../08-frameworks/strands/guide.md) ▶ — concepts, prompts, tools, structured output, memory, context, caching, multi-agent, Runtime, usage and troubleshooting.
- [LangGraph and LangChain guide](../08-frameworks/langgraph/guide.md) ▶ — StateGraph, ReAct, `create_agent`, middleware, persistence, AgentCore integrations, Runtime and usage.
- [Strands vs LangGraph comparison](../08-frameworks/comparison.md) — concern-by-concern comparison and migration cheat-sheet.
- [When to use Strands and when to use LangGraph](../08-frameworks/choosing-a-framework.md) — decision questions, signals for each framework and a decision record.

## 09 Evaluation and safety
1. [LLM-as-judge](../09-evaluation-and-safety/01-llm-as-judge.md) ▶
2. [Regression tests and A/B tests for prompts](../09-evaluation-and-safety/02-regression-and-ab.md) ▶
3. [Golden datasets](../09-evaluation-and-safety/03-golden-datasets.md)
4. [Prompt injection and session-salted tags](../09-evaluation-and-safety/04-prompt-injection.md)
5. [Memory poisoning](../09-evaluation-and-safety/05-memory-poisoning.md) ▶
6. [Guardrails and least privilege](../09-evaluation-and-safety/06-guardrails-and-least-privilege.md)
7. [The prompt iteration loop: diagnose, change one thing, measure](../09-evaluation-and-safety/07-prompt-iteration-loop.md) ▶
8. [OWASP LLM risks mapped to this library](../reference/owasp-llm-risk-map.md)

## 10 Case studies
These offline-first cases use synthetic data, approximate token ledgers and scripted output replays. The replays validate contracts and harness behavior, not model quality or real AWS savings. Live AWS use is not authorized by these examples.
1. [Retail customer support with AgentCore Memory](../10-case-studies/01-retail-support.md)
2. [IT helpdesk ticket triage](../10-case-studies/02-it-helpdesk-triage.md)
3. [Insurance-claims document agent](../10-case-studies/03-insurance-claims.md)
4. [Travel booking assistant](../10-case-studies/04-travel-booking.md)
5. [SRE incident response with a large tool catalog](../10-case-studies/05-sre-incident-response.md)
6. [Policy Q&A over a Bedrock Knowledge Base](../10-case-studies/06-policy-qa.md)
7. [DevOps self-healing agent with an approval gate](../10-case-studies/07-devops-self-healing.md)

## 11 Production on AWS
See the [production guide index](../11-production/README.md).
1. [Essential vs optional services and reference architectures](../11-production/01-architecture.md)
2. [Lambda deployment for a Strands or LangGraph agent](../11-production/02-lambda-deployment.md)
3. [AgentCore Runtime deployment](../11-production/03-agentcore-runtime.md)
4. [Observability: tracing, dashboards and cost alarms](../11-production/04-observability.md)
5. [CDK reference stack (synth only)](../11-production/05-cdk-reference.md)
6. [Coding, performance and security best practices for Bedrock, AgentCore Runtime and AgentCore Memory](../11-production/06-aws-best-practices.md) ▶

## Capstone: Agentic AI Travel and Workforce Coordination Platform
Start with the [capstone README](../../capstone/README.md), follow the [eight-step walkthrough](../../capstone/WALKTHROUGH.md), then [deploy it](../../capstone/DEPLOY.md) in a sandbox account.
It integrates routing, chaining, validated extraction, plan-and-execute, tool calls through AgentCore Gateway, human approval, memory in AgentCore Memory, trajectory evaluation and cost tracking, in both Strands and LangGraph, hosted on AgentCore Runtime.

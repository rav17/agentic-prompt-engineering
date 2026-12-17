# Repository assessment

An audit of this library as a learner would meet it, kept current with each improvement pass. It records what the workspace covers, what the latest pass changed, what remains open, and where every requested deliverable lives. Date of this revision: 2026-12-18.

## What the workspace is

| Part | Role | Treatment |
|---|---|---|
| This library (`prompt-engineering-library/`) | The learning resource: modules 00–11, runnable offline `examples/`, generated `templates/`, `evals/`, token/cost `tools/`, the Strands + LangGraph `capstone/` and `workforce/`, tests, and `docs/reference/` | Primary edit surface |
| `learning materials/` (workspace root) | Copyrighted course transcripts, videos and a PDF that the lessons paraphrase | Reference input only; never edited or quoted verbatim |
| `CapstoneDeploy/` (workspace root) | Deployment workspace for the capstone: AgentCore CLI/CDK app, deploy logs, support case | Audit-only; findings below |
| Root `library-creation-prompt.md`, `library-improvement-prompt.md` | Master prompts that built and audited the library, including the binding operating rules | Maintainer background |

The operating rules stay binding for every change: AWS claims trace to cited sources, numbers are tool-generated and labeled **approx.** or **real**, examples run offline against mocks by default, and nothing is claimed tested unless it was executed and recorded in the [verification log](./verification-log.md).

## Coverage matrix

Coverage quality is judged from a beginner walkthrough in curriculum order, plus the checklist the audit brief supplied. "Strong" means a lesson exists, teaches the topic with templates and bad-to-good examples, and states when not to use the technique.

### Fundamentals

| Topic | Covered where | Quality |
|---|---|---|
| What prompt engineering is; how models read prompts | [Prompt anatomy](../00-start-here/prompt-anatomy.md), [tokens 101](../00-start-here/tokens-101.md) | Strong |
| System/developer/user instruction layers | [Roles and system prompts](../01-foundations/roles-system-prompts.md), [Converse and CountTokens](../07-aws/bedrock/01-converse-and-counttokens.md) | Strong |
| Context, instructions, input data, expected output | [Prompt anatomy](../00-start-here/prompt-anatomy.md) | Strong |
| Tokens, context windows, limits | [Tokens 101](../00-start-here/tokens-101.md), [context budget](../05-context-engineering/context-budget.md) | Strong |
| Zero-/one-/few-shot | [Zero, one and few shot](../03-reasoning-and-acting/zero-one-few-shot.md), [few-shot tool use](../03-reasoning-and-acting/few-shot-tool-use.md) | Strong |
| Role and audience personas | [Persona and audience persona](../02-core-patterns/persona-audience-persona.md) | Strong |
| Clarity, constraints, delimiters, ambiguity handling | [Clarity and rules](../01-foundations/clarity-and-rules.md), [delimiters and XML](../01-foundations/delimiters-xml.md), [uncertainty and grounding](../01-foundations/uncertainty-and-grounding.md) | Strong |
| Output formatting and structured responses | [Output control](../01-foundations/output-control.md), [structured output in agents](../04-agentic-prompt-design/structured-output-agents.md) | Strong |
| Inference parameters (temperature, top-p, top-k, max tokens) | [Inference parameters](../01-foundations/inference-parameters.md) | Strong |

### Reasoning and acting techniques

| Topic | Covered where | Quality |
|---|---|---|
| Chain of thought (incl. modern thinking modes and their cost) | [Chain of thought](../03-reasoning-and-acting/chain-of-thought.md) | Strong |
| Least-to-most / decomposition prompting | [Least-to-most prompting](../03-reasoning-and-acting/least-to-most.md) | Strong (added in this pass; previously missing) |
| Self-consistency | [Self-consistency](../03-reasoning-and-acting/self-consistency.md) | Strong |
| ReAct / tool loop | [ReAct and the tool-calling loop](../03-reasoning-and-acting/react-tool-loop.md) | Strong |
| Plan-and-execute | [Plan-and-execute](../03-reasoning-and-acting/plan-and-execute.md) | Strong |
| Tree of thoughts (concept, with an honest "experimental" label) | [Tree of thoughts](../03-reasoning-and-acting/tree-of-thought.md) | Strong (added in this pass; previously missing) |
| Reflection and self-critique | [Reflection and self-critique](../03-reasoning-and-acting/reflection-self-critique.md) | Strong |
| Prompt chaining | [Prompt chaining](../03-reasoning-and-acting/prompt-chaining.md) | Strong |
| Routing | [Routing](../03-reasoning-and-acting/routing.md) | Strong |
| Meta-prompting | [Prompt iteration loop](../09-evaluation-and-safety/07-prompt-iteration-loop.md) and the [glossary entry](./glossary.md) | Partial by design: taught as one technique inside the iteration loop, not as a standalone lesson. Acceptable because the standalone AWS services (Prompt Optimization, Recommendations) also cover it |
| RAG prompting (grounding, citations, abstention, conflicts) | [Agentic RAG prompt building](../07-aws/bedrock/05-agentic-rag-prompt-building.md), [RAG prompt best practices](../07-aws/bedrock/06-rag-prompt-best-practices.md) | Strong |
| Multimodal prompting | [Multimodal prompting](../07-aws/bedrock/07-multimodal-prompting.md) | Strong |
| Prompt optimization and iteration | [Prompt iteration loop](../09-evaluation-and-safety/07-prompt-iteration-loop.md), [optimization loop](../07-aws/agentcore-optimization/01-optimization-loop.md) | Strong |

Every technique lesson states when not to use it; the [pattern selector](../00-start-here/pattern-selector.md) routes a scenario to a starting technique.

### Production prompt design

| Topic | Covered where | Quality |
|---|---|---|
| Role + task + context + constraints + output format | All module 01 lessons; seven ready templates in [agent templates](./agent-templates.md) | Strong |
| XML, Markdown and JSON structuring | [Delimiters and XML](../01-foundations/delimiters-xml.md), [template pattern](../02-core-patterns/template-pattern.md) | Strong |
| Few-shot patterns incl. intermediate steps | [Few-shot tool use](../03-reasoning-and-acting/few-shot-tool-use.md) | Strong |
| Guardrail-based prompting | [Guardrails and least privilege](../09-evaluation-and-safety/06-guardrails-and-least-privilege.md), [models, RAG and Guardrails](../07-aws/bedrock/04-models-rag-and-guardrails.md) | Strong |
| Input/output validation | [Output control](../01-foundations/output-control.md), [structured output in agents](../04-agentic-prompt-design/structured-output-agents.md) | Strong |
| Prompt injection and untrusted input | [Prompt injection and session-salted tags](../09-evaluation-and-safety/04-prompt-injection.md), [context failure modes](../05-context-engineering/context-failure-modes.md) | Strong |
| Error handling, fallbacks, retries, stop conditions | [Error recovery, retries and stopping](../04-agentic-prompt-design/error-recovery-stopping.md) | Strong |
| Reusable templates and versioning | `templates/` (generated from lessons), [Prompt Management and Optimization](../07-aws/bedrock/03-prompt-management-and-optimization.md), [configuration bundles](../07-aws/agentcore-optimization/01-optimization-loop.md) | Strong |

### AWS Generative AI and agentic AI

| Topic | Covered where | Quality |
|---|---|---|
| Bedrock models and model-specific prompting | [Model-specific guides](../01-foundations/model-specific-guides.md), [models, RAG and Guardrails](../07-aws/bedrock/04-models-rag-and-guardrails.md) | Strong |
| Converse API, CountTokens, inference parameters | [Converse and CountTokens](../07-aws/bedrock/01-converse-and-counttokens.md) | Strong |
| Context-window management, prompt caching | [Prompt caching in depth](../07-aws/bedrock/02-prompt-caching.md), module 05 | Strong |
| Structured JSON generation | [structured output in agents](../04-agentic-prompt-design/structured-output-agents.md) | Strong |
| Guardrails for Amazon Bedrock | [models, RAG and Guardrails](../07-aws/bedrock/04-models-rag-and-guardrails.md) | Strong |
| Prompt Management, versions, variables, optimization | [Prompt Management and Optimization](../07-aws/bedrock/03-prompt-management-and-optimization.md) | Strong |
| Bedrock Agents (classic) vs AgentCore; choosing a layer | [Choosing the AWS layer](../07-aws/choosing-the-aws-layer.md) | Strong |
| AgentCore Memory | Four lessons under [agentcore-memory](../07-aws/agentcore-memory/01-memory-fundamentals-and-retrieval.md) | Strong |
| AgentCore Runtime, Gateway/Harness, Evaluations, Optimization, Policy | Lessons under `docs/07-aws/` | Strong |
| Agent instructions, tool selection, planning, context, memory, handoffs, HITL, multi-agent | Module 04 lessons, [multi-agent prompts](../04-agentic-prompt-design/multi-agent-prompts.md), [human confirmation](../04-agentic-prompt-design/human-confirmation.md) | Strong |
| Strands Agents SDK | [Strands guide](../08-frameworks/strands/guide.md) | Strong |
| LangGraph / LangChain | [LangGraph guide](../08-frameworks/langgraph/guide.md), [comparison](../08-frameworks/comparison.md) | Strong |
| Production deployment, observability, CDK | Module 11 lessons, [capstone DEPLOY](../../capstone/DEPLOY.md) | Strong |

### Evaluation, safety and cost

| Topic | Covered where | Quality |
|---|---|---|
| Golden datasets, regression and A/B tests | Module 09 lessons, `evals/` | Strong |
| LLM-as-judge and its failure modes | [LLM-as-judge](../09-evaluation-and-safety/01-llm-as-judge.md) | Strong |
| Injection, memory poisoning, least privilege | Module 09 lessons | Strong |
| Cost versus quality, latency, token budgets | Module 06, [customer cost estimate](../06-small-prompts-and-cost/customer-cost-estimate.md), [latency and streaming](../07-aws/bedrock/08-latency-and-streaming.md) | Strong |
| OWASP LLM risk mapping | [OWASP risk map](./owasp-llm-risk-map.md) | Partial: the 2026 edition details remain unverified (open question Q14) |

### Real-world examples

The audit brief named five canonical scenarios. They map to the seven case studies as follows.

| Requested scenario | Where it lives | Quality |
|---|---|---|
| Customer support assistant (role/context/constraints, few-shot, JSON, ambiguity, injection defense) | [Retail support case study](../10-case-studies/01-retail-support.md) | Strong |
| AWS infrastructure troubleshooting agent (log analysis, RCA, structured incident report) | [SRE incident-response case study](../10-case-studies/05-sre-incident-response.md), [AWS Operations Agent template](./agent-templates.md) | Strong |
| DevOps self-healing agent (alert → plan → approval → execute → validate) | [DevOps self-healing case study](../10-case-studies/07-devops-self-healing.md), with the staged `diagnose → plan → await_approval` contract, an approval gate bound to exact plan arguments, rollback in the plan artifact and a validation exercise | Strong (added in this pass; previously Partial) |
| Multi-agent Strands application (supervisor, research, execution, validation agents) | `workforce/` supervisor and specialists, [multi-agent prompts](../04-agentic-prompt-design/multi-agent-prompts.md), orchestrator/worker templates, `examples/m04_multi_agent` | Strong |
| RAG knowledge assistant (context injection, grounding, citations, abstention) | [Policy Q&A case study](../10-case-studies/06-policy-qa.md) | Strong |

Each case study follows a fixed ten-section format whose naive and optimized prompts are the exact files the evals and token ledgers use; tests keep the pages, prompts, ledgers and price figures consistent.

## Requested deliverables and where they live

The audit brief suggested several filenames. They map to existing files rather than duplicates:

| Requested file | Actual location |
|---|---|
| `README.md` (repo introduction and roadmap) | Workspace-root `README.md` (new in this pass) and this library's [README](../../README.md) |
| `docs/LEARNING_PATH.md` | [Curriculum and learning paths](../00-start-here/curriculum.md) plus [how to use](../00-start-here/how-to-use.md) |
| `docs/REPOSITORY_ASSESSMENT.md` | This file, kept under `docs/reference/` with the other audit documents |
| `docs/PROMPT_ENGINEERING_BEST_PRACTICES.md` | Module 01–06 lessons, the [pattern selector](../00-start-here/pattern-selector.md), the [prompt review checklist](../00-start-here/prompt-review-checklist.md) and [AWS best practices](../11-production/06-aws-best-practices.md) |
| `docs/AWS_PROMPT_ENGINEERING.md` | The [AWS module index](../07-aws/README.md) |
| `docs/PROMPT_OPTIMIZATION.md` | [Prompt iteration loop](../09-evaluation-and-safety/07-prompt-iteration-loop.md), [Bedrock Prompt Management and Optimization](../07-aws/bedrock/03-prompt-management-and-optimization.md), [AgentCore optimization loop](../07-aws/agentcore-optimization/01-optimization-loop.md) and module 09 |
| `docs/REAL_WORLD_EXAMPLES.md` | The [case-study index](../10-case-studies/README.md) and the capstone |

## Changes made in this pass (2026-12-18)

1. Added [least-to-most prompting](../03-reasoning-and-acting/least-to-most.md), closing the only missing reasoning technique, with decompose/solve templates, a runnable ladder validator and solver harness, cost analysis and a "when not to use" section.
2. Added [tree of thoughts](../03-reasoning-and-acting/tree-of-thought.md) as an explicitly experimental technique, teaching the production-ready reading (code owns the search; prompts generate and score candidates) with a runnable budgeted search and miss-is-an-answer outcome.
3. Registered both lessons in the [curriculum](../00-start-here/curriculum.md) (module 03 now has 11 lessons), added glossary entries for both terms, and added pattern-selector rows routing "harder-than-example tasks" and "small scoreable search spaces" to them.
4. Regenerated `templates/` from the lessons (40 files, two new template pages).
5. Added this assessment document and linked it from the library README's project map.
6. Added the workspace-root `README.md` orienting a visitor across the library, the learning materials, `CapstoneDeploy/` and the master prompts.
7. Recorded the two research-paper citations with fetch dates in `CITATIONS.md` and this pass's runs in the [verification log](./verification-log.md).
8. Added the [DevOps self-healing case study](../10-case-studies/07-devops-self-healing.md) as the seventh case study, closing roadmap item R2: staged diagnose/plan/await-approval contract, read-only diagnosis surface, a plan artifact with rollback, and execution plus validation outside the prompt behind an approval bound to exact arguments. Its prompt pair, JSONL fixture and ledger specs are wired into the case-study, prompt-parity, ledger-parity and price-parity tests; the curriculum, both case-study indexes and the library README now count seven cases. `CONTRIBUTING.md` also documents the case-study template and blesses an optional **At a glance** opener for scanability.
9. Verified two remaining secondary-source claims against primary pages: the [OWASP risk map](./owasp-llm-risk-map.md) now cites OWASP's own LLM01:2025 Prompt Injection page for the 2025 numbering (and warns that OWASP's bare-number URLs serve the 2023-24 edition), and the [multimodal lesson](../07-aws/bedrock/07-multimodal-prompting.md) gained a Nova specifics section from Amazon's Nova vision and Nova 2 multimodal guides (payload limits, S3 sources, video formats and sampling, prompt placement, system-versus-user instructions, 0 to 1,000 bounding boxes, per-task inference settings). Open questions Q14 (partly) and Q18 (fully) were updated, and the owner's decision to skip live testing was recorded against roadmap item R1.
10. Introduced **Lesson Template v2** in `CONTRIBUTING.md`: the ten enforced sections keep their numbers and keyword-bearing titles, and each section gains a fixed internal structure that front-loads orientation - an `In one sentence` takeaway opening section 1 and an `At a glance` table opening section 2 (mechanism, inputs, output, use when, skip when, cost shape), plus tightened rules for the bad-to-good "What changed" list, Runnable/Illustrative snippet labeling and one-line pitfalls. `how-to-use.md` now teaches learners the two orientation aids, and the [self-consistency lesson](../03-reasoning-and-acting/self-consistency.md) is retrofit as the reference implementation.
11. Spread Template v2's two orientation aids across the ten highest-traffic foundation lessons: five in Module 01 (clarity-and-rules, roles-system-prompts, output-control, uncertainty-and-grounding, inference-parameters), two in Module 02 (persona-audience-persona, flipped-interaction) and three in Module 03 (chain-of-thought, react-tool-loop, routing). Each gained the `In one sentence` takeaway and a lesson-specific `At a glance` table derived from its own mechanics; headings, Section 3 templates, runnable snippets and quizzes are untouched, so the enforced tests keep passing unchanged.
12. Extended Template v2's Section 3 with a required **Where this template sits in the full request** note, and added tailored notes to all eleven v2 lessons. Each note states which request part the block fills (system prompt, latest user message, tool configuration, or a request-side setting such as `inferenceConfig`), what precedes and follows it, and one prefix or caching consequence. `how-to-use.md` teaches learners to read the note before copying.
13. Finished the Template v2 rollout across modules 01 to 05: the remaining 28 lessons (2 in Module 01, 5 in Module 02, 7 in Module 03, 8 in Module 04 and 6 in Module 05) gained the takeaway, a lesson-specific `At a glance` table and a tailored placement note, so all 39 lessons in those modules now carry all three pieces. Each addition was written after reading that lesson, so the notes name the real request parts (for example that the tool-results templates are the tool return value and not prompt text, and that the model-profile template is configuration and not prompt text). The sweep also repaired two defects from the earlier retrofits: the takeaway line and the table sat directly against the next paragraph, which Markdown would merge, and a few doubled apostrophes. `tests/test_lesson_v2.py` now enforces the three pieces and the spacing for every lesson in those modules, and the judge bridge lesson's unfilled token placeholders were replaced with tool-computed counts.

14. Completed the Template v2 rollout across every ten-section page. The other 52 pages (00-start-here 2, 06 playbook 9, 07-aws 17, 08-frameworks 4, 09-evaluation-and-safety 7, 11-production 6 and the seven case studies) were each read first, then given what fits them: the 45 template lessons gained the takeaway, an At a glance table and a placement note, with the seven 07-aws pages that already had a topic table keeping it and gaining only the takeaway and the note, and six case studies gained an At a glance table at the start of section 3 (the self-healing case study already had one). The placement notes say plainly when a "template" is not prompt text: cost estimates, routing tables, lifecycle YAML, design records, deployment and monitoring specifications and test data are documents or configuration, and the notes name the request part each one actually shapes. `tests/test_lesson_v2.py` now covers all 91 ten-section pages, with the right requirement for each kind.
## CapstoneDeploy audit findings (reported, not modified)

- No credentials, tokens or passwords were found in the deployment workspace. `agentcore/.env.local` contains only comments; `scripts/get_token.py` reads passwords through a secrets helper at run time, not from a file.
- Account-scoped identifiers are present and should be scrubbed before any external sharing: the AWS account number appears in `agentcore/aws-targets.json`, `agentcore/agentcore.json`, `target.json`, `SUPPORT-CASE.md` and both deploy logs; a Cognito user-pool id and client id appear in `authorizer.json` and `agentcore/agentcore.json`; deploy logs contain CloudFormation stack ARNs and a request id.
- `created-resources.json` records that all deployed resources were deleted on 2026-12-17, with the CDK toolkit stack kept; the AgentCore Memory enablement block that stopped the Runtime/Memory deployment steps is documented in `SUPPORT-CASE.md`.
- `npm-local.log` reports 10 vulnerabilities (6 moderate, 4 high) from the CDK app's dependency install. Run `npm audit fix` in `CapstoneDeploy/agentcore/cdk` before reuse; the lockfile was committed with the vulnerable versions.
- Compiled `dist/` files and `__pycache__` byte-cache sit next to sources; harmless locally, but exclude them from any published copy.

## Remaining roadmap

| ID | Item | Priority | Note |
|---|---|---|---|
| R1 | ~~Live Gate 4 verification: cache-hit ratios, CountTokens per model, real-versus-approximate token error, Memory extraction latency/record counts~~ | Skipped | The repository owner decided on 2026-12-18 to skip live testing. Open questions Q1-Q4 stay open; the ledgers keep their approx. labels and the honest-claims wording unchanged |
| R2 | ~~A dedicated self-healing DevOps case study~~ | Completed | Closed in the same pass: [DevOps self-healing agent with an approval gate](../10-case-studies/07-devops-self-healing.md), with its prompt pair, ledger specs and offline eval fixture wired into the case-study tests |
| R3 | AgentCore Memory account enablement, then the Runtime and Memory deployment steps of the capstone | High (blocked) | Blocked outside the repository: an account-level `CreateMemory` refusal documented in `SUPPORT-CASE.md` and [capstone DEPLOY](../../capstone/DEPLOY.md) |
| R4 | ~~Re-verify the OWASP LLM Top 10 2026 edition against OWASP's own pages~~ | Mostly resolved | OWASP's LLM01:2025 page was fetched on 2026-12-18 and the risk map now cites it for the 2025 numbering, plus the bare-number 2023-24 pages as a numbering-varies warning. The reported 2026 edition is still not served by OWASP, so its details stay unverified (open question Q14) |
| R5 | ~~Fetch Amazon Nova multimodal prompting guidance~~ | Completed | The Nova vision pages and the Nova 2 multimodal guide were fetched on 2026-12-18 and folded into the multimodal lesson; open question Q18 is closed |
| R6 | Scrub `CapstoneDeploy/` identifiers and refresh its npm dependencies if that workspace is ever published | Low | Findings above; the folder is otherwise frozen |

## Scorecard

Ratings reflect the repository as it stands after this pass, with the pre-pass value in parentheses where the pass changed it.

| Dimension | Rating (1–5) |
|---|---|
| Beginner friendliness | 5 (4.5) — entry pages, first-hour path, self-assessment; root-level orientation was missing until this pass |
| Concept clarity | 5 — every technique states what, why, how, and when not to use it |
| Prompt-engineering technique coverage | 5 (4.5) — least-to-most and tree-of-thought closed the last two technique gaps |
| Advanced prompting techniques | 5 — reasoning family, context engineering, caching, evaluation and optimization loops |
| Practical examples | 5 — runnable offline examples per module, generated templates, seven case studies with prompts, ledgers and eval fixtures |
| AWS integration | 5 — Bedrock, AgentCore services, Strands and LangGraph guides, production module; live-run limits are honestly labeled |
| Agentic AI relevance | 5 (4.5) — module 04, the capstone in two frameworks, the workforce multi-agent app, and the staged self-healing case study |
| Documentation quality | 5 — consistent lesson template (v2: one-sentence takeaway plus At a glance orientation), validated links, dated sources, glossary and troubleshooting |
| Hands-on learning | 5 — offline-first runnable examples with tests; live AWS opt-in |
| Overall learning experience | 5 (4.5) |

Honest limits: offline evals replay scripted outputs and validate contracts, not model quality; token counts are approximate unless a CountTokens run is labeled real; and the live AWS claims stop at what the verification log records.

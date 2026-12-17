# Open questions

These items are not verified, or need a decision. Each one names the lessons it affects. Close an item by moving it to [verification-log.md](./verification-log.md) with the evidence.

## Needs live verification (Gate 4)

| ID | Question | Affects | Plan |
|---|---|---|---|
| Q1 | Real cache-hit ratios with `CacheConfig(strategy="auto")` across a multi-turn Strands loop. | 06-B, case study 1 | Live run with a spend cap, reading `cacheReadInputTokens` and `cacheWriteInputTokens`. |
| Q2 | Does CountTokens on `bedrock-runtime` work for the chosen Claude model in the chosen Region, or is `bedrock-mantle` needed? | tools/token_budget.py live mode | One free CountTokens call per model. |
| Q3 | Real token counts vs the offline approximation (chars/4) for this library's prompts. | All ledgers labeled "approx." | Free CountTokens calls; publish the error percentage. |
| Q4 | Memory long-term extraction latency and the record count produced per session for the summary and preference strategies. | 07-agentcore-memory, case studies 1 and 4 | Live run, then delete the memory resource with `python -m tools.cleanup --delete --yes` (it has the ownership tag from `examples/m05_agentcore_memory/config.py`). |

## Not verified in research

| ID | Item | Affects | Current handling |
|---|---|---|---|
| Q5 | Bedrock Prompt Optimization (`OptimizePrompt`) pricing and limits. **Resolved 2026-12-13:** the AWS pricing page bills the simple optimizer on input prompt tokens plus optimized prompt tokens at $0.03 per 1,000 tokens, and bills Advanced Prompt Optimization as on-demand standard-tier tokens by formula. The docs page gives a model eligibility table and "about 1k tokens or less" guidance. Rates can change. | 06-A5, 07-bedrock | Link to the docs and say "check current pricing". |
| Q6 | Intelligent Prompt Routing: the supported model families. **Partly resolved 2026-12-13:** AWS's routing page lists Amazon Nova Lite and Pro and three Meta Llama models, routes within one model family, and does not list Claude. The Bedrock pricing page (fetched the same day) still describes Claude 3.5 Sonnet and Claude 3 Haiku routing as an example, so the two AWS pages disagree. Check the console for the current router list. | 06-D18 | Link to the docs and show the concept with a custom router. |
| Q7 | Guardrails text-unit size and price. **Resolved 2026-12-13 (rates can change):** a text unit is up to 1,000 characters (5,600 characters bill as 6 units). The pricing page's worked examples imply $0.15 per 1,000 text units each for content filters and denied topics, $0.10 for sensitive-information filters and $0.17 for Automated Reasoning checks. Check the pricing page for the full filter table. | 06-C16 | Read from the Price List if present, otherwise link. |
| Q8 | The Strands `"agentic"` context-manager preset is experimental, and its extra token cost is not measured. | 08-strands context lesson | Mark it experimental and show `"auto"` as the default. |
| Q9 | LangSmith tracing page and an AgentCore + LangGraph ADOT walkthrough. | 08-langgraph observability | Use the generic AgentCore observability env-var setup. |
| Q10 | `AgentCoreMemoryStore` namespace semantics beyond the 2-tuple `put` and the `search` prefix. | 08-langgraph memory | Show only the verified calls. |
| Q11 | The Harness built-in tool set token size ("about 3,000 input tokens per request") is a doc statement and was not measured. | 07-gateway-harness | Quote it as the doc's figure, with a link. |
| Q12 | The Runtime pricing table lists only v2 rates, but the Price List still has v1 rates. It isn't documented which existing runtimes (if any) still bill at v1. | 07-agentcore-runtime, `cost_model.py` | Default to `consumption_v2_arm` and link to the pricing page. |
| Q13 | `GenAIPricesEstimator` (Strands) uses third-party bundled prices. It wasn't checked whether they match the AWS Price List for Bedrock models. | 08-strands metrics lesson | Mention it as an option; compute the library's numbers with `tools/cost_model.py`. |

| Q14 | The OWASP Top 10 for LLM Applications: a secondary source reports a 2026 edition (published 2026-08-04) with a different order and the entry System Prompt Leakage renamed Hidden Context Exposure. **Partly resolved 2026-12-18:** OWASP's own LLM01:2025 Prompt Injection page was fetched and confirms the 2025 edition numbering and the injection mitigations the library teaches; OWASP's bare-number URLs still serve the 2023-24 edition (LLM07 Insecure Plugin Design, LLM10 Model Theft), so numbers vary by URL on OWASP's own site. The reported 2026 edition is still not served by OWASP's pages. | `docs/reference/owasp-llm-risk-map.md` | Map by risk name, not number, cite the fetched OWASP primary page for the 2025 numbering, and keep the 2026 details marked unverified until OWASP serves them. |
| Q15 | AgentCore Policy: the exact denial error a gateway returns, and the Cedar or Dogwood text for the plain-English rules in the lesson, were not fetched or run. | `docs/07-aws/agentcore-policy/01-policy-and-prompt-rules.md` | The lesson shows plain-English rules and an illustrative adapter only. Verify against a deployed gateway in a sandbox account. |
| Q16 | AgentCore Optimization pricing and the exact Recommendations quotas were not checked. | `docs/07-aws/agentcore-optimization/01-optimization-loop.md` | The lesson quotes no prices and links the pricing page. |

| Q17 | **Partly resolved 2026-12-17.** A live run confirmed the Gateway's response shape for a Lambda tool, the `workforce___` tool names, HTTP 401 without a token, and `sub` and `cognito:groups` in a Cognito access token (with no `aud`). It found and fixed an MCP protocol version mismatch. Still open: the HTTP status of a Policy denial, the environment variable names the CLI injects into a Runtime, and the whole Runtime and Memory path, because `CreateMemory` was refused for that account (see `capstone/DEPLOY.md`). | `capstone/aws/`, `capstone/DEPLOY.md` | The client parses the documented MCP shape and maps 403 to `not_allowed`; `CAPSTONE_*` variables override injected names. Run it in a sandbox and record the differences. |
| Q18 | Multimodal guidance for Amazon Nova. **Resolved 2026-12-18:** the Nova vision-understanding and vision-techniques pages and the Nova 2 multimodal prompting page were fetched and folded into the lesson (payload limits, S3 URIs, video formats and sampling, prompt placement and system-versus-user instructions, 0 to 1,000 bounding boxes, per-task inference settings). The visual-token formula in the lesson remains Anthropic's, and it is labeled as such. | `docs/07-aws/bedrock/07-multimodal-prompting.md` | Closed; the lesson now cites Nova's own guidance with fetch dates. |
| Q19 | Streaming through AgentCore Runtime (an async-generator entry point) was confirmed from the installed SDK source only, and live streaming is refused by `tools/live_budget.py`. | `docs/07-aws/bedrock/08-latency-and-streaming.md` | Marked illustrative. Time a live stream in a sandbox with your own client. |

## Decisions made during Phase 1

| ID | Decision | Reason |
|---|---|---|
| D8 | Live-mode environment variables are prefixed: `PEL_LIVE`, `PEL_MODEL_ID`, `PEL_SMALL_MODEL_ID` and `PEL_MEMORY_ID`, plus the standard `AWS_REGION` and `AWS_PROFILE`. They replace the `LIVE_AWS`, `MODEL_ID` and `SMALL_MODEL_ID` names in the original brief. | Unprefixed names such as `MODEL_ID` often collide with other tools' settings. |
| D9 | One fake Bedrock runtime client serves raw boto3, Strands and LangChain, instead of a separate fake model per framework. | The real frameworks build the real request, so offline token counts reflect what each framework actually sends. |
| D10 | Offline eval outputs in `evals/datasets/*.jsonl` are hand-written (`scripted`), not recorded from a model. Offline pass rates prove only that the harness works. | Honesty: quality claims need `--live` runs, which wait for Gate 4. |
| D11 | CLI entry points load a local `.env` without overriding exported variables, but live AWS use still requires `PEL_LIVE=1`. | Keep offline the default and avoid silently replacing the caller's environment. |

## Decisions needed at Gate 1

| ID | Decision | Proposal |
|---|---|---|
| D1 | Repo location | `Prompt Engineering\prompt-engineering-library\`, with a local `git init` (no remote push). |
| D2 | Licenses | MIT for code, CC BY 4.0 for docs. |
| D3 | Playbook layout | 7 grouped pages (A–G), with each of the 38 techniques as an anchored section, instead of 38 separate pages. |
| D4 | Example scope | Runnable examples only where a lesson has behavior to show (~40 folders), each with an offline mock test. |
| D5 | Price source | `tools/fetch_prices.py` reads the AWS Price List (us-east-1) and writes `tools/pricing.yaml`. |
| D6 | Token counts | Offline: approximate (chars/4, labeled **approx.**). Live (after Gate 4): CountTokens (free), labeled **real**. |
| D7 | Authoring | Phases 2–4 are drafted by parallel sub-agents that share a style guide, lesson template and this fact base. Every page is reviewed, link-checked and snippet-run before Gate 3. |

## Raised during lesson revision (2026-12-13)

| ID | Item | Status |
|---|---|---|
| R1 | The Bedrock tool-use page (`tool-use.html`) could not be fetched as text. The `toolUse`, `toolResult`, `toolUseId` and `stopReason: tool_use` details in the ReAct lesson were confirmed from search excerpts of the AWS Converse function-calling sample, not from the full page. | Re-verify the field names against the full documentation page and the installed boto3 shapes. |
| R2 | **Mostly resolved 2026-12-13.** Source lines marked "carried over; not re-fetched" were re-checked for 16 distinct pages (LangChain agents, structured output, multi-agent, test and LangGraph graph API; Strands Bedrock provider; Bedrock prompt caching, prompt-engineering guidelines, count tokens and Guardrails prompt-attack; AgentCore Memory overview and types; Anthropic context engineering, tool-design and prompting best practices; the ReAct abstract). 86 lines now say what each fetch confirmed. Each fetch confirms the page exists and covers the named topics, not every sentence a lesson draws from it. | Still not re-fetched: the Pydantic docs and library-internal references. The Anthropic prompting-best-practices page was fetched later (see R3). |
| R3 | **Resolved 2026-12-13.** The "put long material first, the question last" ordering was carried over from an earlier draft and the page returned no text for the phrase I first searched. A later fetch found the "Long context prompting" section of Anthropic's prompting best practices: for inputs of about 20,000 tokens or more, put long-form data at the top, above the query, instructions and examples, and the query at the end. It says queries at the end can improve response quality by up to 30 percent in tests. | The 30 percent figure is Anthropic's own claim and is quoted only as a claim. The lessons now scope the advice to long inputs. Test the effect on your own task. |
| R4 | The `docs/01-foundations` lessons rewritten by background workers (`inference-parameters`, `model-specific-guides`, `uncertainty-and-grounding`) cite several pages as "checked 2026-12-13". On 2026-12-13 I re-fetched and confirmed: the Claude temperature and top-p defaults and the one-not-both warning for Sonnet 4.5 and Haiku 4.5; the Nova 2 high-effort limits on temperature, top-p and max tokens; reasoning tokens billed as output on Nova 2; and prefill being unsupported from Claude 4.6. Other citations in those lessons were not independently re-checked. | Re-fetch the remaining cited pages before the content review gate.. On 2026-12-13 I also re-fetched the AWS extended-thinking and adaptive-thinking pages and confirmed: the 1,024-token minimum budget, `budget_tokens` below `max_tokens`, thinking billed as output, thinking incompatible with temperature, top-p and top-k on Claude, and adaptive thinking on by default on Claude 5 and later. The chain-of-thought lesson had cited an overview page that does not cover thinking budgets; it now cites these two pages. |
| R5 | The synthetic eight-section store policy used for token figures in `introducing-new-information.md` is invented for teaching. Its token counts show the shape of select-versus-paste, not a real product's size. | Replace with a measured example if a real document is approved for use. |
| R6 | **Resolved 2026-12-13: dollar figures in lesson prose.** The original build brief (operating rule 2) said no dollar amounts in prose, but `customer-cost-estimate`, the six case studies and `pattern-selector` teach with worked figures. Decision taken: keep them, treat them as dated outputs of repo commands, and enforce it in `tests/test_doc_prices.py` (snapshot date on every page that quotes prices, no price figures on unlisted pages, case-study figures must equal the tools' output). `CONTRIBUTING.md` now states this rule. | The original brief is unchanged. If the owner prefers to remove the figures instead, delete the pages from `PRICE_DOCS` and strip the figures; the test then forbids them. |

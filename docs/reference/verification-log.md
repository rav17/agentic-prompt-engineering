# Verification log

This log records every fact checked while building the library: what was checked, how, when and what changed. Lessons cite facts from here. Re-check anything older than 90 days before you rely on it.

Method key:
- **introspect**: read from the installed package with `inspect.signature` or the source.
- **run**: executed offline.
- **doc**: read on the official page.
- **pricelist**: read from the AWS Price List bulk API.

## Package versions (Python 3.12, installed with uv, 2026-12-12)

| Package | Version |
|---|---|
| strands-agents | 1.69.0 |
| bedrock-agentcore | 1.30.0 |
| langgraph | 1.3.3 |
| langgraph-prebuilt | 1.1.3 |
| langchain | 1.6.0 |
| langchain-core | 1.9.4 |
| langchain-aws | 1.10.3 |
| langgraph-checkpoint-aws | 1.3.2 |
| boto3 | 1.44.23 |
| pydantic | 2.14.4 |

## Clean-environment run (2026-12-13)

The full suite was run in a new virtual environment on Python 3.12.10, installed from `requirements-dev.txt` with the pins above, plus `pytest` 9.2.0 and `ruff` 0.17.7 (now pinned in `requirements-dev.txt` too, because a newer `ruff` reformatted a file that an older one accepted).

| Check | Result | Method |
|---|---|---|
| `pytest` (all tests, offline) | 592 passed, 0 failed | run |
| `ruff check` and `ruff format --check` on `tools evals tests examples` | clean (121 files) | run |

The earlier local failures in `tests/test_framework_mocks.py` came from running the tests with a different interpreter whose installed packages were older than the pins (for example `strands-agents` 1.34.1 instead of 1.69.0). They were not defects in the library.

## Corrections to the original fact base

| # | Original claim | Verified fact | Method | Date |
|---|---|---|---|---|
| C1 | `SlidingWindowConversationManager(window_size=20)` | Default is `window_size=40`. New keyword-only args are `per_turn=False`, `pin_first=None` and `proactive_compression=None`. | introspect | 2026-12-12 |
| C2 | Claude 5.x model IDs "look like placeholders" | They are current models. They appear in the prompt-caching support table and in the AWS Price List (`Claude Sonnet 5.5 (Amazon Bedrock Edition)`). | doc + pricelist | 2026-12-12 |
| C3 | CountTokens pricing not stated | CountTokens **does not incur charges**. It needs `bedrock:CountTokens`. Some CRIS-only Claude models don't support it on `bedrock-runtime`; use Anthropic `count_tokens` on the `bedrock-mantle` endpoint. | doc ([count-tokens](https://docs.aws.amazon.com/bedrock/latest/userguide/count-tokens.html)) | 2026-12-12 |
| C4 | LangGraph AgentCore CLI template "not confirmed" | Confirmed absent. The templates are `agent-python-strands` (+`-container`), `a2a-python-strands`, `agui-python-strands` and `agent-typescript-strands`. For LangGraph use `agentcore add runtime --name X --language python` (bring your own code). | doc ([agentcore-cli README](https://github.com/aws/agentcore-cli)) | 2026-12-12 |
| C5 | Guardrail "latest message only" was described as Strands-only | LangChain has `ChatBedrockConverse(guard_last_turn_only=True)`. | introspect | 2026-12-12 |
| C6 | `BedrockPromptCachingMiddleware(unsupported_model_behavior=...)` (no default given) | Default is `'warn'`. The full signature is `(type='ephemeral', ttl='5m', min_messages_to_cache=0, unsupported_model_behavior='warn')`. | introspect | 2026-12-12 |
| C7 | `SummarizingConversationManager` is deprecated | The docs mark it deprecated, but 1.69.0 emits **no runtime warning**. Teach `context_manager` first. | run | 2026-12-12 |
| C8 | Prices "render dynamically, link, don't quote" | Official machine-readable prices are available from the AWS Price List bulk API, with no credentials needed. `tools/fetch_prices.py` generates `tools/pricing.yaml` from it. | pricelist | 2026-12-12 |
| C9 | Runtime has one consumption rate | The Price List has v1, v2, v2-x86 and **committed-baseline** (discounted) Runtime rates. | pricelist | 2026-12-12 |

## Verified facts used by lessons

### Amazon Bedrock

| Fact | Source | Method | Date |
|---|---|---|---|
| Caching order is `tools → system → messages`, with up to 4 checkpoints. The cumulative prefix minimum is 512–4,096 tokens depending on the model. A checkpoint below the minimum still succeeds but isn't cached. TTL is 5 min (1 h on some Claude models). | [prompt-caching](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html) | doc | 2026-12-12 |
| There are three billing rates: input, cache write and cache read. Cache write can cost more than input; cache read costs less. | prompt-caching + Price List `cache_write_tokens_*` / `cache_read_tokens_*` | doc + pricelist | 2026-12-12 |
| Implicit caching is best-effort. The cache lives on the server that processed the request. Cross-Region inference may increase cache writes. Caching isn't supported with batch. | prompt-caching | doc | 2026-12-12 |
| Claude Fable 5.x, Mythos 5.x (gated), Haiku 5.5, Sonnet 5.5 and Opus 5.5 support caching: 512-token minimum, 4 checkpoints, 5 min / 1 h TTL, on system, messages and tools. | prompt-caching table | doc | 2026-12-12 |
| Other per-model minimums: Sonnet 5, Sonnet 4.6 and Opus 4.8 need 1,024 tokens; Opus 4.5/4.6/4.7 and Haiku 4.5 need 4,096. | prompt-caching table | doc | 2026-12-12 |
| Set a 1 h TTL per checkpoint with `{"cachePoint": {"type": "default", "ttl": "1h"}}`. Longer TTLs must come before shorter ones in the request. A `ttl` on a model that only supports 5 min returns a `ValidationException`. | prompt-caching | doc | 2026-12-12 |
| Changing tools invalidates the system and message caches. Changing the system prompt invalidates the message cache. | prompt-caching | doc | 2026-12-12 |
| On Claude, a checkpoint looks back about 20 content blocks for an already-cached prefix. A growing conversation with one checkpoint on the last message reads the previous turn and writes only the new blocks. | prompt-caching | doc + run (`tests/test_mock_bedrock.py`) | 2026-12-12 |
| Automatic caching: on Converse, pass `additionalModelRequestFields={"cache_control": {"type": "ephemeral"}}`. It uses 1 of the 4 checkpoint slots. Supported on Haiku 4.5, Sonnet 4.6, Opus 4.7/4.8/5/5.5, Sonnet 5/5.5 and Haiku 5.5. | prompt-caching | doc | 2026-12-12 |
| `usage.inputTokens` excludes cached tokens. Total input = `inputTokens + cacheReadInputTokens + cacheWriteInputTokens`. Responses can also include `cacheDetails` (shape not verified; the offline fake doesn't emit it). | prompt-caching | doc | 2026-12-12 |
| Cache reads don't count toward rate limits. 1 h caching suits follow-ups that arrive after 5 min and side agents that run longer than 5 min. | prompt-caching | doc | 2026-12-12 |
| Nova: 1K-token minimum, at most 20K tokens cached, 5 min TTL only, checkpoints in system and messages (not tools). Nova's implicit cache reuse isn't reported or billed as cache reads. | prompt-caching | doc | 2026-12-12 |
| OpenAI GPT-5.6+ models cache with `prompt_cache_breakpoint` (30 min TTL, writes at 1.25×). Converse doesn't support explicit caching for them. | prompt-caching | doc | 2026-12-12 |
| CountTokens is free. | [count-tokens](https://docs.aws.amazon.com/bedrock/latest/userguide/count-tokens.html) | doc | 2026-12-12 |

### Amazon Bedrock re-check (2026-12-13)

The official prompt-caching page was re-read on 2026-12-13. It now explicitly describes automatic caching as one top-level `cache_control` field on Converse (`additionalModelRequestFields={"cache_control": {"type": "ephemeral"}}`), which advances the cache checkpoint to the last cacheable block and uses one of four Claude checkpoint slots. It confirms the roughly 20-content-block lookback, TTL ordering (longer before shorter), Nova's 20K maximum and unreported/unbilled implicit cache reuse, and the 30-minute/1.25× cache-write terms for explicit GPT-5.6+ caching. The page's current Claude table includes Fable 5.2 and gated Mythos 5.2; current per-model minimums remain model-specific.

The current [Strands Bedrock prompt-caching guide](https://strandsagents.com/docs/user-guide/sdk/model-providers/amazon-bedrock-prompt-caching/) confirms automatic system/tool/message cache placement and `CacheConfig` TTL controls. The current [LangChain AWS middleware guide](https://docs.langchain.com/oss/python/integrations/middleware/aws) confirms `BedrockPromptCachingMiddleware`, Converse usage, TTL options, and that prompt caching does not replace a checkpointer for conversation persistence. Details are recorded in the framework rows below and the prompt-caching lesson.

### AgentCore

| Fact | Source | Method | Date |
|---|---|---|---|
| Runtime billing is per second, with a 1 s minimum and a 128 MB memory minimum. CPU isn't billed during I/O wait. Idle memory is reclaimed after 120 s (v2). Billing includes system overhead and code storage (ECR, or S3 for CodeZip). | [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/) | doc | 2026-12-12 |
| Agentic workloads typically spend 30–70% of their time in I/O wait. | AgentCore pricing | doc | 2026-12-12 |
| Instances compute is EC2 plus a management fee, with sessions up to 14 days. | AgentCore pricing | doc | 2026-12-12 |
| Short-term memory ingestion and retrieval are billed per GB, with each event counted at a 12 KB minimum and a 64 KB maximum. Storage is billed per GB-month on actual size over the TTL. | AgentCore pricing | doc | 2026-12-12 |
| The pricing page's worked example uses decimal GB (100,000 × 12 KB = 1.2 GB). | AgentCore pricing | doc | 2026-12-12 |
| Long-term memory is billed per stored record (hourly) and per retrieval request. Built-in-with-override costs less per stored record than built-in. | AgentCore pricing + Price List `LTM-Storage:Built-in-memory` / `Custom-memory` | doc + pricelist | 2026-12-12 |
| The AgentCore CLI is installed with `npm install -g @aws/agentcore`. It needs Node ≥ 20.12 and uv. Uninstall the starter toolkit first (both install an `agentcore` command). | agentcore-cli README | doc | 2026-12-12 |

### Frameworks (introspected)

| Fact | Method | Date |
|---|---|---|
| `CacheConfig(strategy='auto'\|'anthropic', ttl=None, system_prompt_ttl=True, cache_key=None, tools_ttl=None, messages_ttl=None)` | introspect | 2026-12-12 |
| `context_manager="auto"` truncates tool results over 1,500 tokens to a 750-token preview, summarizes `*` at 85% utilization keeping the last 4 messages, then falls back to emergency truncation. The `"agentic"` truncate threshold is 8,000. | introspect (`strands.context_manager` presets) | 2026-12-12 |
| `AgentCoreMemoryConfig(memory_id, session_id, actor_id, retrieval_config=None, batch_size=1, flush_interval_seconds=None, context_tag='user_context', filter_restored_tool_context=False, persistence_mode=FULL, async_mode=False, ...)` | introspect | 2026-12-12 |
| `RetrievalConfig(top_k=10, relevance_score=0.2, strategy_id=None, initialization_query=None)` | introspect | 2026-12-12 |
| `SummarizationMiddleware(model, *, trigger, keep, token_counter, summary_prompt, trim_tokens_to_summarize, summarizer)` | introspect | 2026-12-12 |
| `ClearToolUsesEdit(trigger=100000, clear_at_least=0, keep=3, clear_tool_inputs=False, exclude_tools=(), placeholder='[cleared]')` | introspect | 2026-12-12 |
| `LLMToolSelectorMiddleware(*, model, system_prompt, max_tools, always_include, max_retries=1)` | introspect | 2026-12-12 |
| `AgentCoreMemorySaver(memory_id, *, ..., checkpoint_format='legacy'\|'snapshot')` and `AgentCoreMemoryStore(*, memory_id, hierarchical_search=True)` (`memory_id` is keyword-only) | introspect | 2026-12-12 |
| `count_tokens_approximately(messages, *, chars_per_token=4.0, extra_tokens_per_message=3.0, tools=None)` | introspect | 2026-12-12 |
| One fake `bedrock-runtime` client (`tools/mocks/bedrock.py`, `FakeBedrockRuntime`) serves raw boto3, Strands `BedrockModel` and LangChain `ChatBedrockConverse` offline. The real frameworks build the real Converse request, so offline token counts reflect what each would send. `result.metrics.accumulated_usage` sums usage, including the cache fields, across calls. | run (`tests/test_framework_mocks.py`) | 2026-12-12 |
| Strands `CacheConfig(strategy="auto")` on a Claude model adds a `cachePoint` after the system prompt and after the last message. It adds no separate checkpoint after the tool specs. That isn't needed: the cache prefix order is `tools → system → messages`, so the system checkpoint also covers the tools. In a 3-turn offline loop, turns 2 and 3 read the cached prefix. | run | 2026-12-12 |
| LangChain `create_agent` with `BedrockPromptCachingMiddleware` caches the system prompt and up to 2 message positions. Cache usage appears in `usage_metadata["input_token_details"]` as `cache_creation` and `cache_read`. | run | 2026-12-12 |
| `AgentCoreMemorySessionManager` puts retrieved long-term records in a `<user_context>…</user_context>` block at the **start of the latest user message**, not in the system prompt, so a cached system prefix stays valid. The default integration leaves the block in conversation history, so a later retrieval can add another copy; records below `relevance_score` are dropped client-side. | run (`FakeAgentCoreMemory`) | 2026-12-12 |
| A Strands `AfterInvocationEvent` hook can remove the wrapped `<user_context>` block after the full invocation. The offline regression test verifies the block remains in both calls of a tool loop, is not retained in history, and is not replayed after restoring the same AgentCore Memory session. | run (`tests/test_framework_mocks.py::test_strands_agentcore_memory_context_is_not_repeated_in_tool_loop_or_restored_history`) | 2026-12-13 |
| `strands.vended_plugins.cost_estimator.GenAIPricesEstimator` estimates USD cost per model call from usage and the prices bundled in the third-party `genai-prices` package. It makes no network calls and needs the `strands-agents[cost-estimator]` extra. This library uses `tools/pricing.yaml` (AWS Price List) instead, so every number traces to an AWS source. | introspect | 2026-12-12 |

### Customer cost estimate (2026-12-13)

These facts support [From prompt size to a customer cost estimate](../06-small-prompts-and-cost/customer-cost-estimate.md).

| Fact | Source | Method | Date |
|---|---|---|---|
| The desired outcome of GENCOST05-BP01 is that "Maximum costs for an agent's runtime can be predicted based on the implemented stopping conditions". It recommends timeouts and token limits on model responses. | [GENCOST05-BP01](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/gencost05-bp01.html) | doc | 2026-12-13 |
| GENCOST03-BP02 recommends a response-length hyperparameter as a hard limit and a minimal response scheme. | [GENCOST03-BP02](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/gencost03-bp02.html) | doc | 2026-12-13 |
| AI cost budgets cover Amazon Bedrock, Kiro and AWS Quick, with alerts within minutes of usage and Daily, Weekly or Monthly periods. For Bedrock they track only token-priced inference; Provisioned Throughput and Guardrails aren't tracked. Email alerts go out in a daily summary at 9:00 UTC, and an SNS topic receives each alert as it fires. Per-user and per-group AI budgets are in preview and alert only. Standard Budgets data updates up to three times a day. | [Managing costs with AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html), [Creating an AI cost budget](https://docs.aws.amazon.com/cost-management/latest/userguide/create-ai-cost-budget.html) | doc | 2026-12-13 |
| Blocking at 100% requires all of the following: an account-level budget created from the Organizations management account; all features and SCPs on; Bedrock only, with All models; no filter except up to 100 linked accounts. The SCP then denies `bedrock:InvokeModel*` (including Converse and ConverseStream), `bedrock:CreateModelInvocationJob` and `bedrock-mantle:CreateInference`. It doesn't apply to the management account, blocks all new Bedrock inference in covered accounts and doesn't stop running work. | [Blocking Amazon Bedrock usage with an AI budget](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-action-block-bedrock.html) | doc | 2026-12-13 |
| Cost Anomaly Detection runs about three times a day. It can take up to 24 hours to detect an anomaly, and a new service needs 10 days of history. | [Cost Anomaly Detection](https://docs.aws.amazon.com/cost-management/latest/userguide/manage-ad.html) | doc | 2026-12-13 |
| `CreateInferenceProfile` requires `inferenceProfileName` and `modelSource`. `tags` is optional. Application inference profiles track usage and costs. | [Create an application inference profile](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-create.html) | doc | 2026-12-13 |
| Strands 1.69.0 `BeforeModelCallEvent` has the fields `invocation_state`, `projected_input_tokens` (an estimate, `None` if estimation failed) and `cancel`, of which only `cancel` is writable. Setting `cancel` to a string skips the model call and returns that string as the reply with `stop_reason` `end_turn`. `BeforeToolCallEvent` has `cancel_tool`. | introspect + run (offline, `FakeBedrockRuntime`) | introspect + run | 2026-12-13 |
| LangChain 1.6.0 `ModelCallLimitMiddleware(*, thread_limit=None, run_limit=None, exit_behavior='end')` ends a run with "Model call limits exceeded: run limit (3/3)" or "thread limit (2/2)". `thread_limit` counts across turns of one checkpointed thread. `ToolCallLimitMiddleware(*, tool_name=None, thread_limit=None, run_limit=None, exit_behavior='continue')` returns "Tool call limit exceeded. Do not make additional tool calls." A `@before_model(can_jump_to=["end"])` guard can end a run before any model call. | introspect + run (offline, `FakeBedrockRuntime`) | introspect + run | 2026-12-13 |
| bedrock-agentcore 1.30.0 `AgentCoreMemorySessionManager.retrieve_customer_context` runs on each `MessageAddedEvent` whose latest message is from the user. It makes one `retrieve_memories` call per namespace in `retrieval_config`, in parallel, and applies `relevance_score` on the client after retrieval. | introspect | 2026-12-13 |
| Conversation, memory, Runtime and ceiling estimates in the lesson come from `tools.cost_model` with the 2026-12-12 price snapshot. Section sizes come from the retail case-study ledger (approx.). | run | 2026-12-13 |

### Prompting guidance (vendor docs)

| Fact | Source | Method | Date |
|---|---|---|---|
| Newer Claude models follow instructions closely. Soften aggressive emphasis such as "CRITICAL: You MUST use this tool when..." because it can cause over-triggering. Lint rule PL003 is based on this. | [Claude prompting best practices](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices) | doc | 2026-12-12 |
| Prefilling the assistant turn is not supported from Claude 4.6 onward. Use structured outputs, forced tool use or tagged answers instead. | Claude prompting best practices | doc | 2026-12-12 |
| Explain the reason behind an instruction. Use 3–5 diverse examples wrapped in `<example>` tags. Use XML tags to separate instructions, context and input. | Claude prompting best practices | doc | 2026-12-12 |
| Put long documents at the top and the query at the end. The vendor states this can improve response quality by up to 30% in its tests (a vendor claim, quoted as such). | Claude prompting best practices | doc | 2026-12-12 |

### Pricing-page worked examples (test oracles)

`tests/test_cost_model.py` reproduces both examples from `tools/pricing.yaml`. If a test fails after `fetch_prices.py` runs, the prices changed; re-read the page before you update the test.

| Example | Page result | `cost_model.py` result | Date |
|---|---|---|---|
| Runtime: 60 s of active CPU at 1 vCPU; memory 300 s × 1 GB + 150 s × 2 GB + 150 s × 2.5 GB (consumption, v2 arm) | $0.006703 per session (each line rounded) | $0.006704 (unrounded) | 2026-12-12 |
| Memory: 100,000 short-term events of 3 KB (billed at 12 KB), reads, storage, 10,000 built-in long-term records and 20,000 retrievals | $18.97 per month | $18.970000 | 2026-12-12 |

The Runtime pricing table now lists only "Runtime microVMs v2" rates (arm and x86, consumption and committed baseline). The v1 rates still exist in the Price List but are legacy, so `fetch_prices.py` skips them. The default plan in `cost_model.py` is `consumption_v2_arm`.

## AWS Price List snapshot (us-east-1)

| Offer | publicationDate | Products |
|---|---|---|
| AmazonBedrockAgentCore | 2026-11-30 | 934 |
| AmazonBedrock | 2026-12-11 | 1,106 |
| AmazonBedrockFoundationModels | 2026-12-12 | 792 |

Prices are not copied into prose. `tools/fetch_prices.py` regenerates `tools/pricing.yaml`, and lessons compute costs from it.

Notes on the Price List data:
- Amazon Nova prices are listed per 1,000 tokens in the `AmazonBedrock` offer. `fetch_prices.py` converts them to per 1M tokens to match the Claude entries.
- Nova entries have no cache-write charge in the Price List. Nova 2 Lite has both a standard and a global (cross-Region) tier.
- Batch, Flex and Priority usage types exist but are excluded from `pricing.yaml`. Lessons about those tiers link to the pricing page.

## AgentCore Evaluations (2026-12-14)

| Fact | Method | Result |
|---|---|---|
| Three modes: on-demand (`Evaluate`), batch, online | doc | Confirmed |
| Evaluator kinds: built-in, third-party (DeepEval, AutoEval), custom model-as-judge, custom code-based | doc | Confirmed |
| Built-in IDs use `Builtin.EvaluatorName`; built-in configurations cannot be modified | doc | Confirmed |
| Trajectory evaluators (exact, in-order, any-order) are programmatic with zero token usage | doc | Confirmed |
| Ground truth mapping: expectedTrajectory, expectedResponse to Correctness, assertions to GoalSuccessRate | doc | Confirmed |
| `Evaluate` input: `evaluatorId`, `evaluationInput.sessionSpans` (1 to 20,000), optional `evaluationReferenceInputs` | introspect (botocore 1.44.23) | Confirmed; tests validate with `Stubber` |
| Online sampling 0.01 to 100 percent; session timeout setting | doc (AWS blog, supplementary) | Confirmed, not re-checked in the developer guide |
| Evaluations pricing | not checked | Not quoted; lesson links to the pricing page |

## Production, security and context-manager facts (2026-12-14)

| Fact | Method | Result |
|---|---|---|
| Bedrock runtime metrics: `AWS/Bedrock` namespace, `ModelId` dimension, `InputTokenCount`, `OutputTokenCount`, `Invocations`, `InvocationLatency`, `InvocationThrottles`, `TimeToFirstToken` | doc | Confirmed. Corrected the earlier draft, which used a non-existent `InvocationInputTokens` metric |
| With a cross-Region inference profile, the `ModelId` dimension is the profile ID | doc (AWS blog, supplementary) | Confirmed |
| Global cross-Region inference needs three IAM statements (profile, Regional model, global model) with conditions | doc | Confirmed; implemented in `examples/m06_security/iam_policy.py` |
| AgentCore CLI workflow: `agentcore create --template agent-python-strands`, `dev`, `build`, `deploy`, `status`, `invoke` | doc | Confirmed. Corrected the earlier draft's `agentcore init` |
| AgentCore Runtime sessions: microVM per session, 15-minute idle timeout and 8-hour maximum by default, both adjustable | doc | Confirmed |
| `RequestContext` fields are `session_id`, `request_headers`, `request` (no actor ID) | introspect, `bedrock-agentcore` 1.30.0 | Confirmed. Corrected the earlier draft's `context.actor_id` |
| `StrandsTelemetry.setup_otlp_exporter(**kwargs)` passes kwargs to the OTLP HTTP span exporter; needs `strands-agents[otel]` | introspect, `strands-agents` 1.69.0 | Confirmed; the exporter package is not installed in this repository |
| Strands `context_manager`: `Offload.drop/truncate/summarize` with `.when(...)`; default archive registers a `retrieve_context` tool | introspect and offline run | Confirmed; measured about 360 approximate tokens of tool schema per call |
| ApplyGuardrail: identifier pattern lower-case letters and digits or a guardrail ARN; version a number or `DRAFT`; botocore does not enforce the pattern client-side | introspect, botocore 1.44.23 | Confirmed. Corrected the earlier draft's "at least 10 characters" claim and `gr-` example IDs |
| Lambda SnapStart supports Python 3.12 and later | doc | Confirmed. Corrected the earlier draft's "Java runtimes" |
| Lambda zip packages: 250 MB unzipped; container images up to 10 GB, no layers | doc (AWS re:Post) | Confirmed |
| CDK `aws_lambda.Function` `log_retention` is deprecated; use `log_group` | doc (CDK construct reference) | Confirmed |
| The Module 11 CDK stack has not been synthesized (`aws-cdk-lib` is not installed) | none | Stated in the lesson |

## Human approval and response caching (2026-12-14)

| Fact | Method | Result |
|---|---|---|
| Strands `BeforeToolCallEvent.interrupt(name, reason, response)` pauses the agent; `AgentResult.stop_reason == "interrupt"` and `AgentResult.interrupts` hold the request; resume by calling the agent with `[{"interruptResponse": {"interruptId", "response"}}]` | introspect + offline run, `strands-agents` 1.69.0 | Confirmed |
| Strands repository session managers (file, S3) save interrupt state; a new agent with the same `session_id` resumes it | introspect + offline run (`FileSessionManager`) | Confirmed for the file manager; S3 not run |
| `event.cancel_tool = "..."` cancels the tool; the model receives an error tool result with that text | offline run | Confirmed |
| LangChain `HumanInTheLoopMiddleware(interrupt_on={tool: {"allowed_decisions": [...]}})` pauses `create_agent` before the tool; resume with `Command(resume={"decisions": [...]})`; needs a checkpointer | introspect + offline run, `langchain` 1.6.0 | Confirmed |
| Earlier claim that Strands human approval is application-level only | review | Wrong; corrected in `docs/08-frameworks/comparison.md` |
| Titan Text Embeddings V2: model ID `amazon.titan-embed-text-v2:0` via `InvokeModel`; body `inputText`, `dimensions` (256, 512, 1024), `normalize`; response `embedding` | doc + AWS blog; request shape checked with botocore `Stubber` | Confirmed; not run live |
| Prompt-cache break-even from the price snapshot: Claude Sonnet 5.5 pays off from the 2nd use of a prefix within the TTL; Nova Lite has no write charge | computed from `tools/pricing.yaml` (retrieved 2026-12-12) | Computed, not measured |
| Embedding prices | not checked | Not in `tools/pricing.yaml`; break-even functions take lookup cost as an input |

## AgentCore Memory strategies (2026-12-14)

| Fact | Method | Result |
|---|---|---|
| Strategy types in `CreateMemory`: semantic, summary, user preference, episodic, custom (built-in with overrides, or self-managed) | introspect, botocore 1.44.23 | Confirmed |
| Built-in steps: extraction, consolidation, and reflection (episodic) | doc | Confirmed |
| Episodic: episodes per session, reflections at a parent namespace path | doc + AWS blog; `episodicMemoryStrategy.reflectionConfiguration.namespaceTemplates` | Confirmed |
| Self-managed: trigger conditions (message count, token count, idle timeout); payloads delivered via S3 and SNS | doc | Confirmed |
| Namespaces: variables `actorId`, `sessionId`, `memoryStrategyId`; leading and trailing slash prevent prefix collisions; custom variables via `namespaceKeys` | doc + introspect | Confirmed |
| `recordExpirySpecification` is a union: `recordExpiryDurationDays` (min 31) *or* `action` (`REMOVE`) | introspect + Stubber | Confirmed. An earlier draft set both; the Stubber test caught it |
| `eventExpiryDuration`: the API accepts 3 to 3650 days; the developer guide documents up to 365 days | introspect + doc | Discrepancy noted; the example accepts 3 to 365 |
| Built-in strategies ignore PII by default | AWS blog, supplementary | Not confirmed in the developer guide |
| `RetrievalConfig` fields: `top_k`, `relevance_score`, `strategy_id`, `initialization_query` | introspect, `bedrock-agentcore` 1.30.0 | Confirmed |

## Framework choice and AWS best practices (2026-12-14)
| Fact | Method | Result |
|---|---|---|
| AgentCore CLI `--framework` values: `Strands`, `LangChain_LangGraph`, `GoogleADK`, `OpenAIAgents`, `VercelAI`, `BedrockManagedAgents`; TypeScript only for Strands and Vercel AI; A2A for Strands, Google ADK and LangChain_LangGraph | doc (CLI repository `docs/frameworks.md`, `docs/commands.md`) | Confirmed. The earlier "no LangGraph template" claim is outdated; corrected in the comparison and LangGraph guide |
| LangGraph is a low-level orchestration runtime; use it for explicit control over state and control flow; LangChain agents are the higher-level loop | doc | Confirmed |
| CLI-created Runtime execution role allows invoking all foundation models and inference profiles; pass a least-privilege role with `--role-arn` | doc (Runtime security best practices) | Confirmed |
| Any code in the microVM can read execution-role credentials via MMDS; MMDSv2 required from 30 June 2026 (`requireMMDSV2`) | doc | Confirmed |
| AgentCore does not enforce session-to-user mapping on platform V1 or Instances; V2 microVMs pin sessions created with a user identity | doc | Confirmed |
| A `toolUse` block in caller input can make the framework run a tool without model reasoning; validate `prompt` as `str` | doc; Strands `Agent.__call__` accepts `str`, content blocks or messages (introspect, 1.69.0) | Confirmed |
| `bedrock:GuardrailIdentifier` IAM condition rejects requests that omit or change the guardrail; it does not attach one | doc (AWS Prescriptive Guidance) | Confirmed |
| Bedrock model invocation logging is disabled by default | doc (AWS Prescriptive Guidance) | Confirmed |
| Service tiers: `reserved`, `priority`, `default`, `flex` via `service_tier`; on-demand quota shared by priority, default and flex | doc | Confirmed |
| Strands `BedrockModel(boto_client_config=, service_tier=, guardrail_id=, guardrail_version=)`; `Limits(turns, output_tokens, total_tokens, structured_output_attempts)` | introspect, `strands-agents` 1.69.0 | Confirmed |
| `ChatBedrockConverse(config=, service_tier=, performance_config=, guardrail_config=)` | introspect, `langchain-aws` 1.10.3 | Confirmed |
| `BedrockAgentCoreApp.add_async_task` / `complete_async_task`; `/ping` reports `HealthyBusy` while tasks are active; generator entrypoints stream as `text/event-stream` | source + introspect, `bedrock-agentcore` 1.30.0 | Confirmed |
| AgentCore condition keys `actorId`, `sessionId`, `namespace`, `namespaceVariable/${VariableName}`, `subnets`, `securityGroups` | doc (Service Authorization Reference) | Confirmed |
| Memory poisoning controls: namespace-variable conditions on `CreateEvent`, consolidation prompts, `ApplyGuardrail` on writes | AWS Security Blog | Confirmed as AWS guidance; not run |

## Agentic RAG prompt building (2026-12-14)
| Fact | Method | Result |
|---|---|---|
| `Retrieve` `vectorSearchConfiguration`: `numberOfResults` 1 to 100, `filter`, `overrideSearchType` (`HYBRID`, `SEMANTIC`), `rerankingConfiguration` (`BEDROCK_RERANKING_MODEL`), `implicitFilterConfiguration`; also `managedSearchConfiguration` | introspect, botocore 1.44.23; requests checked with `Stubber` | Confirmed |
| `RetrievalFilterList` (`andAll`, `orAll`) needs at least 2 conditions | introspect | Confirmed |
| `Retrieve` and `RetrieveAndGenerate` take `userContext.userId`, described as access-control filtering | introspect (service model docs) | Field confirmed; which data sources honor it not verified, so the example uses metadata filters |
| `RetrieveAndGenerate`: input text up to 1,000 characters; `textPromptTemplate` up to 4,000; `sessionId` assigned by the service on the first call; `QUERY_DECOMPOSITION` query transformation | introspect | Confirmed |
| Orchestration template must include `$conversation_history$` and `$output_format_instructions$`; generation template must include `$search_results$`; without `$output_format_instructions$` there are no citations | doc (API reference, user guide) + AWS blog | Confirmed |
| Without a custom template, Bedrock uses a default with generic example questions and answers | doc | Confirmed |
| Converse content blocks include `searchResult` (listed for some Anthropic models), `guardContent` with qualifiers `grounding_source`, `query`, `guard_content`; `cachePoint` allowed in `system` and `toolConfig.tools` | introspect + `Stubber` | Confirmed |
| Agentic retrieval request growth: about 247, 324, 378 input tokens over 3 calls; pre-retrieval about 223 | offline scripted run, `tools.tokens` approx. | Scripted, not measured on a model |

## RAG prompt-building best practices (2026-12-14)
| Fact | Method | Result |
|---|---|---|
| Chunking: default about 300 tokens with sentence boundaries; fixed size; hierarchical (child chunks replaced by parents, fewer results than requested); semantic (extra model cost); no chunking | doc (`kb-chunking`) | Confirmed |
| Parsed tables and figures: a matching chunk can be replaced by the full page or table (up to 10,000 characters), and results can be fewer than `numberOfResults` | doc | Confirmed |
| `chunkingStrategy` `FIXED_SIZE` (`maxTokens` 1 to 8192, `overlapPercentage` 1 to 99), `HIERARCHICAL` (2 levels), `SEMANTIC` (`bufferSize` 0 to 1, `breakpointPercentileThreshold` 50 to 99), `NONE`; `parsingStrategy` `BEDROCK_FOUNDATION_MODEL` (optional `parsingPrompt`), `BEDROCK_DATA_AUTOMATION`, `SMART_PARSING`, `MULTI_MODAL_EMBEDDINGS`; `contextEnrichmentConfiguration` | introspect, botocore 1.44.23 (`bedrock-agent`) | Confirmed. `SMART_PARSING` and context enrichment are listed in the service model; their behavior was not checked in the docs |
| Metadata sidecar `<file>.metadata.json`, at most 10 KB, `metadataAttributes`; inclusion and exclusion prefixes; document-level ACLs (`aclEnabled`, fixed after creation) for managed S3 data sources | doc (`kb-managed-ds-s3`) | Confirmed |
| RAG evaluation jobs: retrieve-only metrics (context relevance, context coverage) and retrieve-and-generate metrics (correctness, completeness, helpfulness, logical coherence, faithfulness, citation precision, citation coverage, harmfulness, stereotyping, refusal) | doc | Confirmed |
| Models use relevant information at the start or end of a long input more reliably than in the middle | paper (Liu et al., TACL 2024) | Confirmed as a research finding; ordering is a mitigation to test, not a guarantee |
| Example retrieval scores: recall@3 0.625 vs 1.00, MRR 0.583 vs 1.00 | offline, scripted rankings in `retrieval_cases.json` | Scripted, not measured on a Knowledge Base |

## AWS service coverage review (2026-12-17)

| Item | Method | Result |
|---|---|---|
| AgentCore includes Optimization, Policy, Registry, Payments, Code Interpreter and Browser, none of which the library covered | doc | Added lessons for Optimization and Policy and a platform guide. Code Interpreter, Browser, Registry and Payments are covered in `choosing-the-aws-layer.md` only. |
| Bedrock Agents Classic is closed to new customers from 2026-07-30; existing accounts with use in the past 12 months are unaffected | doc | Stated in `choosing-the-aws-layer.md` and `troubleshooting.md`. |
| The Harness has one system prompt; stage-specific prompt overrides are not directly replicated | doc | Stated in `choosing-the-aws-layer.md`. |
| AgentCore Optimization needs a numerical evaluator for a system prompt recommendation, and `Builtin.FailureAnalysis` is not one | doc | Stated in the optimization lesson. |
| The offline promotion gate and failure triage snippets print the output shown in their lessons | run | Ran on 2026-12-17 and covered by `tests/test_lesson_snippets.py`. |
| Full suite after the additions | run | Passed on 2026-12-17 in the repository virtual environment. |
| OWASP LLM Top 10 2026 edition | doc (secondary) | Not verified against OWASP. See open question Q14. |

## Capstone on AgentCore, multimodal and latency (2026-12-17)

| Item | Method | Result |
|---|---|---|
| Gateway Lambda target: tool schema fields, `<target>___<tool>` naming, tool name in `context.client_context.custom` | doc | Used by `capstone/aws/tool_schemas.py` and `tool_lambda.py`; schema subset checked by a test. |
| Gateway `tools/call` over MCP, documented HTTP error codes 400, 401, 403, 404, 500 | doc | Used by `gateway_client.py`; mapped to steering codes and tested. |
| Runtime forwards `Authorization` in `context.request_headers` with a `CUSTOM_JWT` authorizer and the header allowlisted | doc | Used by `identity.py`; the module reads claims only from a token Runtime validated. |
| AgentCore CLI flags for `create`, `add agent --type byo`, `add memory`, `add gateway`, `add gateway-target`; `MEMORY_<NAME>_ID` and `AGENTCORE_GATEWAY_<NAME>_URL` | doc (CLI repository) | Used in `capstone/DEPLOY.md` and `settings_from_env`; not run. |
| `CreateEvent` accepts `extractionMode="SKIP"`; ID patterns for actor and session | introspect (botocore service model) | Used by `memory_store.py`; patterns checked in code and tests. |
| `AgentCoreMemorySaver` runs against `FakeAgentCoreMemory` through a real boto3 client, in legacy and snapshot formats | run | The offline demo wrote 3 events (Strands) and 26 (LangGraph) for one submit and one approval. |
| Converse image and document block rules; Claude vision limits, visual-token formula and resize rule | doc | `examples/m11_multimodal` reproduces the published examples (for example 1075 x 1520 to 924 x 1307). |
| Strands and LangChain send image blocks through to Converse | run (offline fake) | Both sent `text, image, text` with `format: png`. |
| ConverseStream events and `metrics.latencyMs`; `serviceTier` values `priority`, `default`, `flex`, `reserved`; `performanceConfig.latency` `standard` or `optimized` | doc and introspect | Used in the latency lesson. |
| Full suite after the additions | run | 1,512 passed offline on 2026-12-17; ruff and codespell clean. |

## Live deployment run (2026-12-17, us-east-1, AgentCore CLI 1.7.0)

| Item | Method | Result |
|---|---|---|
| Lambda tool invoked directly with a Gateway-shaped client context | run (live) | Routed by tool name; `needs_approval` for an unapproved booking; `invalid_args` for an unknown argument. |
| Gateway `tools/list` and `tools/call` with a Cognito access token | run (live) | Seven tools named `workforce___<tool>`; the Lambda's JSON arrives as text in `result.content`; HTTP 401 with no token. |
| MCP protocol version | run (live) | The Gateway accepted only `2025-03-26`; the client now negotiates. |
| Cognito access-token claims | run (live) | `sub`, `cognito:groups`, `client_id`; no `aud`. |
| `CreateMemory` | run (live) | `AccessDeniedException` for the root user in us-east-1 and us-west-2, and for a least-privilege IAM user allowed `CreateMemory`; the account needs AWS Support to enable AgentCore Memory. Runtime and Memory steps not run. |

## Memory records, prompt tags and the Gateway Memory connector (2026-12-17)

| Item | Method | Result |
|---|---|---|
| `RetrieveMemoryRecords` item fields: `memoryRecordId`, `content`, `memoryStrategyId`, `namespaces`, `createdAt`, `score`, `timestamp`, `metadata` | introspect (botocore 1.44.23) | Documented in `agentcore-memory/04-...`. |
| Strands session manager: query from the latest user text, parallel per-namespace retrieval, score filter, one block prepended to the latest user message, tag from `context_tag` (default `user_context`), errors logged not raised | introspect (`bedrock-agentcore` 1.30.0 source) and run (offline demo) | Documented. |
| Gateway `agentcore-memory` connector: an `http` connector target, supported operations, Cedar action IDs, JWT inbound implies `GATEWAY_IAM_ROLE`, caller-scoped IAM rules not evaluated in that mode, batch operations not governable, `aws:SourceArn` resource policy | doc | Documented. Not run live. This corrects an earlier answer in this session that said Gateway had no Memory target. |


## Reasoning-family completion and assessment refresh (2026-12-18)
| Item | Method | Result |
|---|---|---|
| Least-to-most prompting coverage | repo grep before the change | Zero matches for "least-to-most" in `docs/`; the technique was missing. Added `docs/03-reasoning-and-acting/least-to-most.md` with decompose/solve templates, a runnable ladder validator and in-order solver, cost analysis, pitfalls and a scenario quiz |
| Tree-of-thoughts coverage | repo grep before the change | Zero matches for "tree-of-thought"; only self-consistency and reflection covered search-adjacent ideas. Added `docs/03-reasoning-and-acting/tree-of-thought.md`, labeled experimental, teaching code-owned bounded search with generator/evaluator prompts |
| Least-to-most paper | fetch (arXiv 2205.10625 abstract) | Confirmed title, authors, the harder-than-exemplar motivation, the reduce-then-solve strategy, and the reported SCAN result (at least 99% with 14 exemplars vs 16% chain-of-thought on the tested model). Quoted as the paper's claim |
| Tree-of-thoughts paper | fetch (arXiv 2305.10601 abstract) | Confirmed title, authors, the exploration/lookahead/backtracking framing, the three benchmark tasks, and the reported Game of 24 result (74% vs 4% for chain-of-thought promptings on the tested model). Quoted as the paper's claim |
| Runnable snippets in the two new lessons | run (repository virtual environment) | Least-to-most validator/solver printed `[]`, the restatement error for a truncated ladder, and the five resolved rungs. Tree-of-thoughts budgeted DFS printed `easy: ('(((2+6)+8)+8)', 4)`, `needs subtraction and multiplication: ('(((4+7)-8)*8)', 11)`, and `(None, 6)` at a 5-node budget |
| Token tables in the two new lessons | offline, `tools.tokens` approx. | Counts computed from the exact prompt blocks in each lesson (for example decompose template 128, filled 152; generator template 113, filled 152) |
| Curriculum, glossary, pattern selector, templates | edit + regenerate | Module 03 now lists 11 lessons including both new ones; two glossary entries added; two pattern-selector rows added; `python -m tools.templates` wrote 40 files including the two new template pages |
| Repository assessment and root README | write | `docs/reference/REPOSITORY_ASSESSMENT.md` records coverage, the deliverable mapping, `CapstoneDeploy/` audit findings (no secrets found; account and Cognito identifiers present; npm audit reports 6 moderate and 4 high) and roadmap items R1-R6. The workspace root gained an orienting README |
| Ruff after the additions | run | `ruff check` and `ruff format --check` clean over tools, evals, tests and examples |
| Full suite after the additions | run | Exit 0 offline in the repository virtual environment; 1,532 tests collected, all passing. Doc-link coverage now includes the three new Markdown files |

## Seventh case study: DevOps self-healing (2026-12-18)
| Item | Method | Result |
|---|---|---|
| Case-study prompt parity, ledger parity and price parity for the new case | edit + test | Added `evals/prompts/case_studies/selfheal_{naive,optimized}.md`, `evals/datasets/case_studies/selfheal.jsonl`, `examples/case_studies/selfheal_{naive,optimized}.yaml` and `docs/10-case-studies/07-devops-self-healing.md`; registered `selfheal` in `tests/test_case_studies.py`, `tests/test_case_study_prompts.py`, `tests/test_case_study_ledgers.py` and `tests/test_doc_prices.py` |
| Self-healing offline eval | run | `python -m evals.run_evals` over both variants on the new dataset: 3/3 passing for both (100%), offline replay mode; the optimized variant's summed input is higher (489 vs 435 approx. tokens across cases) because its stage-contract system prompt is longer, and the page states that trade |
| Self-healing token ledgers | run | `python -m tools.token_budget` on both specs; section counts match the page table exactly (naive system 117, tools 90, memory 24, history 44, retrieved 30, user 21, input 326, output 220; optimized 135, 50, 26, 22, 25, 21, input 279, output 64) |
| Self-healing cost figures | run | `tools.cost_model.bedrock_cost` at the 2026-12-12 snapshot: $0.002852 naive and $0.001198 optimized per representative call, both quoted on the page with the snapshot date |
| CONTRIBUTING template guidance | edit | Documents the case-study ten-section template and the optional At-a-glance opener for scanability; lesson and case heading orders stay enforced by the structure test |

## OWASP primary verification and Nova multimodal guidance (2026-12-18)
| Item | Method | Result |
|---|---|---|
| Live AWS testing | decision | Skipped by the repository owner on 2026-12-18. Open questions Q1-Q4 remain open and every ledger keeps its approx. label; no live claim was added |
| OWASP LLM01:2025 Prompt Injection | fetch | Confirmed the 2025 edition numbering of the first entry plus direct and indirect injection definitions and the mitigation list. The risk map now cites this primary page instead of relying on the secondary source for 2025 ordering |
| OWASP bare-number entry pages (LLM07, LLM10) | fetch | Confirmed these URLs serve the 2023-24 edition (Insecure Plugin Design; Model Theft), so a number on OWASP's own site varies by URL. Recorded in the risk map as a numbering-varies warning |
| Reported OWASP 2026 edition | fetch attempt | OWASP pages still did not serve a 2026 list; Q14 stays partly open and the risk map keeps the 2026 details marked unverified |
| Amazon Nova vision prompting pages (vision understanding best practices; vision prompting techniques) | fetch | Confirmed media-before-text placement with numbered label text blocks, persona-only system prompts with task instructions in the user prompt and the long-media caution, few-shot image exemplars after the media, the 25 MB base64 payload limit with S3 URIs, image formats, the video format and codec table with the three_gp value and Content-Type rule, 1 FPS sampling with the 960-frame rule (Lite/Pro past 16 minutes) and 3,200-frame limit (Premier), 0 to 1,000 bounding boxes, and temperature 0 with topK 1 as starting inference settings |
| Amazon Nova 2 multimodal prompting page | fetch | Confirmed user-prompt-last content order with label text blocks, optional persona-only system prompts, OCR, key-information-extraction, object-detection, video summary, captioning, timestamp and classification templates with per-task inference settings and reasoning guidance, and the 0 to 1,000 coordinate space with remap code |
| Multimodal lesson update | edit | Added a Nova specifics section, Nova watch-for entries in the block table, two Nova pitfalls, and the fetched Nova source lines; Q18 marked resolved. No runnable example was changed, and the Anthropic visual-token formula stays labeled as Anthropic's |
| Suite after these doc edits | run | Full offline pytest exit 0; ruff clean (unchanged code paths) |

## Lesson Template v2 (2026-12-18)
| Item | Method | Result |
|---|---|---|
| Template feasibility | read tests | Confirmed the ten numbered sections and their keyword-bearing titles are enforced by `tests/test_lesson_structure.py`, section 3 must remain the template source for `tools/templates.py`, and only how-to/reference pages may deviate. A new heading set would require editing tests and migrating every lesson; v2 standardizes internals instead |
| Template v2 spec | edit | `CONTRIBUTING.md` now specifies the per-section internal structure (In-one-sentence takeaway, At a glance table, What-changed list, snippet labeling, one-line pitfalls) while keeping the enforced skeleton |
| Learner guidance | edit | `docs/00-start-here/how-to-use.md` teaches the two orientation aids in its "How a lesson works" table |
| Reference retrofit | edit | The self-consistency lesson gained the In-one-sentence line and the At a glance table; its headings, section 3 templates, runnable snippets and quiz are unchanged |
| Gates after the template change | run | Full offline pytest exit 0 and ruff clean after the edits |

## Template v2 foundation retrofit (2026-12-18)
| Item | Method | Result |
|---|---|---|
| Ten foundation lessons retrofitted | edit | Added the In-one-sentence takeaway and a lesson-specific At a glance table to clarity-and-rules, roles-system-prompts, output-control, uncertainty-and-grounding, inference-parameters, persona-audience-persona, flipped-interaction, chain-of-thought, react-tool-loop and routing. Each table's rows were derived from that lesson's own mechanics read beforehand; no generic filler was inserted |
| Untouched invariants | check | Section numbering and keyword-bearing titles unchanged; Section 3 template blocks unchanged (templates/ regenerated output therefore unchanged); runnable snippets and quizzes unchanged |
| Gates after the retrofit | run | Full offline pytest exit 0 and ruff clean |

## Template v2 section-3 placement notes (2026-12-18)
| Item | Method | Result |
|---|---|---|
| Placement-note requirement | edit | CONTRIBUTING Template v2 item 3 now requires a Where-this-template-sits note stating the request part, its neighbours and one prefix or caching consequence |
| Eleven v2 lessons | edit | Tailored placement notes added to clarity-and-rules, roles-system-prompts, output-control, uncertainty-and-grounding, inference-parameters, persona-audience-persona, flipped-interaction, chain-of-thought, react-tool-loop, routing and self-consistency; each note was written from that lesson's own request anatomy |
| Learner guidance | edit | how-to-use.md section 3 row now tells learners to read the placement note before copying a template |
| Invariants and gates | check and run | Headings, Section 3 fenced template blocks, snippets and quizzes unchanged (template extraction is untouched); full offline pytest exit 0 and ruff clean after the change |

## Template v2 sweep across modules 01 to 05 (2026-12-18)
| Item | Method | Result |
|---|---|---|
| Remaining 28 lessons | edit | Added the In-one-sentence takeaway, a lesson-specific At a glance table and a tailored Where-this-template-sits note to every lesson in modules 01 to 05 that lacked them (2 in Module 01, 5 in Module 02, 7 in Module 03, 8 in Module 04, 6 in Module 05). Each lesson was read first, so the rows and notes name its real mechanics and request placement |
| Defects in earlier retrofits | fix | The takeaway line and the At a glance table touched the following paragraph (Markdown merges them), and a few doubled apostrophes from single-quoted PowerShell here-strings appeared in inference-parameters and this log. Both were repaired |
| Judge bridge lesson | fix | Five unfilled `[[...]]` token placeholders were replaced with counts computed by `tools.tokens.approx_tokens` from the lesson's own blocks (22, 250, 35, 250 and 500 approx.) |
| Guard test | edit | `tests/test_lesson_v2.py` checks all three pieces and the blank-line spacing for every lesson in modules 01 to 05 |

## Incident: three documentation files deleted and restored (2026-12-18)
| Item | Method | Result |
|---|---|---|
| Cause | review | A helper function in a maintenance script was named `Rd`. In PowerShell `rd` is a built-in alias for `Remove-Item`, and aliases outrank functions, so three read calls deleted `CONTRIBUTING.md`, `CHANGELOG.md` and `docs/reference/REPOSITORY_ASSESSMENT.md` instead of reading them |
| Detection | run | The script's follow-on errors (missing paths, null reads) exposed it, and `git status` showed two tracked deletions |
| Recovery | git and rewrite | `CONTRIBUTING.md` and `CHANGELOG.md` were restored from the committed baseline with `git restore`, then this session's edits were reapplied (Template v2 spec, case-study paragraph, and every changelog bullet). `REPOSITORY_ASSESSMENT.md` had never been committed, so it was rebuilt from the content and edits recorded earlier in this session. No other file was affected: `git status` listed no other deletions |
| Prevention | practice | Helper functions in maintenance scripts now use verb-noun names that cannot collide with aliases, and destructive-looking names are avoided. The full suite below re-verifies the restored files through the link, structure and template tests |

## Template v2 rollout to the remaining 52 pages (2026-12-18)
| Item | Method | Result |
|---|---|---|
| Coverage before | scan | 39 of 91 ten-section pages had the v2 pieces (modules 01 to 05); the other 52 did not, and nothing enforced them |
| Edits | read, then edit | Each of the 52 pages was read first. 45 template lessons gained the takeaway, an At a glance table where missing, and a placement note; the seven 07-aws pages with an existing topic table kept it. Six case studies gained an At a glance table; the self-healing case study already had one and its opener was changed from plain text to the bold form for consistency |
| Honest placement notes | review | For pages whose "template" is not prompt text (cost estimates, routing tables, lifecycle YAML, design and decision records, deployment and monitoring specs, test data) the note says so and names the request part it does shape |
| Guard test | edit and run | tests/test_lesson_v2.py now covers all ten-section pages: lessons need the takeaway, an At a glance table (either spelling) and the placement note; case studies need the table; the spacing check applies to the six-row form |
| Encoding | check | The edit script was pure ASCII (0 non-ASCII bytes) after the earlier mojibake incident, and tests/test_doc_encoding.py still passes on every file |

## Accuracy check of the v2 At a glance tables (2026-12-18)
| Item | Method | Result |
|---|---|---|
| Technique ranges on the seven 06 playbook pages | compared with the page headings | All seven ranges were right (1-6, 7-8, 9-16, 17-20, 21-24, 25-33, 34-38). The descriptions were not: six summaries missed or misnamed techniques (for example technique 14 is retrieve-instead-of-stuffing, and technique 24, structured output, was missing). All seven were rewritten from the real headings |
| Case-study figures | recomputed with `tools.token_budget` | claims, travel, SRE and policy figures matched the tool output. Retail and helpdesk had no figures, so the one-turn input and output figures from the tool were added |
| Case-study baseline claims | compared with the naive prompt files | The retail table said the baseline treats a stored preference as permission, but its prompt says the opposite; and the helpdesk table said there was no stop for uncertain or security tickets, but its prompt sends them to a human. Both were corrected to what the prompts actually do |
| What the tests could not catch | note | The structure and spacing tests passed throughout; they check that a table exists, not that its rows are true. Accuracy needs a read against the source page |

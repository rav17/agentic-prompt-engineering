# Tools

These are small, dependency-light Python tools that turn "this prompt is smaller" into numbers. Every number in the lessons comes from one of them.

| Tool | Purpose | Input | Output |
|---|---|---|---|
| `token_budget.py` | Count tokens per prompt section (system, tools, memory, history, retrieved, user, output), per call and per session. | A YAML or JSON prompt spec, or a captured Converse request (`--converse`) | A ledger table (Markdown or JSON) labeled **approx.** or **real**, with an optional cost line |
| `cost_model.py` | Turn usage into dollars: Bedrock tokens (input, output, cache read and cache write), AgentCore Memory events and records, Runtime vCPU and GB seconds, and Gateway calls. | Usage numbers, plus `pricing.yaml` | A cost table with one line per billed item |
| `prompt_lint.py` | Find cost and quality smells in system prompts and tool specs (rules below). | `.md`/`.txt` prompts, or `.json` tool lists or Converse requests | Findings with a rule ID, a severity and a fix |
| `fetch_prices.py` | Build `pricing.yaml` from the AWS Price List bulk API (public; no credentials). | Region | `pricing.yaml` with `source_url`, `publication_date` and `retrieved_on` |
| `cleanup.py` | List, then delete, the AgentCore Memory resources, AgentCore Runtimes and Bedrock Guardrails that carry this library's ownership tag (`pel:owner=prompt-engineering-library`). Untagged resources are never touched; Knowledge Bases are not covered. | `PEL_LIVE=1`; `--delete --yes` to delete | A list, or delete requests |
| `tokens.py` | Shared counting helpers: approximate counts offline, and the free Bedrock CountTokens API live. | Text or Converse messages | Token counts |
| `mocks/` | Run every example offline. `FakeBedrockRuntime` is one fake `bedrock-runtime` client that serves raw boto3, Strands `BedrockModel` and LangChain `ChatBedrockConverse`. It simulates prompt-cache writes and reads on identical prefixes. `FakeAgentCoreMemory` fakes short-term events and long-term records. | Scripted replies | Deterministic usage numbers |
| `../evals/run_evals.py` | Score prompt variants against a golden set with a rule-based judge. Offline it replays scripted outputs; live mode calls Bedrock after approval. | A dataset and prompt variants | A pass-rate table with the token and cost delta |

## Quick commands

Run these from the repository root with the virtual environment active.

```bash
# Ledger for a prompt spec; exit 1 if the input is over budget
python -m tools.token_budget examples/m07_bedrock_prompt_caching/spec.yaml --budget 4000

# Lint prompts and tool specs; --strict also fails on warnings
python -m tools.prompt_lint evals/prompts/*.md --strict

# Cost of 1,000 calls with a cached prefix
python -m tools.cost_model bedrock --model global.anthropic.claude-sonnet-5-5 \
    --input 300 --cache-read 2000 --output 250 --calls 1000

# AgentCore Memory for a month, and Runtime for one session
python -m tools.cost_model memory --events 100000 --avg-event-bytes 3000 --ltm-records 10000 --ltm-retrievals 20000
python -m tools.cost_model runtime --cpu-seconds 60 --memory 300x1,150x2,150x2.5

# Gateway CLI options (API calls, semantic searches, and indexed tool-months)
python -m tools.cost_model gateway --help

# Refresh prices (downloads the public Price List into .pricecache/)
python -m tools.fetch_prices --region us-east-1 --refresh

# Compare two prompt variants on the golden set (offline replay)
python -m evals.run_evals evals/prompts/ticket_verbose.md evals/prompts/ticket_compact.md
```

## Lint rules

| Rule | Severity | Finds | Why it matters |
|---|---|---|---|
| PL001 | error / warn | A per-request placeholder (`{{user_name}}`, `{current_date}`) is an error. A literal date or UUID is a warning. Both are flagged only in a cacheable prefix. | Any change in the prefix is a cache miss: you pay the cache-write rate again. |
| PL002 | warn | A duplicated line or rule | Wasted tokens on every call, and copies drift apart. |
| PL003 | warn | Shouted emphasis: MUST, NEVER, CRITICAL… | Current Claude models follow instructions closely and over-apply shouted rules (see the verification log). |
| PL004 | info | No output-format instruction | Unbounded output is the most expensive token type. |
| PL005 | warn | A tool description over the limit (default 120 approx. tokens) | Tool specs are sent on every call, even when unused. |
| PL006 | info | A long prompt without delimiters (XML tags, headings, fences) | Mixed instructions and data hurt accuracy. |
| PL007 | info | Filler phrases ("please", "I want you to", "as an AI") | Tokens that add no instruction. |
| PL008 | error | A prompt larger than `--max-tokens` | A hard budget for CI. |

## Counting modes

- **approx.** (default, offline): `ceil(chars / 4)` per text block, plus a fixed per-message overhead. This matches `langchain_core.messages.utils.count_tokens_approximately` defaults (`chars_per_token=4.0`, `extra_tokens_per_message=3.0`).
- **real** (live, opt-in): the Bedrock `CountTokens` API, which is free. You need AWS credentials and the `bedrock:CountTokens` permission.

## Cost model formulas

- Bedrock: `input × p_in + output × p_out + cache_write × p_cw + cache_read × p_cr`, using per-token prices from `pricing.yaml`. A `global.` model ID uses the global (cross-Region) tier when the Price List has one.
- Memory, short-term: `Σ events × clamp(size, 12 KB, 64 KB)` for ingestion and reads, priced per GB (decimal). Storage is actual size × GB-month.
- Memory, long-term: `records × p_record_month + retrievals × p_retrieval`. Built-in strategies and built-in-with-override strategies have different record prices.
- Runtime: `Σ active_cpu_seconds × vCPU × p_vcpu_hour / 3600 + Σ seconds × GB × p_gb_hour / 3600`, with CPU set to 0 during I/O wait. The default plan is `consumption_v2_arm`.
- Gateway: `invocations × p_api + searches × p_search + indexed_tools × months × p_tool_month`.

The tests in `tests/test_cost_model.py` reproduce the two worked examples on the [AgentCore pricing page](https://aws.amazon.com/bedrock/agentcore/pricing/). If they fail after a price refresh, the published prices changed.

## Live mode

Live mode is opt-in. Set `PEL_LIVE=1` and configure AWS credentials (see `.env.example`). Only two tools call AWS:

- `token_budget.py --live` calls CountTokens, which is free.
- `run_evals.py --live` calls Converse, which is billed. Keep `--max-tokens` small.

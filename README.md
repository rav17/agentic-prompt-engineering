# Agentic Prompt Engineering Library

A practical, hands-on library for designing prompts and context for agentic AI applications. It teaches prompt techniques from the fundamentals through tool-using agents, with a special focus on keeping Bedrock and AgentCore workloads accurate, safe and cost-aware.

The examples use original scenarios, Python, Amazon Bedrock, AgentCore Memory and Runtime, Strands Agents, and LangGraph. Runnable examples and tests use deterministic mocks by default; documentation fragments that are not standalone are identified as illustrative. Live AWS calls are opt-in and must be explicitly enabled.

## Learning paths

| Path | Start here |
|---|---|
| **Zero to advanced** | [How to use the library](docs/00-start-here/how-to-use.md) → [full curriculum](docs/00-start-here/curriculum.md#zero-to-advanced-milestones) → Modules 00–10 in order, ending with a case-study capstone |
| Prompt fundamentals | [Curriculum](docs/00-start-here/curriculum.md) → Modules 00–03; use the [pattern selector](docs/00-start-here/pattern-selector.md) when you already have a scenario |
| Build an agent | Modules 03–05 → the Strands and LangGraph guides in [Module 08](docs/00-start-here/curriculum.md#08-frameworks) |
| Reduce prompt and context costs | Modules 05–07 → [Tools and cost model](tools/README.md) |
| Build on AWS | [Choosing the AWS layer](docs/07-aws/choosing-the-aws-layer.md) → Bedrock and AgentCore lessons → framework guides → case studies → [optimization loop](docs/07-aws/agentcore-optimization/01-optimization-loop.md) |
| Improve a prompt that is failing | [Troubleshooting by symptom](docs/reference/troubleshooting.md) → [prompt iteration loop](docs/09-evaluation-and-safety/07-prompt-iteration-loop.md) → [prompt review checklist](docs/00-start-here/prompt-review-checklist.md) |
| Check what you learned | [Self-assessment](docs/00-start-here/self-assessment.md) |

The zero-to-advanced path starts with prompt anatomy, builds up through agent patterns, context design and cost control, then applies the techniques to AWS services and frameworks. Each full lesson includes a prompt template, bad-to-good example, agent-specific considerations, cost/quality guidance, exercises and sources. See the [full curriculum](docs/00-start-here/curriculum.md) for the stage outcomes, all modules and case studies.

## 15-minute quickstart

From the repository root, create a Python 3.11+ environment and install the pinned packages.

macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Windows (PowerShell):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

Every command in this library assumes the environment is active, so it uses plain `python`. Paths use forward slashes, which work on all three systems.

Start with the request anatomy example. It needs no AWS credentials and shows what one agent conversation sends to a model, call by call:

```bash
python -m examples.m00_request_anatomy.request_anatomy
```

Then run the prompt-caching lesson and its token ledger. Neither command needs AWS credentials:

```bash
python -m examples.m07_bedrock_prompt_caching.converse_raw
python -m tools.token_budget examples/m07_bedrock_prompt_caching/spec.yaml
```

Try the framework integrations:

```bash
python -m examples.m07_bedrock_prompt_caching.strands_agent
python -m examples.m07_bedrock_prompt_caching.langgraph_agent
```

New to prompt engineering? Follow the first-hour path in [how to use the library](docs/00-start-here/how-to-use.md). Read it before enabling live mode.

## Cost cheat-sheet

1. **Measure before optimizing.** Use `tools.token_budget` to split approximate or CountTokens input by system, tools, memory, history, retrieval and current user message.
2. **Reuse stable prefixes.** Keep static system instructions and tool schemas first; put dynamic user/session data after the cache boundary. Verify Bedrock cache-read and cache-write usage; caching is model-specific and not guaranteed.
3. **Send less context.** Retrieve relevant memory or documents just in time, limit tool-result size, trim or summarize old turns, and use isolated sub-agents only when they help.
4. **Right-size tools, outputs and models.** Use concise tool schemas, explicit output limits, and eval-backed model selection.
5. **Protect quality and safety.** Compare prompt variants on a golden set; never remove a rule that prevents unsafe or incorrect action just to reduce tokens.
6. **Model the full AWS bill.** `tools.cost_model` also estimates AgentCore Memory events and records, Runtime active CPU and memory, and Gateway calls. Prices are sourced from the AWS Price List in `tools/pricing.yaml`.
7. **Quote per conversation and enforce a ceiling.** Price a whole multi-turn conversation, not one call, give a low, expected and high monthly range, and cap turns, calls, input and output in code. See [From prompt size to a customer cost estimate](docs/06-small-prompts-and-cost/customer-cost-estimate.md).

Generated offline estimates are labeled **approx.** The prompt-caching example and seven case studies include reproducible token ledgers; case-study evals replay scripted outputs and do not establish model quality or live AWS savings. Live CountTokens results are labeled **real**. No live AWS call, resource creation or billable evaluation is part of the default workflow.

## Project map

- `docs/` — curriculum, prompt techniques, AWS and framework lessons, case studies and references (including the [glossary](docs/reference/glossary.md), [troubleshooting](docs/reference/troubleshooting.md), an [OWASP risk map](docs/reference/owasp-llm-risk-map.md) and the [repository assessment](docs/reference/REPOSITORY_ASSESSMENT.md))
- `examples/` — runnable examples and offline tests
- `templates/` — copy-paste prompt templates for modules 01–05, generated from the lessons (see [templates/README.md](templates/README.md))
- `capstone/` and `workforce/` — the capstone application in Strands and LangGraph, its [walkthrough](capstone/WALKTHROUGH.md) and its [deployment guide](capstone/DEPLOY.md) for AgentCore Runtime, Gateway and Memory
- `tools/` — token budgets, cost calculations, prompt linting, pricing snapshot and mocks
- `evals/` — golden datasets and prompt comparison runner
- `learning materials/` (outside this repository) — source material for paraphrased course concepts

## Development

```bash
python -m ruff check tools evals tests examples
python -m ruff format --check tools evals tests examples
python -m pytest -p no:cacheprovider -q
```

See [CONTRIBUTING.md](CONTRIBUTING.md), [CITATIONS.md](CITATIONS.md) and [the verification log](docs/reference/verification-log.md).

## License

Code is MIT licensed. Documentation is licensed under [CC BY 4.0](docs/LICENSE.md). Course transcripts, videos and templates supplied as learning material remain their respective owners' copyrighted works; this repository paraphrases concepts and uses original examples.

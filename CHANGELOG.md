# Changelog

## Unreleased
- Show the actual prompts in all six case studies. Each page now has a "The two prompts" section with the naive and optimized system prompts copied from `evals/prompts/case_studies/`, plus notes limited to what the text shows (for example, the naive travel prompt treats silence as consent). `tests/test_case_study_prompts.py` keeps the copies identical to the files, and `tests/test_case_study_ledgers.py` checks that every token ledger row (48 in total) equals what `tools.token_budget` computes. Add verification status to the case-study sources and scope the long-document ordering advice to long inputs.
- Close R3: Anthropic's "Long context prompting" section advises long documents at the top and the query at the end for inputs of about 20,000 tokens or more (up to 30 percent better quality in its own tests, quoted only as a claim). The advice is now scoped to long inputs in four lessons.
- Verify `g-agentcore-runtime` against the AWS lifecycle, Harness, quota and pricing pages (all defaults and limits confirmed), add a worked CPU-versus-memory example without prices, and replace its quiz with scenarios. Replace two stale claims in `c-context-hygiene` with real numbers from the compaction and retrieval examples.
- Rename the project to `agentic-prompt-engineering` (the `name` in `pyproject.toml`; the README title already used "Agentic Prompt Engineering Library"). The `PEL_` environment-variable prefix is unchanged. Add the course material (`learning materials/`, videos, transcripts, the Coursera PDF) to `.gitignore` so it cannot be committed.
- Verify in a clean environment: the full suite passes on Python 3.12.10 at the pinned versions (592 passed, ruff clean). Pin `pytest` and `ruff` in `requirements-dev.txt` so CI cannot drift when a newer release formats code differently. Record the run in `docs/reference/verification-log.md`.
- Rewrite all 36 lessons in modules 01 to 05 with reusable templates, worked bad-to-good examples, computed approximate token ledgers, scenario quizzes and dated sources. Lessons now run 1,500 to 3,400 prose words each, up from about 650.
- Add 15 runnable offline examples under `examples/m01_*` to `examples/m05_*` (ReAct loop, router, self-consistency vote, prompt chain, confirmation gate, tool results, error recovery, compaction, context budget, just-in-time retrieval, template check, flipped slots, safe delimiters, output validation, grounding check). None call AWS.
- Mark the lessons that link a runnable example in the curriculum.
- Add `templates/` (36 files plus an index), generated from lesson Section 3 by `python -m tools.templates`. `tools/templates.py` can also fill placeholders and refuses to leave one empty. `tests/test_templates.py` fails if the files drift from the lessons.
- Rewrite the three entry pages a beginner reads first: `tokens-101`, `prompt-anatomy` and `how-to-use`. Add `examples/m00_request_anatomy`, a 5-call support conversation whose per-call input (275, 321, 358, 433, 463 tokens, approx.) the lessons use. `how-to-use` now has a first-hour path and a map from each Coursera module to the library lessons.
- Replace the recall-style quizzes ("question? Answer: one sentence") in eight lessons with scenario questions whose answers reason from the lesson: prompt injection, memory poisoning, guardrails and least privilege, regression and A/B tests, golden datasets, the Strands and LangGraph guides, and the framework comparison. Add `tests/test_lesson_structure.py` (141 checks), which keeps every full lesson on the ten-section template (case studies on theirs), requires an exercise solution and a quiz with answers in `<details>`, and rejects inline "Answer:" lines.
- Fix wording written for the build process, not the learner: remove "this phase" and "intentionally left unchanged" notes, and turn "Preserve unresolved item Q4" instructions in lesson pitfall lists into advice a learner can act on (measure it in your own account). Correct the cost-playbook README, which still said prices never appear in prose. Add a "Where to start" section to the 38-technique summary.
- Re-verify sources. Sixteen distinct pages that lessons marked "carried over; not re-fetched" were fetched on 2026-12-13, and 86 source lines now state what each fetch confirmed (scope only, not every sentence). Two more AWS pages (extended and adaptive thinking) were fetched and added to `CITATIONS.md` with the Nova 2 thinking page. This corrected a wrong citation in `chain-of-thought` and added a missing warning: **on Claude 5 and later models adaptive thinking is on by default, so thinking is produced and billed as output even when a request never mentions it.** The warning is in `chain-of-thought`, `inference-parameters` and technique 23 of the cost playbook.
- Resolve the dollar-figure policy (open question R6). `tests/test_doc_prices.py` now requires the price snapshot date on every page that quotes prices, forbids price figures on other pages, and checks that each case study's figures equal what `tools.token_budget` computes. The seven pages that lacked the date now state it. `CONTRIBUTING.md` documents the rule.
- Add `tests/test_doc_links.py`, which checks every relative link and `#anchor` in all Markdown files (88 files today).
- Make every documented command portable. The README quickstart now covers macOS, Linux and Windows. Fifteen docs no longer use `.\.venv\Scripts\python.exe` or backslash paths; commands use plain `python` and forward slashes. All 43 documented offline `python` commands were run: 42 exit 0, and the one that exits 1 (`--budget 100`) is the lesson's intended over-budget demonstration.
- Rewrite the code and quiz of `09-evaluation-and-safety/01-llm-as-judge.md`: add a runnable verdict validator and decision gate (hard checks first, policy flag and contradictions go to a person), and replace the restating quiz with scenario questions.
- Add `tests/test_lesson_snippets.py`, which runs every Python block that a lesson labels **Runnable**, in every lesson folder (25 today). It found one lesson (`roles-system-prompts`) whose "runnable" snippet used an undefined name. The snippet now embeds the prompt and prints the stated `266`.

- Correct the AgentCore Memory cost guidance: retrieved context remains in default Strands conversation history; document and test post-invocation cleanup for per-turn re-retrieval, including tool loops and restored sessions.
- Explain in Tokens 101 that stable prompt instructions are authored once but included again in each model request.
- Add Module 06 lesson [From prompt size to a customer cost estimate](docs/06-small-prompts-and-cost/customer-cost-estimate.md). It covers:
  - cost per resolved outcome, and a turn-by-turn conversation cost model with history growth;
  - a low, expected and high monthly range;
  - AgentCore Memory and Runtime totals;
  - per-conversation ceilings enforced with a Strands hook and LangChain limit middleware (verified offline);
  - AWS Budgets AI cost budget backstops;
  - a one-page customer estimate template.
- Link the lesson from the curriculum, the Module 06 README, the measurement page and the README cost cheat-sheet, and record its sources in `CITATIONS.md` and the verification log.

## 0.1.0 - 2026-12-13

- Initialize the Agentic Prompt Engineering Library scaffold, pinned tooling and offline mocks.
- Add token budgeting, cost modeling, prompt linting, scripted evals and research verification notes.
- Add the first runnable Bedrock prompt-caching lesson for raw Converse, Strands and LangGraph.

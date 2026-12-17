# Contributing

Contributions should make prompt engineering easier to learn and apply in production agents. Keep changes scoped, support claims with sources, and prefer runnable offline examples.

## Lesson template

This is version 2 of the template. The heading keeps its original anchor (`#lesson-template`) so existing links keep working.

Every full lesson keeps these ten numbered sections, in this order. The section titles must keep the key phrases shown in bold, because `tests/test_lesson_structure.py` enforces them. What changed in v2 is the internal structure of each section, so a learner can orient before reading prose. New lessons follow v2. Every ten-section page already carries it: all lessons have the takeaway, the At a glance table and the placement note, and the case studies have the At a glance table (they have no "Why it matters" section and no copyable template). Pages that pack several sub-lessons may open section 2 with the topic-table form, **At a glance.**, instead of the six-row form. `tests/test_lesson_v2.py` fails if a page loses a piece or lets the table run into the next paragraph.

1. **Why it matters** for agents — open with one bolded takeaway line, `**In one sentence:** <the technique in one sentence>`, then 3–4 sentences connecting it to agents.
2. **The technique** — open with an **At a glance** table (mechanism, inputs, output, use when, skip when, cost shape), then the definition and steps in prose, then the use-it and avoid-it lists. Link the two hardest terms to the glossary on first use.
3. **Template** — copyable prompt with `{{placeholders}}`, each block introduced by a bold lead-in such as `**Chat version:**`. End the section with a **Where this template sits in the full request** note that says which part of the request the block fills (system prompt, user message, tool description or request-side setting), what sits before and after it, and one prefix or caching consequence. The files in `templates/` are generated from this section. After editing it, run `python -m tools.templates`; a test fails if the two drift apart.
4. **Bad -> good** — an original example, the improved version, and a **What changed** list naming each improvement.
5. **Token and cost** impact — a ledger produced by `tools/`; label estimates **approx.** or live counts **real**.
6. **Agentic twist** — effects in tool loops, memory or multi-agent flows, as short bullets.
7. **Framework snippets** — Strands and LangGraph snippets, runnable where relevant. Mark **Runnable** only for code that runs standalone offline, and quote the output you actually got.
8. **Pitfalls** — one line each, imperative, each naming the consequence.
9. **Exercise and self-check quiz** — exercise solution inside `<details>` and 3 quiz questions with answers.
10. **Sources** — official URLs and the date each was checked.

The v2 additions exist because they front-load orientation: the one-sentence takeaway answers "should I keep reading?", and the At a glance table answers "what is this and does it fit my case?" before any dense prose. Both fit inside the enforced sections, so no heading changes were needed.

Not every page has to be a lesson. A how-to or reference page, such as a set of questions with answers, a decision table or a step-by-step setup, may use the format that explains it best. Do not number its headings `## 9.` and `## 10.`: the structure test treats any page with a `## 9.` heading as a full lesson. Keep the other rules: sources with fetch dates, approx. or real labels, and runnable code marked **Runnable** only when it runs. [Memory in practice](docs/07-aws/agentcore-memory/04-memory-in-the-prompt-and-through-gateway.md) is an example.

Case studies keep their own ten sections (scenario through sources, enforced by the same test) and show the naive and optimized prompts exactly as the files under `evals/prompts/case_studies/` hold them, so the page, the evals and the token ledgers cannot drift apart. Case-study section 3 opens with the same **At a glance** table convention as lesson section 2; the DevOps self-healing case study is the reference example.

## Content and examples

- Paraphrase course transcripts and vendor material. Do not copy learning-material templates, examples or transcript passages verbatim. Cite ideas and write original examples.
- Verify model IDs, prices, token limits, API names, package APIs and deprecations against current primary sources. Record the date and URL in `CITATIONS.md` and `docs/reference/verification-log.md`.
- Never invent measured token counts, savings or costs. Use the `tools/` output and commit it with the lesson. Store prices only in `tools/pricing.yaml`. A page may quote a dollar figure only as the worked output of a repo command, only on a page listed in `tests/test_doc_prices.py`, and only with the price snapshot date stated on that page. `tests/test_doc_prices.py` fails when the snapshot is refreshed, when an unlisted page starts quoting prices, or when a case study's figures stop matching the tools. After `python -m tools.fetch_prices`, rerun the commands in those pages and update them.
- New examples run offline first with `tools/mocks/`. Live calls must be opt-in via `PEL_LIVE=1`, use conservative output limits and never create billable resources without approval.
- Add focused tests for behavior introduced or fixed. Avoid tests that only restate a constant or implementation detail.
- Preserve prompt quality and safety. Demonstrate that shrinking a prompt does not degrade task outcomes; explain when not to shrink.

## Style

- Use plain language, short paragraphs, descriptive headings and tables when comparing options.
- Keep examples minimal, complete and type-safe. Comment only when code needs clarification.
- Put dynamic content after stable reusable prefixes. Label approximate counts clearly.
- Use Markdown links for sources and relative links for repository files.
- Run Ruff, codespell and the relevant pytest selectors before submitting. CI also scans each push for secrets.
- Tag every AWS resource an example creates with `tools.cleanup.owner_tags()` (or `owner_tag_list()` for Bedrock), so `python -m tools.cleanup` can remove it.

## Local checks

```bash
python -m ruff check tools evals tests examples
python -m ruff format --check tools evals tests examples
codespell
python -m pytest -p no:cacheprovider -q
```

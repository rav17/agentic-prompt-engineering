# Contributing

Contributions should make prompt engineering easier to learn and apply in production agents. Keep changes scoped, support claims with sources, and prefer runnable offline examples.

## Lesson template

Every full lesson should contain these ten sections:

1. **Why it matters for agents** — 3–4 sentences connecting the technique to agents.
2. **The technique** — plain definition, when to use it and when to avoid it.
3. **Template** — copyable prompt with `{{placeholders}}`. The files in `templates/` are generated from this section. After editing it, run `python -m tools.templates`; a test fails if the two drift apart.
4. **Bad → good** — an original example and what changed.
5. **Token and cost impact** — a ledger produced by `tools/`; label estimates **approx.** or live counts **real**.
6. **Agentic twist** — effects in tool loops, memory or multi-agent flows.
7. **Framework snippets** — Strands and LangGraph snippets, runnable where relevant.
8. **Pitfalls** — model/version caveats, quality risks and safety implications.
9. **Exercise and self-check quiz** — exercise solution inside `<details>` and 3 quiz questions with answers.
10. **Sources** — official URLs and the date each was checked.

Not every page has to be a lesson. A how-to or reference page, such as a set of questions with answers, a decision table or a step-by-step setup, may use the format that explains it best. Do not number its headings `## 9.` and `## 10.`: the structure test treats any page with a `## 9.` heading as a full lesson. Keep the other rules: sources with fetch dates, approx. or real labels, and runnable code marked **Runnable** only when it runs. [Memory in practice](docs/07-aws/agentcore-memory/04-memory-in-the-prompt-and-through-gateway.md) is an example.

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

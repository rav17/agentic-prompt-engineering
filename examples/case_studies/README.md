# Case-study measurement inputs

The YAML files in this directory are the source inputs for the seven per-section ledgers in [`docs/10-case-studies/`](../../docs/10-case-studies/). Each pair holds one representative request's system, tools, memory, history, retrieved context, user message and expected output cap. The SRE tool catalogs are synthetic fixtures, not a production Gateway catalog.

Run a pair of approximate ledgers from the repository root, for example:

```bash
python -m tools.token_budget examples/case_studies/retail_naive.yaml
python -m tools.token_budget examples/case_studies/retail_optimized.yaml
```

The estimates use the default configured model and the rates in `tools/pricing.yaml`. Retail's optimized spec assumes the stable tool/system prefix is eligible and reused for four calls; verify current model support, minimum size, TTL and actual cache usage before treating the estimate as a forecast. Memory, Knowledge Base, Gateway, Guardrails, Runtime and non-model service charges are excluded from these token-only calculations.

The prompt and dataset fixtures live under `evals/prompts/case_studies/` and `evals/datasets/case_studies/`. Run all seven scripted contract checks with:

```bash
python -m pytest -p no:cacheprovider -q tests/test_case_studies.py
```

The fake replays `reference_output` rather than calling a model. Passing results validate parsing, checks and fixture wiring only; they do not establish non-inferiority, grounding, retrieval quality or real AWS behavior. No case-study evaluation calls AWS.


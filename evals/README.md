# Prompt evaluations

The offline runner compares prompts against the golden dataset in `datasets/`. Responses in each case are scripted; this verifies parsing, scoring, token accounting and failure reporting. Offline pass rates **do not** establish that a prompt is high quality or that a model will behave the same way.

Run from the repository root:

```bash
python -m evals.run_evals evals/prompts/ticket_verbose.md evals/prompts/ticket_compact.md
```

Live evaluation invokes Bedrock and can incur charges. It is gated by `PEL_LIVE=1` and `--live`; select a small `--max-tokens`, check `PEL_MODEL_ID` and AWS Region, and use a small dataset. Never use live mode without explicit authorization for the run.

When adding an eval, include a focused golden case for the behavior being changed, retain safety and correctness checks, and report both pass rate and token/cost effects. Do not treat a token reduction as a quality win if accuracy regresses.

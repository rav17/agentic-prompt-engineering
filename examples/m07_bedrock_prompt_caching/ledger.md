# Acme Outdoor prompt-caching ledger

Generated on 2026-12-13 from the example's `spec.yaml` using `python -m tools.token_budget`. All counts
are **approx.** (`ceil(characters / 4)` plus message overhead), and the cost estimate uses the dated
`tools/pricing.yaml` snapshot. These are comparison numbers for this fixed teaching example, not a
prediction of production usage or a bill.

## Per-section budget and estimated cost

**acme-outdoor-support-cached-prefix** - model `global.anthropic.claude-sonnet-5-5` - counts **approx.**

| Section | Tokens | Share of input |
|---|---:|---:|
| system | 1,119 | 79% |
| tools | 283 | 20% |
| user | 16 | 1% |
| **input total** | **1,418** | 100% |
| output (expected) | 100 | |

Estimated cost per call (no caching): **$0.003836**. Per session (3 calls, cached: tools, system):
**$0.006881**. Prices from `tools/pricing.yaml` (global tier).

## Mock Converse usage by turn

Generated with `python -m examples.m07_bedrock_prompt_caching.converse_raw`. The fake returns scripted
`OK` replies and approximate counts; it is not an AWS service response.

| Design | Turn | `inputTokens` | `cacheReadInputTokens` | `cacheWriteInputTokens` |
|---|---:|---:|---:|---:|
| Uncached | 1 | 1,418 | 0 | 0 |
| Uncached | 2 | 1,415 | 0 | 0 |
| Uncached | 3 | 1,418 | 0 | 0 |
| Stable prefix | 1 | 16 | 0 | 1,402 |
| Stable prefix | 2 | 13 | 1,402 | 0 |
| Stable prefix | 3 | 16 | 1,402 | 0 |
| Timestamp in system prefix | 1 | 16 | 0 | 1,412 |
| Timestamp in system prefix | 2 | 13 | 0 | 1,412 |
| Timestamp in system prefix | 3 | 16 | 0 | 1,412 |

Changing the system prefix deliberately prevents reuse in this deterministic fake. Real Bedrock cache
reuse is best-effort and must be checked in the actual response usage.

# Model IDs used by examples

**Research snapshot: 2026-12-13.** Model availability varies by Region, account, endpoint, API and date. Check the linked AWS model cards and regional availability immediately before a live run. These are candidates, not a guarantee of entitlement.

| Use | Model ID | Why listed | Verify |
|---|---|---|---|
| Main prompt-caching examples | `global.anthropic.claude-sonnet-5-5` | Appears in the Bedrock cache-support and Price List data checked for this library. Current AWS docs list the model's explicit cache minimum as 512 tokens and TTLs as 5 minutes or 1 hour. | Bedrock [model support](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html#prompt-caching-models), [regional availability](https://docs.aws.amazon.com/bedrock/latest/userguide/models-region-compatibility.html) |
| Small-model example setting | `amazon.nova-lite-v1:0` | Candidate for routing and extraction experiments; compare against a task-specific eval before choosing it. | Bedrock [model support](https://docs.aws.amazon.com/bedrock/latest/userguide/models-supported.html), regional availability |
| Other Nova candidates | `amazon.nova-micro-v1:0`, `amazon.nova-pro-v1:0`, `amazon.nova-2-lite-v1:0` | Consider only after verifying availability and task quality. Nova explicit caching has model-specific limits; implicit reuse is not reported or billed as cache reads. | Bedrock [prompt caching](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html) |

The project reads `PEL_MODEL_ID`, `PEL_SMALL_MODEL_ID` and `AWS_REGION` from the environment (or `.env` in a CLI entry point). Keep model IDs in this reference and configuration, not lesson prose. Change the default only with source verification and an offline test.

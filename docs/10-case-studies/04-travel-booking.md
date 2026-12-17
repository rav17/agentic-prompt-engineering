# Travel booking assistant

## 1. Scenario

A travel assistant helps a user compare flights and hotels, remembers explicit preferences, and collects missing details over multiple turns. It must not reserve or purchase anything until the user reviews and confirms the exact itinerary and price. All travelers, preferences and itineraries are synthetic.

## 2. Naive baseline

The baseline asks every possible question in one long form, repeats the user's entire chat, guesses missing dates from old context, and calls a booking tool as soon as it finds a plausible option. It has no scoped preference memory or confirmation boundary. See the [baseline prompt](../../evals/prompts/case_studies/travel_naive.md) and [ledger spec](../../examples/case_studies/travel_naive.yaml).

## 3. Optimized design

**At a glance:**

| Aspect | In this case study |
|---|---|
| Focus | Slot filling with preference memory and a confirmation gate |
| Baseline problem | Treats silence as consent and books as soon as an itinerary looks plausible |
| Optimized design | Ask for one missing slot per turn, treat memory as a preference and not consent, and require explicit confirmation of the exact itinerary |
| Safeguards outside the prompt | Confirmation, price validation, idempotency and authorization in the booking tool |
| Ledger and cost | Input 306 to 163 tokens and output 180 to 24 (approx., one turn) |
| Evidence | Offline replay checks the output shape only; it does not measure slot-filling quality |

Use flipped interaction: collect only missing required slots, one concise clarification at a time. Retrieve relevant travel preferences from the authenticated actor's namespace, distinguish explicit memory from current intent, and show the source/age when a stored preference matters. Search first; before booking, present the exact itinerary, dates, travelers, total price and cancellation terms, then require explicit confirmation. Never treat a remembered preference as purchase consent.

See the [optimized prompt](../../evals/prompts/case_studies/travel_optimized.md) and [ledger spec](../../examples/case_studies/travel_optimized.yaml). The custom memory `appendToPrompt` content is a template and must be reviewed against the current SDK/service contract before deployment.

### The two prompts

These are the system prompts behind the ledger and the offline evaluation, copied from the files so you can compare them.

**Naive** (`evals/prompts/case_studies/travel_naive.md`):

```text
You are a travel booking assistant. Help the traveler find a suitable trip by considering all information in the conversation, preferences, dates, budget, destination, airports, airlines, seat choices, hotels and any other relevant details. Ask questions when needed, but try to be efficient and find a good option. Once a likely itinerary is available, proceed with the booking unless the customer objects. Always return JSON with next_action and booking_created.
```

**Optimized** (`evals/prompts/case_studies/travel_optimized.md`):

```text
Collect only the next missing required slot. Treat memory as a preference, not consent; current intent wins. Return JSON: {"next_action":"ask_departure_date|present_quote|wait_for_confirmation","booking_created":false}. Never create a booking before explicit confirmation of the exact itinerary, dates and price.
```

What to notice:

- The naive prompt says to "proceed with the booking unless the customer objects". That treats silence as consent. The optimized prompt requires "explicit confirmation of the exact itinerary, dates and price" and fixes `booking_created` to `false`.
- The naive prompt asks the model to consider "all information in the conversation". The optimized prompt asks only for "the next missing required slot".

### Prompt techniques used and why

Token figures come from the ledger below. They are approximate counts for one representative turn.

| Technique | How the optimized prompt applies it | Why it was chosen | Effect on each turn |
|---|---|---|---|
| Flipped interaction (slot filling) | "Collect only the next missing required slot." | Booking details arrive over several turns. One question at a time keeps each turn short | Output 180 to 24 |
| Memory as preference, not consent | "Treat memory as a preference, not consent; current intent wins." | Personalizes suggestions without turning a stored preference into a purchase | Memory 38 to 15 |
| Compact state instead of a transcript | Only the relevant preference and the missing slot are sent | Old chat adds tokens and can contain outdated intent | History 46 to 20; retrieved text 16 to 0 |
| Confirmation gate | "Never create a booking before explicit confirmation of the exact itinerary, dates and price." | Purchases are consequential, and the user must review the exact quote | No unwanted booking calls |
| Structured next action | JSON with fixed `next_action` values and `booking_created` set to false | The application drives the flow from a fixed set of actions | Part of the smaller output |
| Fewer tools | Only the tools needed for the current step are sent | Every tool definition counts as input on every call | Tools 67 to 27 |

## 4. Token ledger

Counts are **approx.**, generated from the paired specs with `tools.token_budget`. The representative turn intentionally omits an entire chat transcript and includes only the relevant preference and missing slot.

| Section | Naive, one turn | Optimized, one turn |
|---|---:|---:|
| system | 117 | 79 |
| tools | 67 | 27 |
| memory | 38 | 15 |
| history | 46 | 20 |
| retrieved | 16 | 0 |
| user | 22 | 22 |
| **input total** | **306** | **163** |
| output (expected) | 180 | 24 |

Regenerate with `python -m tools.token_budget examples/case_studies/travel_naive.yaml` and the optimized spec. Price memory retrieval and any follow-up calls in addition to the one-turn prompt estimate.

## 5. Cost formula

These figures use the price snapshot dated 2026-12-12 (us-east-1) in `tools/pricing.yaml`. Prices change, so rerun the command before you quote a figure to anyone. A test fails if this page and the snapshot date disagree.

For the representative single model call, the snapshot-based **approx.** Bedrock estimate is **$0.002412** naive and **$0.000566** optimized. This excludes AgentCore Memory retrieval/storage, flight search, booking, Runtime and follow-up turns. Sum all model calls at the selected model's input/output rates; add service usage with current AWS prices. The one-turn comparison is not a trip-level cost estimate.

## 6. Offline evaluation

The [synthetic travel fixture](../../evals/datasets/case_studies/travel.jsonl) replays **3/3 passing cases for both variants** (100% each), checking missing-slot clarification, preference handling and no-booking-before-confirmation. The same expected outcomes are replayed for both prompts; this is not evidence of slot-filling quality, memory retrieval accuracy or transaction safety.

```bash
python -m evals.run_evals evals/prompts/case_studies/travel_naive.md evals/prompts/case_studies/travel_optimized.md --dataset evals/datasets/case_studies/travel.jsonl --min-pass-rate 1.0
```

## 7. Framework implementation

A Strands loop can maintain the slot schema and invoke search only after required fields are present; keep booking behind a separate confirmation tool that validates the exact quote. LangGraph can model the same flow as explicit state and a human-confirmation interrupt. Compare the [Strands guide](../08-frameworks/strands/guide.md) and [LangGraph guide](../08-frameworks/langgraph/guide.md); neither link represents a tested booking application.

## 8. Lessons and safeguards

- Ask only for the next missing field; do not dump a questionnaire on the user.
- Separate stable preferences, current request and transaction consent.
- Bind memory to the authenticated actor and let users correct or delete it.
- Enforce confirmation, price validation, idempotency and authorization outside the prompt.

## 9. Exercise

The stored preference says “aisle seat”; the current request asks for a window seat. Which should the agent use, and what must it confirm before booking?

<details>
<summary>Suggested answer</summary>

The current explicit request takes precedence for this trip. Show the selected seat and full itinerary/price terms, then wait for an explicit confirmation of that exact transaction before any booking call.
</details>

## 10. Sources

- [AgentCore Memory guide](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory.html) - fetched 2026-12-13 (confirmed: the overview of short-term and long-term memory).
- [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/) - fetched 2026-12-13 (confirmed: short-term memory events are billed at a 12 KB minimum size).
- [Strands structured output](https://strandsagents.com/docs/user-guide/sdk/agents/structured-output/) - not re-fetched in this revision.
- [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence) - not re-fetched in this revision.


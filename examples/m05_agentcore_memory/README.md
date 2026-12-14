# AgentCore Memory: choosing strategies and putting memory into prompts

| File | What it does |
|---|---|
| `config.py` | Builds the `CreateMemory` request recommended for a user-facing agent: user preference and semantic strategies at actor scope, summary at session scope, episodic optional. Rejects unsafe namespaces (no trailing slash, no `{actorId}`, unknown variables) and retention values outside the documented limits. |
| `prompt_memory.py` | One `RetrieveMemoryRecords` request per namespace with an explicit `topK`; record selection by score, duplicates and token budget; a labelled `<user_memory>` block for the latest user turn; the one-sentence rule for the system prompt. |
| `demo.py` | The same recall two ways: Strands' `AgentCoreMemorySessionManager` and the framework-free helpers, against the offline `FakeAgentCoreMemory`. |

## Run from the repository root

```bash
python -m examples.m05_agentcore_memory.demo
python -m pytest examples/m05_agentcore_memory -q
```

## Expected output (offline, abridged)

```text
Strands session manager
  system prompt unchanged: True
  injected into the latest user message:
    <user_context>Prefers the cheapest hotel for crews; flights with at most one stop.
    Their welding crew is based in Pune.</user_context>

Framework-free assembly
  memory adds about 43 tokens to this turn
<user_memory>
<preferences> ... </preferences>
<facts> ... </facts>
<session_summary> ... </session_summary>
</user_memory>
Plan hotel and flights for the Houston welding crew next week.
```

The seeded memory also holds an irrelevant fact ("biryani") and another user's preference ("business class"). Neither reaches the prompt: the first is below the relevance threshold, and the second is in another actor's namespace.

## What is and is not tested

* Request shapes for `CreateMemory` and `RetrieveMemoryRecords` are validated with botocore `Stubber` against the service model. That caught a real error in an earlier draft: `recordExpirySpecification` takes the expiry in days *or* the `REMOVE` action, not both.
* `FakeAgentCoreMemory` scores by word overlap, not embeddings, and does not run extraction. Real thresholds must be tuned on your own records.
* Nothing creates a Memory resource. Calling `create_memory` with this request in your account creates a billable resource.

Lesson: [AgentCore Memory strategies for user-facing agents](../../docs/07-aws/agentcore-memory/03-strategies-for-user-facing-agents.md).

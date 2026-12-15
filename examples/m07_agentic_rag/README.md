# Agentic RAG over a Bedrock Knowledge Base: how the prompt is built

Lesson: [Prompt building for agentic RAG with Knowledge Bases](../../docs/07-aws/bedrock/05-agentic-rag-prompt-building.md).

This example builds the exact requests an agent sends when it answers from an Amazon Bedrock Knowledge Base, and shows how they change call by call. Everything runs offline: the Knowledge Base and the model are scripted, and botocore's `Stubber` checks every request against the real service models (`bedrock-agent-runtime` and `bedrock-runtime`, botocore 1.44.23).

| File | What it shows |
|---|---|
| `kb.py` | `Retrieve` and `RetrieveAndGenerate` requests; the access filter built from the authenticated `Identity`; evidence selection (score, duplicates, source allow-list, token budget); a search tool with a per-run call limit; Knowledge Base prompt templates and their required placeholders |
| `prompt_builder.py` | The Converse request layout (cached system rules, cached tool list, trimmed history, latest user turn, tool results); pre-retrieval in one call; a bounded agentic loop; citation checking |
| `demo.py` | The same two-part question answered both ways, with approx. input tokens per call |
| `test_example.py` | 25 tests: request shapes, filter cannot be changed by the model, search budget, injection stays inside salted tags, history trimming, answer validation |

Run it:

```bash
python -m examples.m07_agentic_rag.demo
python -m pytest -p no:cacheprovider -q examples/m07_agentic_rag
```

What the demo prints (scripted model, approx. tokens):

* Agentic retrieval made 2 searches and 3 model calls, with input of about 247, 324 and 378 tokens. Each call re-sends the evidence gathered so far in the turn.
* Pre-retrieval made 1 search and 1 call of about 223 tokens, but it never retrieved the flight rule, so a correct answer must report that part as `unknown`. The citation check rejects an answer that cites the flight rule anyway.
* The source allow-list (`s3://policy/`) removes an uploaded note containing an injection before it reaches the prompt.

These numbers come from scripted replies. They show how the prompt is built and how it grows, not model quality or real AWS cost. To use a real Knowledge Base, pass a `bedrock-agent-runtime` client (see `examples/m05_framework_memory/kb_retriever.live_client`, which needs `PEL_LIVE=1`), and a real Converse function.

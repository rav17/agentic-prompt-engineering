# Agentic RAG over a Bedrock Knowledge Base: how the prompt is built

Lessons: [Prompt building for agentic RAG with Knowledge Bases](../../docs/07-aws/bedrock/05-agentic-rag-prompt-building.md) and [RAG prompt-building best practices](../../docs/07-aws/bedrock/06-rag-prompt-best-practices.md).

This example builds the exact requests an agent sends when it answers from an Amazon Bedrock Knowledge Base, and shows how they change call by call. Everything runs offline: the Knowledge Base and the model are scripted, and botocore's `Stubber` checks every request against the real service models (`bedrock-agent-runtime` and `bedrock-runtime`, botocore 1.44.23).

| File | What it shows |
|---|---|
| `kb.py` | `Retrieve` and `RetrieveAndGenerate` requests; the access filter built from the authenticated `Identity`; evidence selection (score, duplicates, source allow-list, token budget); a search tool with a per-run call limit; Knowledge Base prompt templates and their required placeholders |
| `prompt_builder.py` | The Converse request layout (cached system rules, cached tool list, trimmed history, latest user turn, tool results); pre-retrieval in one call; a bounded agentic loop; citation checking |
| `demo.py` | The same two-part question answered both ways, with approx. input tokens per call |
| `practices.py` | Query rewriting for follow-ups (with fallback), passage headers (title, section, updated date), dropping superseded versions, ordering strongest passages at both ends, recall@k and mean reciprocal rank |
| `practices_demo.py`, `retrieval_cases.json` | Each practice applied to scripted passages; two retrieval settings compared on labelled questions |
| `test_example.py` | 25 tests: request shapes, filter cannot be changed by the model, search budget, injection stays inside salted tags, history trimming, answer validation |
| `test_practices.py` | 20 tests: when to rewrite, rewrite request and fallback, headers, freshness, ordering, metrics against hand calculations |

Run it:

```bash
python -m examples.m07_agentic_rag.demo
python -m examples.m07_agentic_rag.practices_demo
python -m pytest -p no:cacheprovider -q examples/m07_agentic_rag
```

What the demo prints (scripted model, approx. tokens):

* Agentic retrieval made 2 searches and 3 model calls, with input of about 247, 324 and 378 tokens. Each call re-sends the evidence gathered so far in the turn.
* Pre-retrieval made 1 search and 1 call of about 223 tokens, but it never retrieved the flight rule, so a correct answer must report that part as `unknown`. The citation check rejects an answer that cites the flight rule anyway.
* The source allow-list (`s3://policy/`) removes an uploaded note containing an injection before it reaches the prompt.
* `practices_demo` rewrites "and in Lisbon?" into a standalone query, drops the 2024 version of the hotel rule, and scores two retrieval settings: recall@3 of 0.62 and 1.00, MRR of 0.58 and 1.00 (scripted rankings).

These numbers come from scripted replies. They show how the prompt is built and how it grows, not model quality or real AWS cost. To use a real Knowledge Base, pass a `bedrock-agent-runtime` client (see `examples/m05_framework_memory/kb_retriever.live_client`, which needs `PEL_LIVE=1`), and a real Converse function.

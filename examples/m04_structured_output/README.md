# Structured output with Pydantic

Turn a free-text request into a validated `Classification` object that code can branch on.

| File | What it shows |
|---|---|
| `strands_structured.py` | `Agent(structured_output_model=Classification)`, then `result.structured_output`. |
| `langgraph_structured.py` | `create_agent(response_format=Classification)`, then `state["structured_response"]`. |
| `validate_retry.py` | Framework-free validate-and-retry: feed the Pydantic error back at most twice, then stop. |

Both framework versions use the *small* model ID (`PEL_SMALL_MODEL_ID`) because classification does not need a large model. Both register the schema as a tool the model must call. That is why the scripted reply in the offline run is a tool request named `Classification`.

## Run from the repository root

```bash
python -m examples.m04_structured_output.strands_structured
python -m examples.m04_structured_output.langgraph_structured
python -m examples.m04_structured_output.validate_retry
python -m pytest examples/m04_structured_output -q
```

Expected output of the first two (scripted model):

```json
{
  "category": "mobilization",
  "missing_fields": ["start_date", "end_date"],
  "reason": "Dates are relative; exact dates are missing."
}
```

Lesson: [Structured outputs in agents](../../docs/04-agentic-prompt-design/structured-output-agents.md).

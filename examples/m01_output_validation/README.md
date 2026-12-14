# Validate output, then retry with the error

A support-ticket classifier with no framework and no network. A scripted model stands in for the LLM so you can see what the application does around it:

1. Send the task and ask for one JSON object.
2. Parse the reply (a code fence around the JSON is tolerated). Check keys, enum values, types and length.
3. If the reply is invalid, send the task again with the specific error ("category must be one of ...").
4. Stop after `max_attempts`. If every attempt fails, return no ticket. Do not guess a value.

The schema, messages and data are original teaching examples. Nothing here calls AWS.

## Run from the repository root

```bash
python -m examples.m01_output_validation.output_validation
python -m pytest examples/m01_output_validation -q
```

The tests cover a first-try pass, a fenced reply, prose around the JSON, each kind of schema violation, the retry prompt carrying the error, and giving up after the attempt limit.

See the lesson at [output-control.md](../../docs/01-foundations/output-control.md).

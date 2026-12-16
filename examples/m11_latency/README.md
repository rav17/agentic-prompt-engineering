# Time to first token

Measures time to first token (TTFT), total time and generation speed on a ConverseStream response, and checks them against a budget. Lesson: [latency and streaming](../../docs/07-aws/bedrock/08-latency-and-streaming.md).

```bash
python -m examples.m11_latency.stream_timing
python -m pytest examples/m11_latency -q
```

The demo paces a scripted stream on a fake clock, so its numbers show how the function works and are not a measurement of any model. To measure a real stream, pass `response["stream"]` from your own `converse_stream` call and keep the default `time.perf_counter` clock. Live mode in this repository refuses streaming calls because their usage cannot be metered.

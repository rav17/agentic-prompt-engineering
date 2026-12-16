from examples.m11_latency.stream_timing import (
    check_budget,
    compare_waits,
    scripted_stream,
    time_stream,
)
from tools.mocks import FakeBedrockRuntime, FakeClock


def _timing(text="abcdefghij", **kwargs):
    clock = FakeClock()
    options = {"chunk_chars": 5, "first_token_s": 2.0, "seconds_per_chunk": 0.5, "output_tokens": 10}
    options.update(kwargs)
    return time_stream(scripted_stream(text, clock=clock, **options), clock)


def test_time_to_first_token_and_total_are_measured_separately():
    timing = _timing()
    assert timing.ttft_s == 2.0  # the delay before the first chunk, not the end of the stream
    assert timing.total_s == 3.0  # 2.0 + two chunks of 0.5
    assert timing.chunks == 2 and timing.text == "abcdefghij"


def test_speed_after_the_first_token_uses_the_reported_output_tokens():
    timing = _timing()
    assert timing.output_tokens == 10 and timing.tokens_per_second == 10.0
    assert timing.reported_latency_ms == 3000


def test_streaming_saves_the_wait_before_anything_appears_not_the_total():
    waits = compare_waits(_timing())
    assert waits["seconds_to_first_text_streaming"] == 2.0
    assert waits["seconds_to_first_text_not_streaming"] == 3.0
    assert waits["seconds_saved_before_anything_appears"] == 1.0


def test_a_budget_reports_each_miss():
    timing = _timing()
    assert check_budget(timing, max_ttft_s=2.0, max_total_s=3.0) == []
    problems = check_budget(timing, max_ttft_s=1.0, max_total_s=2.5)
    assert len(problems) == 2 and "first token" in problems[0] and "total" in problems[1]


def test_a_stream_with_no_content_is_a_problem_not_a_zero():
    clock = FakeClock()
    timing = time_stream(
        [{"messageStart": {"role": "assistant"}}, {"messageStop": {"stopReason": "end_turn"}}], clock
    )
    assert timing.ttft_s is None and timing.tokens_per_second is None
    assert check_budget(timing, max_ttft_s=1, max_total_s=1) == ["no content arrived"]


def test_tool_input_counts_as_content_but_not_as_text():
    clock = FakeClock()
    events = [
        {"contentBlockStart": {"start": {"toolUse": {"name": "search_flights", "toolUseId": "t1"}}}},
        {
            "contentBlockDelta": {
                "delta": {"toolUse": {"input": '{"origin": "Pune"}'}},
                "contentBlockIndex": 0,
            }
        },
    ]
    timing = time_stream(events, clock)
    assert timing.ttft_s == 0.0 and timing.chunks == 1 and timing.text == ""


def test_it_reads_the_events_the_bedrock_fake_streams():
    fake = FakeBedrockRuntime().reply_text("Plan ready.")
    response = fake.converse_stream(
        modelId="offline", messages=[{"role": "user", "content": [{"text": "hi"}]}]
    )
    timing = time_stream(response["stream"], FakeClock())
    assert timing.text == "Plan ready." and timing.output_tokens is not None

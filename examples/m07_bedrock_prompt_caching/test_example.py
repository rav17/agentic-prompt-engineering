from examples.m07_bedrock_prompt_caching.common import QUESTIONS, build_request
from examples.m07_bedrock_prompt_caching.converse_raw import run
from tools.mocks import FakeBedrockRuntime
from tools.tokens import converse_request_tokens


def test_stable_prefix_is_written_once_then_reused():
    fake = FakeBedrockRuntime()
    run(fake, questions=QUESTIONS)

    assert fake.calls[0].usage["cacheWriteInputTokens"] > 512
    assert all(call.usage["cacheReadInputTokens"] > 0 for call in fake.calls[1:])
    assert fake.calls[1].usage["cacheWriteInputTokens"] == 0


def test_timestamp_inside_prefix_causes_repeated_cache_writes():
    fake = FakeBedrockRuntime()
    run(fake, timestamp_in_prefix=True, questions=QUESTIONS)

    assert fake.calls[0].usage["cacheWriteInputTokens"] > 512
    assert all(call.usage["cacheReadInputTokens"] == 0 for call in fake.calls[1:])
    assert all(call.usage["cacheWriteInputTokens"] > 512 for call in fake.calls[1:])


def test_cached_prefix_contains_tools_before_system_and_has_minimum_size():
    request = build_request(QUESTIONS[0])

    assert request["toolConfig"]["tools"]
    assert request["system"][-1] == {"cachePoint": {"type": "default"}}
    assert converse_request_tokens(request) > 1024

import pytest
from botocore.exceptions import ClientError

from tools.mocks import FakeBedrockRuntime, FakeClock, fake_boto_client
from tools.tokens import approx_tokens, converse_request_tokens

LONG = "Rule: returns need a receipt. " * 120  # ~900 approx. tokens


def request(user: str, *, system_cache: bool = True, extra_points: int = 0) -> dict:
    system = [{"text": LONG}]
    if system_cache:
        system.append({"cachePoint": {"type": "default"}})
    content = [{"text": user}] + [{"cachePoint": {"type": "default"}}] * extra_points
    return {
        "modelId": "global.anthropic.claude-sonnet-5-5",
        "system": system,
        "messages": [{"role": "user", "content": content}],
    }


def test_approx_tokens_is_ceil_chars_over_4():
    assert approx_tokens("") == 0
    assert approx_tokens("abcd") == 1
    assert approx_tokens("abcde") == 2


def test_cache_write_then_read_on_identical_prefix():
    fake = FakeBedrockRuntime(clock=FakeClock())
    first = fake.converse(**request("hi"))["usage"]
    second = fake.converse(**request("a different question"))["usage"]
    prefix = approx_tokens(LONG)
    assert first["cacheWriteInputTokens"] == prefix and first["cacheReadInputTokens"] == 0
    assert second["cacheReadInputTokens"] == prefix and second["cacheWriteInputTokens"] == 0
    assert second["inputTokens"] + prefix == converse_request_tokens(request("a different question"))


def test_changed_prefix_misses_cache():
    fake = FakeBedrockRuntime(clock=FakeClock())
    fake.converse(**request("hi"))
    changed = request("hi")
    changed["system"][0]["text"] = "Today is 2026-12-12. " + LONG
    usage = fake.converse(**changed)["usage"]
    assert usage["cacheReadInputTokens"] == 0 and usage["cacheWriteInputTokens"] > 0


def test_cache_expires_after_ttl_and_hit_refreshes_it():
    clock = FakeClock()
    fake = FakeBedrockRuntime(clock=clock, ttl_seconds=300)
    fake.converse(**request("1"))
    clock.advance(299)
    assert fake.converse(**request("2"))["usage"]["cacheReadInputTokens"] > 0  # hit refreshes TTL
    clock.advance(299)
    assert fake.converse(**request("3"))["usage"]["cacheReadInputTokens"] > 0
    clock.advance(301)
    usage = fake.converse(**request("4"))["usage"]
    assert usage["cacheReadInputTokens"] == 0 and usage["cacheWriteInputTokens"] > 0


def test_prefix_below_minimum_is_not_cached():
    fake = FakeBedrockRuntime(min_cache_tokens=5000, clock=FakeClock())
    fake.converse(**request("1"))
    usage = fake.converse(**request("2"))["usage"]
    assert usage["cacheReadInputTokens"] == 0 and usage["cacheWriteInputTokens"] == 0


def test_more_than_four_cache_points_is_rejected():
    fake = FakeBedrockRuntime()
    with pytest.raises(ClientError, match="ValidationException"):
        fake.converse(**request("hi", extra_points=4))


def conversation(turns: int, *, automatic: bool = False) -> dict:
    """A growing chat: the latest user turn carries the cache point (or automatic caching places it)."""
    messages = []
    for i in range(turns):
        messages.append({"role": "user", "content": [{"text": f"question {i} " * 20}]})
        if i < turns - 1:
            messages.append({"role": "assistant", "content": [{"text": f"answer {i} " * 20}]})
    req = {"modelId": "global.anthropic.claude-sonnet-5-5", "system": [{"text": LONG}], "messages": messages}
    if automatic:
        req["additionalModelRequestFields"] = {"cache_control": {"type": "ephemeral"}}
    else:
        messages[-1]["content"].append({"cachePoint": {"type": "default"}})
    return req


@pytest.mark.parametrize("automatic", [False, True])
def test_growing_conversation_reads_previous_turn_and_writes_only_the_new_part(automatic):
    fake = FakeBedrockRuntime(clock=FakeClock())
    first = fake.converse(**conversation(1, automatic=automatic))["usage"]
    second = fake.converse(**conversation(2, automatic=automatic))["usage"]
    assert first["cacheReadInputTokens"] == 0 and first["cacheWriteInputTokens"] > 0
    assert second["cacheReadInputTokens"] == first["cacheWriteInputTokens"]
    new_messages = approx_tokens("answer 0 " * 20) + approx_tokens("question 1 " * 20)
    assert second["cacheWriteInputTokens"] == new_messages


def test_one_hour_ttl_outlives_the_default_and_must_come_first():
    clock = FakeClock()
    fake = FakeBedrockRuntime(clock=clock)
    req = request("hi")
    req["system"][1]["cachePoint"]["ttl"] = "1h"
    fake.converse(**req)
    clock.advance(1800)
    assert fake.converse(**req)["usage"]["cacheReadInputTokens"] > 0
    wrong_order = request("hi", extra_points=1)
    wrong_order["messages"][0]["content"][-1]["cachePoint"]["ttl"] = "1h"
    with pytest.raises(ClientError, match="longer TTL"):
        fake.converse(**wrong_order)


def test_scripted_tool_use_and_stream_events():
    fake = (
        FakeBedrockRuntime().reply_tool_use("order_status", {"order_id": "A-1"}, "t1").reply_text("Shipped.")
    )
    first = fake.converse(**request("where?"))
    assert first["stopReason"] == "tool_use"
    assert first["output"]["message"]["content"][0]["toolUse"]["name"] == "order_status"
    events = list(fake.converse_stream(**request("and now?"))["stream"])
    assert events[0] == {"messageStart": {"role": "assistant"}}
    assert any(e.get("contentBlockDelta", {}).get("delta", {}).get("text") == "Shipped." for e in events)
    assert "usage" in events[-1]["metadata"]


def test_real_boto3_client_is_served_offline():
    fake = FakeBedrockRuntime().reply_text("hello")
    client = fake_boto_client(fake)
    assert client.meta.region_name == "us-east-1"
    assert client.converse(**request("hi"))["output"]["message"]["content"][0]["text"] == "hello"
    assert (
        client.count_tokens(
            modelId="m", input={"converse": {"messages": [{"role": "user", "content": [{"text": "abcd"}]}]}}
        )["inputTokens"]
        == 1 + 3
    )

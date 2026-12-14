import io
import json

import boto3
import pytest
from botocore.response import StreamingBody
from botocore.stub import Stubber

from examples.m07_response_caching import demo
from examples.m07_response_caching.break_even import (
    break_even_hit_rate,
    expected_saving_per_request,
    prompt_cache_break_even,
)
from examples.m07_response_caching.cache import (
    BedrockEmbedder,
    HashingEmbedder,
    ResponseCache,
    Scope,
    cacheable,
)
from tools.cost_model import model_rates
from tools.live import is_live, model_id
from tools.mocks import FakeClock

pytestmark = [
    pytest.mark.skipif(is_live(), reason="offline test"),
    pytest.mark.filterwarnings("ignore::DeprecationWarning"),
]

SCOPE = Scope("m", "v1", "tenant-a")


def counting_model():
    calls = []

    def call(question: str) -> str:
        calls.append(question)
        return f"answer to: {question}"

    return call, calls


# --- cache rules ------------------------------------------------------------------------------------
def test_normalized_repeat_is_an_exact_hit_without_embedding():
    embedder = HashingEmbedder()
    cache, (call, calls) = ResponseCache(embedder=embedder), counting_model()
    cache.answer("Do bookings above 3000 USD need approval?", SCOPE, call)
    cache.answer("do bookings above 3000 usd need approval", SCOPE, call)
    assert len(calls) == 1 and cache.stats.exact_hits == 1
    assert embedder.calls == 1  # the exact hit was found before embedding


@pytest.mark.parametrize(
    ("question", "reason"),
    [
        ("What is the status of REQ-1001?", "live data"),
        ("Book E100 to Houston now.", "action"),
        ("What hotel can I use?", "user-specific"),
    ],
)
def test_live_data_actions_and_personal_questions_are_never_cached(question, reason):
    ok, why = cacheable(question)
    assert not ok and reason in why
    cache, (call, calls) = ResponseCache(embedder=HashingEmbedder()), counting_model()
    cache.answer(question, SCOPE, call)
    cache.answer(question, SCOPE, call)
    assert len(calls) == 2 and cache.stats.not_cacheable == 2


def test_another_tenant_never_receives_a_cached_answer():
    cache, (call, calls) = ResponseCache(embedder=HashingEmbedder()), counting_model()
    cache.answer("Do bookings above 3000 USD need approval?", SCOPE, call)
    cache.answer("Do bookings above 3000 USD need approval?", Scope("m", "v1", "tenant-b"), call)
    assert len(calls) == 2


@pytest.mark.parametrize("field", ["model_id", "prompt_version", "data_version"])
def test_changing_the_model_prompt_or_data_version_invalidates(field):
    cache, (call, calls) = ResponseCache(embedder=HashingEmbedder()), counting_model()
    cache.answer("Do bookings above 3000 USD need approval?", SCOPE, call)
    changed = Scope(**{**SCOPE.__dict__, field: "changed"})
    cache.answer("Do bookings above 3000 USD need approval?", changed, call)
    assert len(calls) == 2


def test_entries_expire_after_the_ttl():
    clock = FakeClock()
    cache, (call, calls) = (
        ResponseCache(embedder=HashingEmbedder(), ttl_seconds=60, clock=clock),
        counting_model(),
    )
    cache.answer("Do bookings above 3000 USD need approval?", SCOPE, call)
    clock.advance(61)
    cache.answer("Do bookings above 3000 USD need approval?", SCOPE, call)
    assert len(calls) == 2


def test_number_guard_blocks_a_similar_question_with_different_numbers():
    cache, (call, calls) = ResponseCache(embedder=HashingEmbedder(), threshold=0.85), counting_model()
    cache.answer("Do bookings above 3000 USD need approval?", SCOPE, call)
    cache.answer("Do bookings above 2000 USD need approval?", SCOPE, call)
    assert len(calls) == 2 and cache.stats.rejected_by_number_guard == 1


# --- the labelled sweep -----------------------------------------------------------------------------
@pytest.fixture(scope="module")
def rows():
    return {r["setting"]: r for r in demo.sweep()}


def test_strict_threshold_serves_no_wrong_answers(rows):
    assert rows["semantic 0.95 + number guard"]["false_hits"] == []


def test_recommended_setting_saves_calls_without_wrong_answers(rows):
    best = rows["semantic 0.85 + number guard"]
    assert best["false_hits"] == []
    assert best["model_calls"] < rows["exact only"]["model_calls"] < rows["no cache"]["model_calls"]


def test_removing_the_number_guard_serves_a_wrong_answer(rows):
    wrong = rows["semantic 0.85, no number guard"]["false_hits"]
    assert [w["question"] for w in wrong] == ["Do bookings above 2000 USD need approval?"]


def test_looser_thresholds_save_more_calls_and_serve_more_wrong_answers(rows):
    order = ["semantic 0.85 + number guard", "semantic 0.80 + number guard", "semantic 0.75 + number guard"]
    calls = [rows[s]["model_calls"] for s in order]
    wrong = [len(rows[s]["false_hits"]) for s in order]
    assert calls == sorted(calls, reverse=True) and wrong == sorted(wrong) and wrong[-1] > 0


def test_status_and_other_tenant_always_reach_the_model(rows):
    # 10 questions; even the loosest setting must still call the model for these two.
    assert rows["semantic 0.75 + number guard"]["model_calls"] >= 2


# --- break-even -------------------------------------------------------------------------------------
@pytest.mark.parametrize("small", [False, True])
def test_prompt_cache_break_even_is_the_first_cheaper_use_count(small):
    model = model_id(small=small)
    result = prompt_cache_break_even(model)
    rates = model_rates(model)
    write, read, normal = rates.get("cache_write", 0.0), rates["cache_read"], rates["input"]
    n = result["uses_to_break_even"]
    assert n * normal > write + (n - 1) * read  # n uses: caching is cheaper
    if n > 1:
        assert (n - 1) * normal <= write + (n - 2) * read  # n - 1 uses: not yet


def test_response_cache_break_even_and_false_hit_cost():
    assert break_even_hit_rate(0.05, 1.0) == 0.05
    assert expected_saving_per_request(
        hit_rate=0.4, false_hit_rate=0.0, avoided_cost_per_hit=1.0, lookup_cost=0.05, false_hit_cost=500
    ) == pytest.approx(0.35)
    assert (
        expected_saving_per_request(
            hit_rate=0.4, false_hit_rate=0.02, avoided_cost_per_hit=1.0, lookup_cost=0.05, false_hit_cost=500
        )
        < 0
    )


# --- live embedder request shape --------------------------------------------------------------------
def test_bedrock_embedder_request_matches_the_service_model():
    client = boto3.client(
        "bedrock-runtime", region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="y"
    )
    payload = json.dumps({"embedding": [0.6, 0.8], "inputTextTokenCount": 7}).encode()
    body = json.dumps({"inputText": "hello", "dimensions": 256, "normalize": True})
    with Stubber(client) as stub:
        stub.add_response(
            "invoke_model",
            {"body": StreamingBody(io.BytesIO(payload), len(payload)), "contentType": "application/json"},
            {
                "modelId": "amazon.titan-embed-text-v2:0",
                "body": body,
                "contentType": "application/json",
                "accept": "application/json",
            },
        )
        embedder = BedrockEmbedder(client)
        assert embedder.embed("hello") == [0.6, 0.8]
    assert embedder.input_tokens == 7


def test_bedrock_embedder_rejects_unsupported_dimensions():
    with pytest.raises(ValueError):
        BedrockEmbedder(object(), dimensions=300)

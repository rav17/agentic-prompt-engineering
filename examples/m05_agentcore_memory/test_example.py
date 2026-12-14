"""AgentCore Memory strategies and prompt assembly, offline.

Request shapes are checked with botocore Stubber.
"""

from datetime import UTC, datetime

import boto3
import pytest
from botocore.stub import Stubber

from examples.m05_agentcore_memory import config, demo
from examples.m05_agentcore_memory.prompt_memory import (
    MEMORY_RULE,
    Source,
    memory_block,
    retrieval_requests,
    select,
)
from tools.prompt_lint import lint_text

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


def _client(service: str):
    return boto3.client(service, region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="y")


# --- strategy configuration ---------------------------------------------------------------------------
def test_recommended_set_is_preferences_facts_and_session_summary():
    request = config.user_facing_memory("support_memory")
    kinds = [next(iter(s)) for s in request["memoryStrategies"]]
    assert kinds == ["userPreferenceMemoryStrategy", "semanticMemoryStrategy", "summaryMemoryStrategy"]
    summary = request["memoryStrategies"][2]["summaryMemoryStrategy"]
    assert "{sessionId}" in summary["namespaceTemplates"][0]
    assert summary["recordExpirySpecification"]["recordExpiryDurationDays"] == 31
    assert "recordExpirySpecification" not in request["memoryStrategies"][0]["userPreferenceMemoryStrategy"]


@pytest.mark.parametrize("with_episodic", [False, True])
def test_create_memory_request_matches_the_service_model(with_episodic):
    client = _client("bedrock-agentcore-control")
    request = config.user_facing_memory("support_memory", with_episodic=with_episodic)
    now = datetime(2026, 12, 14, tzinfo=UTC)
    response = {
        "memory": {
            "arn": "arn:aws:bedrock-agentcore:us-east-1:123456789012:memory/support_memory-abc",
            "id": "support_memory-abc",
            "name": "support_memory",
            "eventExpiryDuration": request["eventExpiryDuration"],
            "status": "CREATING",
            "createdAt": now,
            "updatedAt": now,
        }
    }
    with Stubber(client) as stub:  # rejects any parameter the real CreateMemory API does not accept
        # Stubber compares parameters before botocore adds the automatic clientToken,
        # so the token is not part of the expected parameters.
        stub.add_response("create_memory", response, request)
        assert client.create_memory(**request)["memory"]["status"] == "CREATING"


def test_episodic_reflections_live_in_a_parent_namespace():
    strategy = config.episodic_strategy()["episodicMemoryStrategy"]
    episodes, reflections = (
        strategy["namespaceTemplates"][0],
        strategy["reflectionConfiguration"]["namespaceTemplates"][0],
    )
    assert episodes.startswith(reflections) and episodes != reflections
    with pytest.raises(config.NamespaceError, match="parent path"):
        config.episodic_strategy(episodes_namespace=config.ACTOR, reflections_namespace=config.SESSION)


@pytest.mark.parametrize(
    ("namespace", "problem"),
    [
        ("/strategy/{memoryStrategyId}/actor/{actorId}", "start and end"),
        ("/strategy/{memoryStrategyId}/", "actorId"),
        ("/tenant/{tenantId}/actor/{actorId}/", "unknown variables"),
    ],
)
def test_unsafe_namespaces_are_rejected(namespace, problem):
    with pytest.raises(config.NamespaceError, match=problem):
        config.check_namespace(namespace)


def test_retention_limits_follow_the_developer_guide():
    with pytest.raises(ValueError, match="365"):
        config.user_facing_memory("m", event_expiry_days=400)
    with pytest.raises(ValueError, match="3 to 365"):
        config.user_facing_memory("m", event_expiry_days=1)  # below the API minimum
    with pytest.raises(ValueError, match="31"):
        config.user_facing_memory("m", summary_ttl_days=7)


def test_session_namespaces_need_a_session_id():
    with pytest.raises(config.NamespaceError, match="session ID"):
        config.namespace_for(config.SESSION, strategy_id="s", actor_id="a")
    assert config.namespace_for(config.ACTOR, strategy_id="s", actor_id="a") == "/strategy/s/actor/a/"


# --- retrieval and prompt assembly --------------------------------------------------------------------
def test_retrieval_requests_match_the_service_model_and_set_top_k():
    client = _client("bedrock-agentcore")
    sources = [Source("preferences", "/strategy/p/actor/a/", top_k=2)]
    (request,) = retrieval_requests("mem-1234567890", "hotel for crew", sources)
    assert request["searchCriteria"]["topK"] == 2
    with Stubber(client) as stub:
        stub.add_response("retrieve_memory_records", {"memoryRecordSummaries": []}, request)
        assert client.retrieve_memory_records(**request)["memoryRecordSummaries"] == []


def test_select_applies_threshold_duplicates_and_budget():
    sources = [Source("facts", "/f/", top_k=5, min_score=0.5)]
    records = {
        "facts": [
            {"content": {"text": "Crew is based in Pune."}, "score": 0.9},
            {"content": {"text": "Crew is based in Pune."}, "score": 0.8},  # duplicate
            {"content": {"text": "Likes biryani."}, "score": 0.2},  # below threshold
            {"content": {"text": "x " * 400}, "score": 0.7},  # over budget
        ]
    }
    chosen, tokens = select(records, sources, token_budget=50)
    assert chosen == {"facts": ["Crew is based in Pune."]} and tokens <= 50


def test_nothing_recalled_means_no_empty_tags():
    assert memory_block({}) == ""


def test_strands_puts_memory_in_the_latest_user_turn_and_leaves_the_system_prompt_alone():
    result = demo.strands_managed()
    assert result["system_prompt_unchanged"] is True
    block = result["injected_block"]
    assert block.startswith("<user_context>") and "cheapest hotel" in block and "Pune" in block
    assert "biryani" not in block and "business class" not in block
    assert result["user_text"] == demo.QUESTION and result["retrieval_calls"] == 2


def test_framework_free_block_keeps_only_relevant_records_for_this_user():
    result = demo.framework_free()
    text = result["user_turn"]
    assert text.index("<user_memory>") < text.index(demo.QUESTION)
    assert "Pune" in text and "2026-10-05" in text
    assert "biryani" not in text and "business class" not in text
    assert all(r["searchCriteria"]["topK"] <= 3 for r in result["requests"])


def test_the_memory_rule_is_clean_and_cacheable():
    findings = [f for f in lint_text(demo.SYSTEM) if f.severity != "info"]
    assert findings == [] and "{" not in MEMORY_RULE

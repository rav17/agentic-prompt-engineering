"""RAG prompt-building practices, offline."""

import boto3
import pytest
from botocore.stub import Stubber

from examples.m07_agentic_rag import practices_demo
from examples.m07_agentic_rag.kb import Evidence
from examples.m07_agentic_rag.practices import (
    REWRITE_RULES,
    drop_superseded,
    mean_reciprocal_rank,
    needs_rewrite,
    order_for_prompt,
    parse_rewrite,
    passage_header,
    recall_at_k,
    rewrite_request,
)
from examples.m07_agentic_rag.prompt_builder import evidence_text
from tools.prompt_lint import lint_text

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")

HISTORY = practices_demo.HISTORY


@pytest.mark.parametrize(
    ("question", "history", "expected"),
    [
        ("and in Lisbon?", HISTORY, True),
        ("What about it for contractors?", HISTORY, True),
        ("Lisbon hotel?", HISTORY, True),  # short questions usually lean on context
        ("What is the meal allowance for a trip to Lisbon in May?", HISTORY, False),
        ("and in Lisbon?", [], False),  # nothing to resolve against
    ],
)
def test_needs_rewrite(question, history, expected):
    assert needs_rewrite(question, history) is expected


def test_rewrite_request_is_a_valid_converse_call_with_the_transcript():
    request = rewrite_request("and in Lisbon?", HISTORY)
    client = boto3.client(
        "bedrock-runtime", region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="y"
    )
    with Stubber(client) as stub:
        stub.add_response(
            "converse",
            {
                "output": {"message": {"role": "assistant", "content": [{"text": "hotel limit Lisbon"}]}},
                "stopReason": "end_turn",
                "usage": {"inputTokens": 1, "outputTokens": 1, "totalTokens": 2},
                "metrics": {"latencyMs": 1},
            },
            {"modelId": "small", **request},
        )
        client.converse(modelId="small", **request)
    text = request["messages"][0]["content"][0]["text"]
    assert "user: What is the hotel limit in London?" in text and text.endswith(
        "<latest>\nand in Lisbon?\n</latest>"
    )
    assert request["inferenceConfig"]["maxTokens"] <= 60


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ('  "hotel limit Lisbon"  ', "hotel limit Lisbon"),
        ("", "and in Lisbon?"),
        ("hotel limit\nThe limit is 120.", "and in Lisbon?"),  # answered instead of rewriting
        ("x" * 500, "and in Lisbon?"),  # far longer than a search query
    ],
)
def test_parse_rewrite_falls_back_to_the_original(reply, expected):
    assert parse_rewrite(reply, "and in Lisbon?") == expected


def test_passage_header_shows_only_present_fields_and_reaches_the_prompt():
    full = Evidence(
        "s3://p/a.md", "Rule", 0.9, {"title": "Travel", "section": "Hotels", "updated": "2026-03-01"}
    )
    bare = Evidence("s3://p/b.md", "Rule", 0.8, {"title": ""})
    assert (
        passage_header(1, full) == "[1] ref=s3://p/a.md | title=Travel | section=Hotels | updated=2026-03-01"
    )
    assert passage_header(2, bare) == "[2] ref=s3://p/b.md"
    assert "updated=2026-03-01" in evidence_text([full], salt_factory=lambda: "h0000001")


def test_drop_superseded_keeps_the_newest_version_and_unversioned_chunks():
    old = Evidence("a-2024", "old", 0.9, {"doc_id": "travel", "updated": "2024-01-15"})
    new = Evidence("a-2026", "new", 0.5, {"doc_id": "travel", "updated": "2026-03-01"})
    other = Evidence("b", "other", 0.4, {})
    kept, dropped = drop_superseded([old, new, other])
    assert [e.ref for e in kept] == ["a-2026", "b"] and [e.ref for e in dropped] == ["a-2024"]


@pytest.mark.parametrize(
    ("count", "order"), [(1, [1]), (2, [1, 2]), (5, [1, 3, 5, 4, 2]), (6, [1, 3, 5, 6, 4, 2])]
)
def test_order_for_prompt_puts_the_strongest_at_both_ends(count, order):
    evidence = [Evidence(str(rank), "t", 1 - rank / 10) for rank in range(1, count + 1)]
    assert [int(e.ref) for e in order_for_prompt(evidence)] == order


def test_retrieval_metrics_match_hand_calculation():
    relevant = {"q1": {"a", "b"}, "q2": {"c"}, "q3": {"d"}}
    ranked = {"q1": ["a", "x", "b"], "q2": ["x", "c"], "q3": ["x", "y"]}
    assert recall_at_k(ranked, relevant, 1) == pytest.approx((0.5 + 0 + 0) / 3)
    assert recall_at_k(ranked, relevant, 3) == pytest.approx((1 + 1 + 0) / 3)
    assert mean_reciprocal_rank(ranked, relevant) == pytest.approx((1 + 0.5 + 0) / 3)
    assert recall_at_k({}, {}, 3) == 0.0 and mean_reciprocal_rank({}, {}) == 0.0


def test_labelled_cases_show_the_better_setting():
    cases = practices_demo.load_cases()
    semantic, hybrid = (
        cases["settings"][name] for name in ("semantic, 3 results", "hybrid + reranker, 3 results")
    )
    assert recall_at_k(semantic, cases["relevant"], 3) == pytest.approx(0.625)
    assert recall_at_k(hybrid, cases["relevant"], 3) == 1.0
    assert mean_reciprocal_rank(semantic, cases["relevant"]) == pytest.approx((1 + 1 / 3 + 1 + 0) / 4)


def test_rewrite_rules_pass_the_prompt_linter():
    assert [f for f in lint_text(REWRITE_RULES) if f.severity != "info"] == []


def test_practices_demo_runs(capsys):
    practices_demo.main()
    out = capsys.readouterr().out
    assert "dropped older version: ['s3://policy/travel-2024.md#hotel']" in out
    assert "up to 150" not in out  # the superseded rule never reaches the evidence block
    assert "recall@3=1.00" in out

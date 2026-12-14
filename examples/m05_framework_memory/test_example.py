import pytest
from botocore.stub import Stubber

from examples.m05_framework_memory import context_tools, kb_retriever, langgraph_memory, strands_memory
from tools.live import is_live
from tools.mocks import FakeBedrockRuntime
from tools.tokens import approx_tokens

pytestmark = [
    pytest.mark.skipif(is_live(), reason="offline test"),
    pytest.mark.filterwarnings("ignore::DeprecationWarning"),
]


def test_strands_window_bounds_what_is_resent():
    unbounded = strands_memory.run(keep_recent=None)
    bounded = strands_memory.run(keep_recent=4)
    assert unbounded["messages_sent_per_call"] == [1, 3, 5, 7, 9, 11]
    assert max(bounded["messages_sent_per_call"]) <= 5
    assert sum(bounded["input_tokens_per_call"]) < sum(unbounded["input_tokens_per_call"])
    assert bounded["final_facts"] == {"destination": "Houston", "origin": "Pune"}  # state survives trimming


def test_the_default_archive_adds_a_retrieve_context_tool_to_every_call():
    from strands import Agent

    from tools.mocks import strands_bedrock_model
    from workforce.scripted import tool_names_offered

    with_archive, without = FakeBedrockRuntime(default_text="ok"), FakeBedrockRuntime(default_text="ok")
    for fake, cfg in (
        (with_archive, strands_memory.window(4, archive=True)),
        (without, strands_memory.window(4)),
    ):
        Agent(model=strands_bedrock_model(fake), context_manager=cfg, callback_handler=None)("hi")
    assert tool_names_offered(with_archive) == ["retrieve_context"] and tool_names_offered(without) == []
    assert with_archive.calls[0].usage["inputTokens"] > without.calls[0].usage["inputTokens"] + 100


def test_strands_truncates_a_large_tool_result_before_the_model_reads_it():
    result = strands_memory.truncate_large_tool_results()
    assert result["chars_sent_to_model"] < result["tool_output_chars"] / 10


def test_strands_memory_uses_no_deprecated_conversation_manager():
    import warnings

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        strands_memory.run(keep_recent=4)
    assert not [w for w in caught if "onversation" in str(w.message)]


def test_langgraph_trim_bounds_the_request_and_threads_are_isolated():
    unbounded = langgraph_memory.run(keep_last=None)
    bounded = langgraph_memory.run(keep_last=4)
    assert unbounded["messages_sent_per_call"][-1] == 11
    assert max(bounded["messages_sent_per_call"]) <= 5
    assert bounded["new_thread_has_history"] is False
    assert bounded["long_term_fact"] == {"value": "Pune"}


CHUNKS = [
    {"id": "a", "text": "Bookings over 3000 USD need manager approval.", "score": 0.9},
    {"id": "b", "text": "Bookings over 3000 USD need manager approval.", "score": 0.85},  # duplicate
    {"id": "c", "text": "The canteen serves vegetarian food on Fridays.", "score": 0.1},  # irrelevant
    {"id": "d", "text": "Economy class only. " * 80, "score": 0.8},  # too big for the budget
]


def test_select_chunks_drops_duplicates_irrelevant_and_oversize():
    kept = context_tools.select_chunks(CHUNKS, token_budget=100)
    assert [c["id"] for c in kept] == ["a"]


def test_untrusted_block_uses_a_random_tag_and_cannot_be_closed_by_the_text():
    block1, tag1 = context_tools.as_untrusted_block(CHUNKS[:1])
    _, tag2 = context_tools.as_untrusted_block(CHUNKS[:1])
    assert tag1 != tag2 and block1.startswith(f"<{tag1}>") and block1.endswith(f"</{tag1}>")


def test_shrinking_a_big_tool_response_saves_tokens():
    rows = [
        {"id": f"E{i}", "name": f"Person {i}", "bio": "long biography " * 40, "phone": "000"}
        for i in range(30)
    ]
    full = str(rows)
    small = context_tools.shrink_records(rows, keep=("id", "name"), limit=5)
    assert approx_tokens(small) < approx_tokens(full) / 20 and '"omitted":25' in small


def test_kb_retriever_builds_a_valid_request_and_parses_scores():
    import boto3

    client = boto3.client(
        "bedrock-agent-runtime", region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="y"
    )
    with Stubber(client) as stub:  # Stubber validates the request and response against the real service model
        stub.add_response(
            "retrieve",
            {
                "retrievalResults": [
                    {
                        "content": {"text": "Economy class only."},
                        "score": 0.77,
                        "location": {"type": "S3", "s3Location": {"uri": "s3://policies/travel.md"}},
                    }
                ]
            },
            {
                "knowledgeBaseId": "KB12345678",
                "retrievalQuery": {"text": "flight class"},
                "retrievalConfiguration": {"vectorSearchConfiguration": {"numberOfResults": 5}},
            },
        )
        chunks = kb_retriever.KnowledgeBaseRetriever("KB12345678", client).retrieve("flight class")
    assert chunks == [{"id": "s3://policies/travel.md", "text": "Economy class only.", "score": 0.77}]

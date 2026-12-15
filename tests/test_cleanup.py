"""tools/cleanup.py, offline: only resources with the ownership tag are listed or deleted."""

from datetime import UTC, datetime

import boto3
import pytest
from botocore.stub import Stubber

from tools import cleanup

NOW = datetime(2026, 12, 14, tzinfo=UTC)
ARN = "arn:aws:bedrock-agentcore:us-east-1:123456789012"
MINE, THEIRS = cleanup.owner_tags(), {"team": "payments"}


def _clients():
    kwargs = {"region_name": "us-east-1", "aws_access_key_id": "x", "aws_secret_access_key": "y"}
    return boto3.client("bedrock-agentcore-control", **kwargs), boto3.client("bedrock", **kwargs)


def _stub_listing(control_stub, bedrock_stub):
    mem = {"createdAt": NOW, "updatedAt": NOW}
    control_stub.add_response(
        "list_memories",
        {
            "memories": [
                {"arn": f"{ARN}:memory/pelmem-0001abcd", "id": "pelmem-0001abcd", "status": "ACTIVE", **mem},
                {"arn": f"{ARN}:memory/othermem-0001ab", "id": "othermem-0001ab", "status": "ACTIVE", **mem},
            ],
            "nextToken": "page2",
        },
        {},
    )
    control_stub.add_response(
        "list_tags_for_resource", {"tags": MINE}, {"resourceArn": f"{ARN}:memory/pelmem-0001abcd"}
    )
    control_stub.add_response(
        "list_tags_for_resource", {"tags": THEIRS}, {"resourceArn": f"{ARN}:memory/othermem-0001ab"}
    )
    control_stub.add_response(
        "list_memories",
        {
            "memories": [
                {"arn": f"{ARN}:memory/pelmem-0002abcd", "id": "pelmem-0002abcd", "status": "DELETING", **mem}
            ]
        },
        {"nextToken": "page2"},
    )
    rt = {
        "agentRuntimeVersion": "1",
        "description": "someone else's agent",
        "lastUpdatedAt": NOW,
        "status": "READY",
    }
    control_stub.add_response(
        "list_agent_runtimes",
        {
            "agentRuntimes": [
                {
                    "agentRuntimeArn": f"{ARN}:runtime/agent_rt-abc1234567",
                    "agentRuntimeId": "agent_rt-abc1234567",
                    "agentRuntimeName": "agent",
                    **rt,
                }
            ]
        },
        {},
    )
    control_stub.add_response(
        "list_tags_for_resource", {"tags": {}}, {"resourceArn": f"{ARN}:runtime/agent_rt-abc1234567"}
    )
    gr_arn = "arn:aws:bedrock:us-east-1:123456789012:guardrail/gr123"
    bedrock_stub.add_response(
        "list_guardrails",
        {
            "guardrails": [
                {
                    "id": "gr123",
                    "arn": gr_arn,
                    "status": "READY",
                    "name": "pel",
                    "version": "DRAFT",
                    "createdAt": NOW,
                    "updatedAt": NOW,
                }
            ]
        },
        {},
    )
    bedrock_stub.add_response(
        "list_tags_for_resource", {"tags": cleanup.owner_tag_list()}, {"resourceARN": gr_arn}
    )


def test_only_tagged_resources_that_are_not_already_deleting_are_found():
    control, bedrock = _clients()
    with Stubber(control) as cs, Stubber(bedrock) as bs:
        _stub_listing(cs, bs)
        owned = cleanup.find_owned(control, bedrock)
    assert [(r.kind, r.resource_id) for r in owned] == [("memory", "pelmem-0001abcd"), ("guardrail", "gr123")]


def test_listing_never_deletes(capsys):
    control, bedrock = _clients()
    with Stubber(control) as cs, Stubber(bedrock) as bs:
        _stub_listing(cs, bs)
        assert cleanup.main([], clients=(control, bedrock)) == 0
        cs.assert_no_pending_responses()  # no delete call was queued or made
    assert "2 resource(s) found" in capsys.readouterr().out


def test_delete_needs_live_mode_and_confirmation(monkeypatch):
    monkeypatch.delenv("PEL_LIVE", raising=False)
    with pytest.raises(SystemExit):
        cleanup.main(["--delete", "--yes"], clients=_clients())
    monkeypatch.setenv("PEL_LIVE", "1")
    with pytest.raises(SystemExit):
        cleanup.main(["--delete"], clients=_clients())


def test_delete_removes_only_the_tagged_resources(monkeypatch, capsys):
    monkeypatch.setenv("PEL_LIVE", "1")
    control, bedrock = _clients()
    with Stubber(control) as cs, Stubber(bedrock) as bs:
        _stub_listing(cs, bs)
        cs.add_response(
            "delete_memory",
            {"memoryId": "pelmem-0001abcd", "status": "DELETING"},
            {"memoryId": "pelmem-0001abcd"},
        )
        bs.add_response("delete_guardrail", {}, {"guardrailIdentifier": "gr123"})
        assert cleanup.main(["--delete", "--yes"], clients=(control, bedrock)) == 0
        cs.assert_no_pending_responses()
        bs.assert_no_pending_responses()
    out = capsys.readouterr().out
    assert "deleting memory pelmem-0001abcd" in out and "othermem-0001ab" not in out.split("deleting")[1]


def test_memory_example_tags_what_it_creates():
    from examples.m05_agentcore_memory import config

    assert config.user_facing_memory("support_memory")["tags"] == {"pel:owner": "prompt-engineering-library"}

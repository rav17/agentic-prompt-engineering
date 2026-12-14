import pytest
from botocore.exceptions import ClientError

from tools.mocks import FakeAgentCoreMemory, billed_event_bytes

IDS = {"memoryId": "mem-offline", "actorId": "user-1", "sessionId": "s1"}


def text_event(text: str) -> list[dict]:
    return [{"conversational": {"content": {"text": text}, "role": "USER"}}]


@pytest.mark.parametrize(
    ("size", "billed"), [(0, 12_000), (3_000, 12_000), (20_000, 20_000), (90_000, 64_000)]
)
def test_billed_event_bytes_clamps_to_12kb_and_64kb(size, billed):
    assert billed_event_bytes(size) == billed


def test_create_and_list_events_newest_first_with_meter():
    mem = FakeAgentCoreMemory()
    for i in range(3):
        mem.create_event(**IDS, payload=text_event(f"msg {i}"), eventTimestamp=1000 + i)
    events = mem.list_events(**IDS)["events"]
    assert [e["payload"][0]["conversational"]["content"]["text"] for e in events] == [
        "msg 2",
        "msg 1",
        "msg 0",
    ]
    assert mem.meter.events_created == 3
    assert mem.meter.ingest_bytes_billed == 3 * 12_000
    assert mem.meter.read_bytes_billed == 3 * 12_000


def test_list_events_pagination_and_metadata_filter():
    mem = FakeAgentCoreMemory()
    for i in range(5):
        meta = {"kind": {"stringValue": "summary"}} if i == 4 else {}
        mem.create_event(**IDS, payload=text_event(str(i)), eventTimestamp=i, metadata=meta)
    page1 = mem.list_events(**IDS, maxResults=2)
    page2 = mem.list_events(**IDS, maxResults=2, nextToken=page1["nextToken"])
    assert len(page1["events"]) == 2 and len(page2["events"]) == 2
    flt = {
        "eventMetadata": [
            {
                "left": {"metadataKey": "kind"},
                "operator": "EQUALS_TO",
                "right": {"metadataValue": {"stringValue": "summary"}},
            }
        ]
    }
    assert len(mem.list_events(**IDS, filter=flt)["events"]) == 1


def test_payload_over_100_items_is_rejected():
    with pytest.raises(ClientError):
        FakeAgentCoreMemory().create_event(**IDS, payload=text_event("x") * 101)


def test_retrieve_exact_namespace_vs_namespace_path_prefix():
    mem = FakeAgentCoreMemory()
    mem.add_record("/users/u1/preferences/", "Prefers email for return updates.")
    mem.add_record("/users/u1/facts/", "Lives in Seattle.")
    mem.add_record("/users/u2/preferences/", "Prefers phone calls.")
    crit = {"searchQuery": "how to send return updates", "topK": 10}
    exact = mem.retrieve_memory_records(memoryId="m", searchCriteria=crit, namespace="/users/u1/preferences/")
    prefix = mem.retrieve_memory_records(memoryId="m", searchCriteria=crit, namespacePath="/users/u1/")
    assert [r["content"]["text"] for r in exact["memoryRecordSummaries"]] == [
        "Prefers email for return updates."
    ]
    assert len(prefix["memoryRecordSummaries"]) == 2
    assert prefix["memoryRecordSummaries"][0]["content"]["text"].startswith("Prefers email")
    assert mem.meter.ltm_retrieval_requests == 2

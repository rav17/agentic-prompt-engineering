"""Find and delete AWS resources that this library created, and nothing else.

Every create request in the repository adds the ownership tag ``OWNER_TAG`` (see :func:`owner_tags`). This
tool lists AgentCore Memory resources, AgentCore Runtimes and Bedrock Guardrails in one Region, keeps only
those carrying that exact tag, and prints them. It deletes them only with ``PEL_LIVE=1`` **and**
``--delete --yes``. Untagged resources are never touched, even if their names look familiar.

    python -m tools.cleanup                      # list what would be deleted (still calls AWS list APIs)
    PEL_LIVE=1 python -m tools.cleanup --delete --yes

Knowledge Bases are not covered: deleting one leaves its vector store and S3 data behind, so remove those
in the console or with their own tooling. Deletion is asynchronous; run the list again to confirm.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

OWNER_KEY = "pel:owner"
OWNER_VALUE = "prompt-engineering-library"


def owner_tags() -> dict[str, str]:
    """Tags for map-style create requests (AgentCore ``CreateMemory``, ``CreateAgentRuntime``)."""
    return {OWNER_KEY: OWNER_VALUE}


def owner_tag_list() -> list[dict[str, str]]:
    """Tags for list-style create requests (Bedrock ``CreateGuardrail``)."""
    return [{"key": OWNER_KEY, "value": OWNER_VALUE}]


@dataclass(frozen=True)
class Resource:
    kind: str
    resource_id: str
    arn: str
    status: str


def _pages(call: Callable[..., dict[str, Any]], key: str) -> Iterator[dict[str, Any]]:
    token = None
    while True:
        page = call(**({"nextToken": token} if token else {}))
        yield from page.get(key, [])
        token = page.get("nextToken")
        if not token:
            return


def _owned_map(client: Any, arn: str) -> bool:
    return client.list_tags_for_resource(resourceArn=arn).get("tags", {}).get(OWNER_KEY) == OWNER_VALUE


def _owned_list(client: Any, arn: str) -> bool:
    tags = client.list_tags_for_resource(resourceARN=arn).get("tags", [])
    return any(t.get("key") == OWNER_KEY and t.get("value") == OWNER_VALUE for t in tags)


def find_owned(control: Any, bedrock: Any) -> list[Resource]:
    """Resources with the ownership tag. Clients: ``bedrock-agentcore-control`` and ``bedrock``."""
    found = []
    for memory in _pages(control.list_memories, "memories"):
        if memory.get("status") != "DELETING" and _owned_map(control, memory["arn"]):
            found.append(Resource("memory", memory["id"], memory["arn"], memory.get("status", "")))
    for runtime in _pages(control.list_agent_runtimes, "agentRuntimes"):
        if runtime.get("status") != "DELETING" and _owned_map(control, runtime["agentRuntimeArn"]):
            found.append(
                Resource(
                    "runtime",
                    runtime["agentRuntimeId"],
                    runtime["agentRuntimeArn"],
                    runtime.get("status", ""),
                )
            )
    for guardrail in _pages(bedrock.list_guardrails, "guardrails"):
        if guardrail.get("status") != "DELETING" and _owned_list(bedrock, guardrail["arn"]):
            found.append(
                Resource("guardrail", guardrail["id"], guardrail["arn"], guardrail.get("status", ""))
            )
    return found


def delete(resource: Resource, control: Any, bedrock: Any) -> None:
    if resource.kind == "memory":
        control.delete_memory(memoryId=resource.resource_id)
    elif resource.kind == "runtime":
        control.delete_agent_runtime(agentRuntimeId=resource.resource_id)
    elif resource.kind == "guardrail":
        bedrock.delete_guardrail(guardrailIdentifier=resource.resource_id)
    else:  # pragma: no cover - guarded by find_owned
        raise ValueError(f"unknown kind {resource.kind}")


def main(argv: list[str] | None = None, *, clients: tuple[Any, Any] | None = None) -> int:
    parser = argparse.ArgumentParser(description="List or delete resources tagged as created by this library")
    parser.add_argument("--delete", action="store_true", help="delete the listed resources")
    parser.add_argument("--yes", action="store_true", help="confirm deletion")
    args = parser.parse_args(argv)

    from tools.live import is_live, load_env

    load_env()
    if args.delete and not (is_live() and args.yes):
        parser.error("deleting needs PEL_LIVE=1 and --delete --yes")
    if clients is None:
        from tools.live import region
        from tools.live_budget import live_session

        if not is_live():
            parser.error("listing calls AWS; set PEL_LIVE=1 (nothing is deleted without --delete --yes)")
        session = live_session()
        clients = (session.client("bedrock-agentcore-control"), session.client("bedrock"))
        print(f"Region: {region()}")
    control, bedrock = clients
    owned = find_owned(control, bedrock)
    if not owned:
        print(f"No resources tagged {OWNER_KEY}={OWNER_VALUE}.")
        return 0
    for r in owned:
        print(f"{r.kind:9} {r.resource_id:40} {r.status:9} {r.arn}")
    if not args.delete:
        print(f"\n{len(owned)} resource(s) found. Re-run with PEL_LIVE=1 --delete --yes to delete them.")
        return 0
    for r in owned:
        delete(r, control, bedrock)
        print(f"deleting {r.kind} {r.resource_id}")
    print("Deletion is asynchronous; run the list again to confirm.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

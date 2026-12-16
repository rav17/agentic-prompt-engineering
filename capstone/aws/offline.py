"""Offline stand-ins for the AWS side of the capstone, shared by the tests and the demo.

``OfflineAws`` gives you, with no credentials and no network:

* an **AgentCore Gateway** that speaks MCP and runs the real Lambda handler (``InProcessTransport``), with an
  optional ``policy`` function that imitates AgentCore Policy;
* **AgentCore Memory** behind a real boto3 client (``FakeAgentCoreMemory``), including the checkpoint
  saver the LangGraph version uses;
* a ``CapstoneService`` for either framework, with the model's replies scripted by scenario.

Call ``install()`` first (it routes ``boto3.client("bedrock-agentcore")`` to the fake) and ``close()`` last.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import boto3

from capstone.aws.gateway_client import InProcessTransport
from capstone.aws.memory_store import AgentCoreKV, AgentCorePendingStore, AgentCoreProfileStore
from capstone.aws.service import CapstoneService, Dependencies, LangGraphEngine, Settings, StrandsEngine
from capstone.aws.tool_lambda import run_tool, tool_name_from
from capstone.scripts import fake_for
from tools.mocks import FakeAgentCoreMemory
from workforce.tools import WorkforceBackend

SIGNING_KEY = "offline-signing-key"
MEMORY_ID = "capstone_memory-abc1234567"


class OfflineAws:
    def __init__(self, policy: Callable[[str, dict[str, Any]], bool] | None = None) -> None:
        self.memory = FakeAgentCoreMemory(memory_id=MEMORY_ID)
        self.backend = WorkforceBackend()  # what the Lambda's tools change: bookings and escalations
        self.transport = InProcessTransport(handler=self._lambda, policy=policy)
        self._real_client = boto3.client
        self.client: Any = None
        self.kv: AgentCoreKV | None = None

    def _lambda(self, event: dict[str, Any], context: Any) -> dict[str, Any]:
        result = run_tool(tool_name_from(context), event, self.backend, SIGNING_KEY)
        return json.loads(result.to_text())

    def install(self) -> OfflineAws:
        real = self._real_client

        def client(service: str, *args: Any, **kwargs: Any):
            made = real(
                service,
                *args,
                region_name=kwargs.pop("region_name", "us-east-1"),
                aws_access_key_id="offline",
                aws_secret_access_key="offline",
                **kwargs,
            )
            return self.memory.install(made) if service == "bedrock-agentcore" else made

        boto3.client = client  # type: ignore[assignment]
        self.client = boto3.client("bedrock-agentcore")
        self.kv = AgentCoreKV(self.client, MEMORY_ID)
        return self

    def close(self) -> None:
        boto3.client = self._real_client  # type: ignore[assignment]

    def service(self, engine: str, scenario: str, *, allow_self_approval: bool = False) -> CapstoneService:
        """A service for ``engine`` ('strands' or 'langgraph') whose model replies follow ``scenario``."""
        from langgraph_checkpoint_aws import AgentCoreMemorySaver

        assert self.kv is not None, "call install() first"
        fake = fake_for(scenario)
        deps = Dependencies(
            transport_for=lambda token: self.transport,
            profile=AgentCoreProfileStore(self.kv),
            pending=AgentCorePendingStore(self.kv),
            checkpointer=AgentCoreMemorySaver(MEMORY_ID, region_name="us-east-1"),
        )
        settings = Settings(
            gateway_url="https://gateway.example",
            memory_id=MEMORY_ID,
            region="us-east-1",
            approval_key=SIGNING_KEY,
            allow_self_approval=allow_self_approval,
        )
        engine_object = StrandsEngine(fake) if engine == "strands" else LangGraphEngine(fake)
        return CapstoneService(engine_object, settings, deps)

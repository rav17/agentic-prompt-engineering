"""Offline mocks: run every example without AWS credentials or network access.

* ``FakeBedrockRuntime``: Converse, ConverseStream and CountTokens, with prompt-cache simulation.
* ``strands_bedrock_model`` / ``langchain_bedrock_chat``: real framework model classes wired to the fake.
* ``FakeAgentCoreMemory``: AgentCore Memory data-plane calls, with a billing meter.
"""

from tools.mocks.bedrock import FakeBedrockRuntime, FakeClock, fake_boto_client, offline_session
from tools.mocks.frameworks import (
    langchain_bedrock_chat,
    memory_session,
    strands_bedrock_model,
    strands_memory_session_manager,
)
from tools.mocks.memory import FakeAgentCoreMemory, billed_event_bytes

__all__ = [
    "FakeAgentCoreMemory",
    "FakeBedrockRuntime",
    "FakeClock",
    "billed_event_bytes",
    "fake_boto_client",
    "langchain_bedrock_chat",
    "memory_session",
    "offline_session",
    "strands_bedrock_model",
    "strands_memory_session_manager",
]

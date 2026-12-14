"""Wire the real Strands and LangChain Bedrock model classes to ``FakeBedrockRuntime``.

The frameworks build their real requests (system prompt, tool specs, cache points), so what the fake
receives is exactly what Bedrock would receive. Imports are lazy so ``tools`` works without the frameworks.
"""

from __future__ import annotations

from typing import Any

from tools.mocks.bedrock import FakeBedrockRuntime, fake_boto_client, offline_session

DEFAULT_MODEL_ID = "global.anthropic.claude-sonnet-5-5"


def strands_bedrock_model(fake: FakeBedrockRuntime, model_id: str = DEFAULT_MODEL_ID, **config: Any):
    """A ``strands.models.BedrockModel`` whose client calls go to ``fake``."""
    from strands.models import BedrockModel

    model = BedrockModel(model_id=model_id, boto_session=offline_session(), **config)
    fake.install(model.client)
    return model


def langchain_bedrock_chat(fake: FakeBedrockRuntime, model_id: str = DEFAULT_MODEL_ID, **kwargs: Any):
    """A ``langchain_aws.ChatBedrockConverse`` whose client calls go to ``fake``."""
    from langchain_aws import ChatBedrockConverse

    return ChatBedrockConverse(
        model_id=model_id,
        region_name="us-east-1",
        client=fake_boto_client(fake),
        bedrock_client=offline_session().client("bedrock"),
        **kwargs,
    )


def strands_memory_session_manager(memory: Any, **config: Any):
    """An ``AgentCoreMemorySessionManager`` whose data-plane calls go to a ``FakeAgentCoreMemory``.

    ``config`` is passed to ``AgentCoreMemoryConfig`` (session_id, actor_id, retrieval_config, batch_size...).
    """
    from bedrock_agentcore.memory.integrations.strands.config import AgentCoreMemoryConfig
    from bedrock_agentcore.memory.integrations.strands.session_manager import AgentCoreMemorySessionManager

    config.setdefault("memory_id", memory.memory_id)
    return AgentCoreMemorySessionManager(
        AgentCoreMemoryConfig(**config), region_name="us-east-1", boto_session=memory_session(memory)
    )


def memory_session(memory: Any, region_name: str = "us-east-1"):
    """A boto3 session (dummy credentials) whose ``bedrock-agentcore`` clients are served by ``memory``."""
    import boto3

    class _MemorySession(boto3.session.Session):
        def client(self, service_name: str, *args: Any, **kwargs: Any):  # type: ignore[override]
            client = super().client(service_name, *args, **kwargs)
            if service_name == "bedrock-agentcore":
                memory.install(client)
            return client

    return _MemorySession(
        aws_access_key_id="offline", aws_secret_access_key="offline", region_name=region_name
    )

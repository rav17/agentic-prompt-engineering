"""Pick the model backend: the offline fake by default, real Amazon Bedrock only when ``PEL_LIVE=1``.

Every example calls these two functions, so switching a whole example from scripted to live is one
environment variable. Live mode sends real requests and can incur charges; read
``docs/00-start-here/how-to-use.md`` first.
"""

from __future__ import annotations

from typing import Any

from tools.live import is_live, model_id
from tools.mocks import FakeBedrockRuntime, langchain_bedrock_chat, strands_bedrock_model


def mode(fake: FakeBedrockRuntime | None) -> str:
    return "offline mock" if (fake is not None and not is_live()) else "live"


def strands_model(fake: FakeBedrockRuntime | None, *, small: bool = False, **config: Any):
    """A Strands ``BedrockModel``. Offline it talks to ``fake``; live it talks to Bedrock."""
    if is_live():
        from strands.models import BedrockModel

        return BedrockModel(model_id=model_id(small=small), **config)
    return strands_bedrock_model(fake or FakeBedrockRuntime(), model_id(small=small), **config)


def langchain_model(fake: FakeBedrockRuntime | None, *, small: bool = False, **config: Any):
    """A LangChain ``ChatBedrockConverse``. Offline it talks to ``fake``; live it talks to Bedrock."""
    if is_live():
        from langchain_aws import ChatBedrockConverse

        return ChatBedrockConverse(model_id=model_id(small=small), **config)
    return langchain_bedrock_chat(fake or FakeBedrockRuntime(), model_id(small=small), **config)

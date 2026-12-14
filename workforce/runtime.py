"""Pick the model backend: the offline fake by default, real Amazon Bedrock only when ``PEL_LIVE=1``.

Every example calls these two functions, so switching a whole example from scripted to live is one
environment variable. Live mode sends real requests and can incur charges; read
``docs/00-start-here/how-to-use.md`` first.

In live mode every client is created from one boto3 session with a :class:`tools.live_budget.LiveMeter`
installed, so all live calls count against one spending and call limit (``PEL_LIVE_CAP_USD``, default
1.00; ``PEL_LIVE_MAX_CALLS``, default 200), and Strands uses non-streaming calls so usage can be metered.
"""

from __future__ import annotations

import os
from typing import Any

from tools.live import is_live, model_id, region
from tools.live_budget import LiveMeter
from tools.mocks import FakeBedrockRuntime, langchain_bedrock_chat, strands_bedrock_model

_LIVE: dict[str, Any] = {}


def live_meter() -> LiveMeter:
    """The process-wide meter for live calls (created on first use)."""
    if "meter" not in _LIVE:
        _LIVE["meter"] = LiveMeter(
            cap_usd=float(os.environ.get("PEL_LIVE_CAP_USD", "1.00")),
            max_calls=int(os.environ.get("PEL_LIVE_MAX_CALLS", "200")),
        )
    return _LIVE["meter"]


def live_session():
    """One metered boto3 session for every live client. Refuses to exist unless ``PEL_LIVE=1``."""
    if not is_live():
        raise RuntimeError("live AWS calls need PEL_LIVE=1")
    if "session" not in _LIVE:
        import boto3

        session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE") or None, region_name=region())
        _LIVE["session"] = live_meter().install(session)
    return _LIVE["session"]


def mode(fake: FakeBedrockRuntime | None) -> str:
    return "offline mock" if (fake is not None and not is_live()) else "live"


def strands_model(fake: FakeBedrockRuntime | None, *, small: bool = False, **config: Any):
    """A Strands ``BedrockModel``: offline it talks to ``fake``, live to Bedrock through the meter."""
    if is_live():
        from strands.models import BedrockModel

        config.setdefault("streaming", False)  # streaming usage cannot be metered
        return BedrockModel(model_id=model_id(small=small), boto_session=live_session(), **config)
    return strands_bedrock_model(fake or FakeBedrockRuntime(), model_id(small=small), **config)


def langchain_model(fake: FakeBedrockRuntime | None, *, small: bool = False, **config: Any):
    """A LangChain ``ChatBedrockConverse``: offline it uses ``fake``, live it uses the metered session."""
    if is_live():
        from langchain_aws import ChatBedrockConverse

        session = live_session()
        return ChatBedrockConverse(
            model_id=model_id(small=small),
            region_name=region(),
            client=session.client("bedrock-runtime"),
            bedrock_client=session.client("bedrock"),
            **config,
        )
    return langchain_bedrock_chat(fake or FakeBedrockRuntime(), model_id(small=small), **config)

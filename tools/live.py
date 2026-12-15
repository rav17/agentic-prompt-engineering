"""Offline-by-default switch shared by the examples and the command-line tools.

Everything runs against the offline fakes in ``tools/mocks`` unless ``PEL_LIVE=1``. Command-line entry
points call ``load_env()`` first, so a ``.env`` file in the current directory works like exported
variables. Values already in the environment win over the file.
"""

from __future__ import annotations

import os
from pathlib import Path

DEFAULT_MODEL_ID = "global.anthropic.claude-sonnet-5-5"
DEFAULT_SMALL_MODEL_ID = "amazon.nova-lite-v1:0"
DEFAULT_REGION = "us-east-1"


def load_env(path: str | Path = ".env") -> dict[str, str]:
    """Copy non-empty ``KEY=VALUE`` lines from ``path`` into ``os.environ``; return what was set."""
    file = Path(path)
    loaded: dict[str, str] = {}
    if not file.is_file():
        return loaded
    for raw in file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = (part.strip() for part in line.split("=", 1))
        value = value.strip("\"'")
        if key and value and key not in os.environ:
            os.environ[key] = value
            loaded[key] = value
    return loaded


def is_live() -> bool:
    return os.environ.get("PEL_LIVE") == "1"


def model_id(*, small: bool = False) -> str:
    if small:
        return os.environ.get("PEL_SMALL_MODEL_ID") or DEFAULT_SMALL_MODEL_ID
    return os.environ.get("PEL_MODEL_ID") or DEFAULT_MODEL_ID


def region() -> str:
    return os.environ.get("AWS_REGION") or DEFAULT_REGION


def bedrock_runtime():
    """A metered ``bedrock-runtime`` client from ``tools.live_budget.live_session()``.

    Refuses to build one unless ``PEL_LIVE=1``. Every call counts against ``PEL_LIVE_CAP_USD`` and
    ``PEL_LIVE_MAX_CALLS``; streaming calls are refused because their usage cannot be metered.
    """
    if not is_live():
        raise RuntimeError("live AWS calls need PEL_LIVE=1 (see .env.example)")
    from tools.live_budget import live_session

    return live_session().client("bedrock-runtime")

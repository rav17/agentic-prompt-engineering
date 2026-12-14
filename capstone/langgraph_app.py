"""Capstone: LangGraph implementation — same pipeline, different model mechanism."""

from __future__ import annotations

import json
from typing import Any

from capstone.pipeline import run_pipeline
from capstone.strands_app import MISSING_REQUEST, MOBILIZATION_REQUEST, STATUS_REQUEST, _scripted_fake_for
from tools.live import load_env
from tools.mocks import FakeBedrockRuntime
from workforce.runtime import langchain_model, mode


def _make_caller(fake: FakeBedrockRuntime | None, small: bool = False):
    def call(system: str, user: str) -> str:
        model = langchain_model(fake, small=small)
        result = model.invoke([("system", system), ("human", user)])
        return str(result.text).strip()

    return call


def run(request: str = MOBILIZATION_REQUEST, *, fake: FakeBedrockRuntime | None = None) -> dict[str, Any]:
    if fake is None:
        req_type = "mobilization" if "2026" in request else ("status" if "REQ-" in request else "missing")
        fake = _scripted_fake_for(req_type)
    result = run_pipeline(request, _make_caller(fake))
    result.total_tokens = fake.total_usage["totalTokens"]
    return {**result.to_dict(), "mode": mode(fake)}


def main() -> None:
    load_env()
    for label, request in [
        ("mobilization", MOBILIZATION_REQUEST),
        ("status query", STATUS_REQUEST),
        ("missing fields", MISSING_REQUEST),
    ]:
        print(f"\n=== {label} ===")
        print(json.dumps(run(request), indent=2))


if __name__ == "__main__":
    main()

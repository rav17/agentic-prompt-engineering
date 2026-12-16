"""AgentCore Runtime entry point, Strands version.

Run locally with ``agentcore dev``, or deploy it with the steps in ``capstone/DEPLOY.md``. Everything the
agent does is in ``capstone/pipeline.py`` and ``capstone/strands_app.py``; this file only receives the
request and hands it to the shared service.

Payloads::

    {"action": "submit",  "message": "Send 1 welder from Pune to Houston, 2026-09-14 to 2026-09-18."}
    {"action": "approve", "request_id": "REQ-5123", "approved": true}
"""

from __future__ import annotations

from functools import cache

from bedrock_agentcore.runtime import BedrockAgentCoreApp, RequestContext

from capstone.aws.service import (
    CapstoneService,
    StrandsEngine,
    build_dependencies,
    resolve_secrets,
    respond,
    settings_from_env,
)

app = BedrockAgentCoreApp()


@cache
def service() -> CapstoneService:
    """Built on first use, so importing this module needs no AWS configuration."""
    settings = resolve_secrets(settings_from_env())
    return CapstoneService(StrandsEngine(), settings, build_dependencies(settings))


@app.entrypoint
def invoke(payload: dict, context: RequestContext) -> dict:
    return respond(service, payload, context.request_headers, context.session_id)


if __name__ == "__main__":
    app.run()

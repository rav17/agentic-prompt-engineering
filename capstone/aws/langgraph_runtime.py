"""AgentCore Runtime entry point, LangGraph version.

Same payloads and same service as the Strands version (see ``strands_runtime.py``). The difference is
inside the engine: the stages are nodes of a ``StateGraph``, the approval node calls ``interrupt()``, and
``AgentCoreMemorySaver`` stores the checkpoint in AgentCore Memory, so a second call, even from another
Runtime session, can resume the graph.
"""

from __future__ import annotations

from functools import cache

from bedrock_agentcore.runtime import BedrockAgentCoreApp, RequestContext

from capstone.aws.service import (
    CapstoneService,
    LangGraphEngine,
    build_dependencies,
    respond,
    settings_from_env,
)

app = BedrockAgentCoreApp()


@cache
def service() -> CapstoneService:
    settings = settings_from_env()
    return CapstoneService(
        LangGraphEngine(tenant=settings.tenant), settings, build_dependencies(settings, checkpointer=True)
    )


@app.entrypoint
def invoke(payload: dict, context: RequestContext) -> dict:
    return respond(service, payload, context.request_headers, context.session_id)


if __name__ == "__main__":
    app.run()

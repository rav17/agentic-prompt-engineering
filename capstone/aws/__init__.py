"""The capstone on AWS: AgentCore Runtime, AgentCore Gateway and AgentCore Memory.

``capstone/pipeline.py`` holds the stages; the modules here connect them to the managed services:

====================  =====================================================================
Module                What it does
====================  =====================================================================
``tool_schemas``      Builds the Gateway tool schema (``tools.json``) from the workforce tools
``tool_lambda``       The Lambda function behind the Gateway target (validates, runs, redacts)
``gateway_client``    Calls Gateway tools over MCP; same interface as the in-process gateway
``memory_store``      Profile facts and pending approvals stored as AgentCore Memory events
``identity``          Turns the validated JWT forwarded by Runtime into a ``Principal``
``service``           One request handler shared by both frameworks (submit and approve)
``strands_runtime``   Runtime entry point for the Strands version
``langgraph_runtime`` Runtime entry point for the LangGraph version
``bundle``            Assembles a self-contained folder for ``agentcore deploy``
====================  =====================================================================

Everything runs offline in the tests with in-process fakes. See ``capstone/WALKTHROUGH.md`` to follow it
step by step and ``capstone/DEPLOY.md`` to deploy it.
"""

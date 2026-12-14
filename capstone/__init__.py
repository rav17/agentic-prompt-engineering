"""Capstone: Agentic AI Travel and Workforce Coordination Platform.

One request pipeline that classifies a message, extracts a validated request, plans and runs read-only
tools through the security gateway, prices the cheapest compliant option, waits for a human approval
bound to the exact booking, and reports a structured status update.

The stages live in :mod:`capstone.pipeline`. :mod:`capstone.strands_app` composes them in plain Python;
:mod:`capstone.langgraph_app` wires the same stages into a ``StateGraph`` that pauses with
``interrupt()`` for approval. It is deliberately a single pipeline, not a multi-agent system: see
``examples/m04_multi_agent/single_vs_multi.py`` for what extra agents would cost.
"""

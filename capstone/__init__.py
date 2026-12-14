"""Capstone: Agentic AI Travel and Workforce Coordination Platform.

This package integrates every skill from the library into one end-to-end application:
request understanding (classifier), planning (planner), multi-agent coordination
(supervisor + specialists), security (tool gateway + IAM), human approval, evaluation
(trajectory + LLM judge), and cost tracking.

Implemented twice: once with Strands (``strands_app.py``) and once with LangGraph
(``langgraph_app.py``). Both use the same ``workforce/`` domain, so the prompt and
tool engineering decisions are identical and directly comparable.
"""

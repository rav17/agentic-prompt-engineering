"""Shared synthetic workforce and travel domain for the framework examples and the capstone.

* ``data``: invented employees, flights, hotels, requests and policy snippets.
* ``models``: Pydantic schemas for tool arguments and structured outputs.
* ``tools``: framework-free business logic.
* ``policy``: the :class:`ToolGateway` that enforces authorization, validation, limits and approvals.
* ``adapters``: thin Strands and LangChain wrappers around one gateway.
* ``scripted``: helpers that script a fake model so every example runs offline.
"""

"""Thin Strands and LangChain wrappers around one :class:`ToolGateway`.

Both adapters are built from the same table (name, description, Pydantic schema) so the two frameworks show
the model identical tool contracts. Neither wrapper contains business logic: each forwards the model's
arguments to ``gateway.call`` and returns the compact JSON text.

Role-based exposure happens here too: a tool the principal may not use is **not registered**, so the model
never sees it. The gateway still checks again, because a registered list is not an authorization system.
"""

from __future__ import annotations

import inspect
from typing import Any

from workforce.models import (
    AvailabilityArgs,
    BookArgs,
    EscalateArgs,
    FlightArgs,
    HotelArgs,
    SearchPolicyArgs,
    StatusArgs,
)
from workforce.policy import ToolGateway

# One-line descriptions that say WHAT the tool does, WHEN to use it and what NOT to do. Short on purpose:
# every description is re-sent on every model call (see docs/04-agentic-prompt-design/tool-descriptions.md).
DESCRIPTIONS: dict[str, str] = {
    "check_availability": (
        "List employees with a skill who live in a city and are free for every day of a date window. "
        "Use before planning travel. Returns ids and names only."
    ),
    "search_flights": "Find flights between two cities, cheapest first. Returns flight ids and prices.",
    "search_hotels": "Find hotels in a city, cheapest first. Returns hotel ids and nightly rates.",
    "get_request_status": "Look up the state of an existing mobilization request by its ID (REQ-####).",
    "search_policy": "Search company travel and safety policy. Use for rules and limits, not for live data.",
    "escalate_exception": (
        "Open a ticket for a human when something cannot be solved with tools "
        "(no availability, no route, conflicting data). Do not use for normal questions."
    ),
    "book_travel": (
        "Book flights and hotel for employees. IRREVERSIBLE; needs human approval of these exact arguments."
        " Only call after the user has seen the plan and cost."
    ),
}

SCHEMAS = {
    "check_availability": AvailabilityArgs,
    "search_flights": FlightArgs,
    "search_hotels": HotelArgs,
    "get_request_status": StatusArgs,
    "search_policy": SearchPolicyArgs,
    "escalate_exception": EscalateArgs,
    "book_travel": BookArgs,
}


def _exposed(gateway: ToolGateway, names: set[str] | None) -> list[str]:
    allowed = gateway.allowed_tools()
    return [n for n in SCHEMAS if n in allowed and (names is None or n in names)]


def short_descriptions() -> dict[str, str]:
    """The first sentence of each description: what the cost exercise sends after trimming."""
    return {name: text.split(". ")[0].rstrip(".") + "." for name, text in DESCRIPTIONS.items()}


def strands_tools(
    gateway: ToolGateway, names: set[str] | None = None, descriptions: dict[str, str] | None = None
) -> list[Any]:
    """Strands tools: ``@tool`` takes the description and schema; the body forwards to the gateway."""
    from strands import tool

    descriptions = descriptions or DESCRIPTIONS

    def build(name: str):
        model = SCHEMAS[name]

        def run(**kwargs: Any) -> str:
            return gateway.call(name, kwargs).to_text()

        # Strands validates calls against the function signature, so give ``run`` the schema's fields.
        params = [
            inspect.Parameter(
                field_name,
                inspect.Parameter.KEYWORD_ONLY,
                annotation=field.annotation,
                default=inspect.Parameter.empty if field.is_required() else field.default,
            )
            for field_name, field in model.model_fields.items()
        ]
        run.__signature__ = inspect.Signature(params, return_annotation=str)  # type: ignore[attr-defined]
        run.__annotations__ = {p.name: p.annotation for p in params} | {"return": str}
        run.__name__ = name
        return tool(
            run,
            name=name,
            description=descriptions[name],
            inputSchema={"json": model.model_json_schema()},
        )

    return [build(n) for n in _exposed(gateway, names)]


def langchain_tools(gateway: ToolGateway, names: set[str] | None = None) -> list[Any]:
    """LangChain tools. ``StructuredTool`` takes the same description and Pydantic schema."""
    from langchain_core.tools import StructuredTool

    def build(name: str):
        def run(**kwargs: Any) -> str:
            return gateway.call(name, kwargs).to_text()

        return StructuredTool.from_function(
            func=run,
            name=name,
            description=DESCRIPTIONS[name],
            args_schema=SCHEMAS[name],
        )

    return [build(n) for n in _exposed(gateway, names)]

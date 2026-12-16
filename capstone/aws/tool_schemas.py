"""Build the AgentCore Gateway tool schema from the same descriptions and Pydantic models the agents use.

A Lambda target needs a list of tool definitions: ``name``, ``description`` and an ``inputSchema`` built
from ``type``, ``description``, ``properties``, ``required`` and ``items`` only. This module converts each
Pydantic model to that subset so the Gateway, the Lambda and the in-process gateway all describe a tool
the same way. The description text is prompt text: the model reads it when it decides which tool to call.

Regenerate the committed file after changing a tool or a description::

    python -m capstone.aws.tool_schemas --write

A test fails when ``tools.json`` and this module disagree.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from workforce.adapters import DESCRIPTIONS, SCHEMAS

TOOLS_JSON = Path(__file__).with_name("tools.json")
APPROVAL_FIELD = "approval_token"
APPROVAL_DESCRIPTION = (
    "Set by the application after a person approves these exact arguments. Never invent or guess one."
)
_KEEP_TYPES = {"string", "integer", "number", "boolean", "array", "object"}


def _property(schema: dict[str, Any]) -> dict[str, Any]:
    """One property in the Gateway's schema subset."""
    kind = schema.get("type")
    if kind not in _KEEP_TYPES:
        kind = "string"
    out: dict[str, Any] = {"type": kind}
    description = schema.get("description", "")
    if "enum" in schema:
        description = f"{description} One of: {', '.join(map(str, schema['enum']))}.".strip()
    if schema.get("format") == "date" and "YYYY-MM-DD" not in description:
        description = f"{description} Format YYYY-MM-DD.".strip()
    if description:
        out["description"] = description
    if kind == "array":
        out["items"] = _property(schema.get("items", {"type": "string"}))
    return out


def input_schema(name: str) -> dict[str, Any]:
    model = SCHEMAS[name].model_json_schema()
    properties = {key: _property(value) for key, value in model.get("properties", {}).items()}
    if name == "book_travel":
        properties[APPROVAL_FIELD] = {"type": "string", "description": APPROVAL_DESCRIPTION}
    schema: dict[str, Any] = {"type": "object", "properties": properties}
    if model.get("required"):
        schema["required"] = list(model["required"])
    return schema


def gateway_tools() -> list[dict[str, Any]]:
    """The tool definitions for the Lambda target, in a stable order."""
    return [
        {"name": name, "description": DESCRIPTIONS[name], "inputSchema": input_schema(name)}
        for name in SCHEMAS
    ]


def render() -> str:
    return json.dumps(gateway_tools(), indent=2) + "\n"


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if "--write" in args:
        TOOLS_JSON.write_text(render(), encoding="utf-8", newline="\n")
        print(f"wrote {TOOLS_JSON}")
    else:
        print(render(), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

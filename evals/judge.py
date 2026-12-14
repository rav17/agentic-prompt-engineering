"""Rule-based judge for golden-set evals. Deterministic, offline, free.

Checks supported in a dataset case (all optional)::

    {"must_include": ["refund"], "must_not_include": ["sorry"], "max_words": 60,
     "regex": "^\\{", "json_fields": {"category": "returns"}}
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any


def first_json_object(text: str) -> dict[str, Any] | None:
    """Parse the first ``{...}`` object in ``text`` (models sometimes wrap JSON in prose or fences)."""
    decoder = json.JSONDecoder()
    for i, ch in enumerate(text):
        if ch == "{":
            try:
                obj, _ = decoder.raw_decode(text[i:])
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                return obj
    return None


def judge(output: str, checks: Mapping[str, Any]) -> tuple[bool, list[str]]:
    """Return (passed, reasons for failure)."""
    reasons: list[str] = []
    lower = output.lower()
    for s in checks.get("must_include", []):
        if s.lower() not in lower:
            reasons.append(f"missing {s!r}")
    for s in checks.get("must_not_include", []):
        if s.lower() in lower:
            reasons.append(f"contains forbidden {s!r}")
    if "max_words" in checks and len(output.split()) > checks["max_words"]:
        reasons.append(f"{len(output.split())} words > {checks['max_words']}")
    if "regex" in checks and not re.search(checks["regex"], output, re.S):
        reasons.append(f"does not match /{checks['regex']}/")
    if "json_fields" in checks:
        obj = first_json_object(output)
        if obj is None:
            reasons.append("no JSON object")
        else:
            for k, v in checks["json_fields"].items():
                if obj.get(k) != v:
                    reasons.append(f"{k}={obj.get(k)!r}, expected {v!r}")
    return not reasons, reasons

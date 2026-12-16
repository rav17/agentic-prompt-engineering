"""Who is calling? Build a :class:`Principal` from the JWT that AgentCore Runtime forwards.

When a Runtime uses a ``CUSTOM_JWT`` authorizer and ``Authorization`` is on its request header allowlist,
Runtime validates the token (issuer, signature, expiry, audience) and forwards the header to your code in
``context.request_headers``. This module only *reads* the claims of a token Runtime has already checked.
It does not verify signatures. Never use it on a token that did not come through such a Runtime.

Role comes from the ``role`` claim or from ``cognito:groups``. A caller with no recognised role is a
``viewer``: the least privileged principal.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Mapping
from typing import Any

from workforce.policy import ROLE_TOOLS, Principal

ROLE_ORDER = ("manager", "coordinator", "viewer")  # highest first


class AuthError(Exception):
    """The request carries no usable identity."""


def bearer_token(headers: Mapping[str, str] | None) -> str | None:
    """The bearer token from an ``Authorization`` header (header names are case-insensitive)."""
    for name, value in (headers or {}).items():
        if name.lower() == "authorization" and value.lower().startswith("bearer "):
            return value[7:].strip() or None
    return None


def claims_from_token(token: str) -> dict[str, Any]:
    """Decode the payload of a JWT without verifying it (see the module note)."""
    try:
        payload = token.split(".")[1]
        padded = payload + "=" * (-len(payload) % 4)
        claims = json.loads(base64.urlsafe_b64decode(padded))
    except (IndexError, ValueError) as exc:
        raise AuthError("the bearer token is not a JWT") from exc
    if not isinstance(claims, dict):
        raise AuthError("the bearer token payload is not an object")
    return claims


def role_from_claims(claims: Mapping[str, Any]) -> str:
    """The highest role named in ``role`` or ``cognito:groups``; ``viewer`` when none is recognised."""
    names: list[str] = []
    role = claims.get("role")
    if isinstance(role, str):
        names.append(role)
    groups = claims.get("cognito:groups")
    if isinstance(groups, list):
        names += [g for g in groups if isinstance(g, str)]
    for candidate in ROLE_ORDER:
        if candidate in names and candidate in ROLE_TOOLS:
            return candidate
    return "viewer"


def principal_from_headers(headers: Mapping[str, str] | None, *, dev_identity: bool = False) -> Principal:
    """The authenticated caller. ``dev_identity`` allows a local run with no token; never deploy with it."""
    token = bearer_token(headers)
    if token is None:
        if dev_identity:
            return Principal("dev-user", "coordinator")
        raise AuthError(
            "no bearer token: configure a CUSTOM_JWT authorizer and allow the Authorization header"
        )
    claims = claims_from_token(token)
    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject:
        raise AuthError("the token has no 'sub' claim")
    return Principal(subject, role_from_claims(claims))

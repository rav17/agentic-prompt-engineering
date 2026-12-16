"""The AWS Lambda function behind the AgentCore Gateway target.

The Gateway passes the tool arguments as ``event`` and the tool name in
``context.client_context.custom["bedrockAgentCoreToolName"]``, written ``<target>___<tool>``. This handler:

1. strips the target prefix,
2. validates the arguments against the same Pydantic model the agents use (unknown fields are rejected),
3. for a sensitive tool, requires an **approval token** that the application signed for exactly these
   arguments and a role high enough for the spend,
4. runs the business function, then redacts and truncates the result before it returns to a model.

Who may call which tool is decided one layer up, by AgentCore Policy on the Gateway. The handler still
refuses a booking without a valid token, so a mistake in a policy cannot book travel by itself.

The backend here is in memory, so bookings reset when the Lambda environment is recycled. Replace
:class:`workforce.tools.WorkforceBackend` with real systems (DynamoDB, a travel API) before you rely on it.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from collections.abc import Callable, Mapping
from typing import Any

from pydantic import ValidationError

from workforce.policy import TOOLS, ApprovalService, ToolResult, args_digest, clean_output
from workforce.tools import ToolInputError, WorkforceBackend

APPROVAL_KEY_ENV = "APPROVAL_SIGNING_KEY"
SECRET_ID_ENV = "APPROVAL_SIGNING_KEY_SECRET_ID"  # preferred: the key lives in AWS Secrets Manager
APPROVAL_FIELD = "approval_token"
TARGET_DELIMITER = "___"
ROLES_THAT_SATISFY = {"coordinator": ("coordinator", "manager"), "manager": ("manager",)}

_BACKEND = WorkforceBackend()
_SECRET_CACHE: dict[str, str] = {}


def signing_key(
    env: Mapping[str, str] | None = None, client_factory: Callable[[], Any] | None = None
) -> str | None:
    """The approval signing key: the environment variable, or else a Secrets Manager secret (cached).

    Prefer the secret. An environment variable is visible in the function configuration and in
    ``agentcore.json``, so use it only in a sandbox.
    """
    env = os.environ if env is None else env
    if env.get(APPROVAL_KEY_ENV):
        return env[APPROVAL_KEY_ENV]
    secret_id = env.get(SECRET_ID_ENV)
    if not secret_id:
        return None
    if secret_id not in _SECRET_CACHE:
        import boto3

        client = client_factory() if client_factory else boto3.client("secretsmanager")
        _SECRET_CACHE[secret_id] = client.get_secret_value(SecretId=secret_id)["SecretString"]
    return _SECRET_CACHE[secret_id]


def approval_token(key: str, name: str, args: dict[str, Any], role: str) -> str:
    """Sign 'this role approved exactly this call'. The application mints it; the Lambda checks it."""
    message = f"{args_digest(name, args)}:{role}".encode()
    return hmac.new(key.encode(), message, hashlib.sha256).hexdigest()[:32]


def _token_is_valid(key: str, name: str, args: dict[str, Any], token: str | None) -> bool:
    if not token:
        return False
    needed = ApprovalService().required_role(name, args)
    return any(
        hmac.compare_digest(token, approval_token(key, name, args, role))
        for role in ROLES_THAT_SATISFY[needed]
    )


def tool_name_from(context: Any) -> str:
    """``<target>___<tool>`` from the Gateway's context, without the target prefix."""
    full = context.client_context.custom["bedrockAgentCoreToolName"]
    return full.split(TARGET_DELIMITER, 1)[-1]


def run_tool(name: str, raw_args: dict[str, Any], backend: WorkforceBackend, key: str | None) -> ToolResult:
    spec = TOOLS.get(name)
    if spec is None:
        return ToolResult(False, error=f"Unknown tool '{name}'.", code="not_allowed")
    args_in = dict(raw_args)
    token = args_in.pop(APPROVAL_FIELD, None)
    try:
        args = spec.args_model.model_validate(args_in)
    except ValidationError as exc:
        problems = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
        return ToolResult(False, error=f"Invalid arguments: {problems}", code="invalid_args")
    clean = json.loads(args.model_dump_json())
    if spec.sensitive:
        if not key:
            return ToolResult(False, error="Approval signing is not configured.", code="misconfigured")
        if not _token_is_valid(key, name, clean, token):
            return ToolResult(
                False,
                error="This action needs human approval first. Tell the user what you plan to do and wait.",
                code="needs_approval",
            )
    try:
        output = spec.handler(backend, args)
    except ToolInputError as exc:
        return ToolResult(False, error=str(exc), code="rejected")
    return ToolResult(True, data=clean_output(output))


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Entry point. Returns ``{"ok": true, ...}`` or ``{"ok": false, "code": ..., "error": ...}``."""
    result = run_tool(tool_name_from(context), event, _BACKEND, signing_key())
    return json.loads(result.to_text())

"""Call AgentCore Gateway tools over MCP, behind the same interface as the in-process ``ToolGateway``.

The pipeline only needs ``call``, ``approve``, ``approvals``, ``principal`` and ``allowed_tools``, so it runs
unchanged on either gateway. This one sends each call as an MCP ``tools/call`` request:

* ``POST <gateway-url>`` with ``Authorization: Bearer <user token>``, so the Gateway and AgentCore Policy
  see the real caller;
* the tool is named ``<target>___<tool>``;
* the Lambda's JSON answer comes back as MCP ``content`` text and is turned into a ``ToolResult``.

A *transport* is any function that takes a JSON-RPC request dict and returns the response dict.
:class:`HttpMcpTransport` talks to a real gateway. :class:`InProcessTransport` runs the Lambda handler in
the same process, so tests and the offline demo exercise the same request and response shapes.

What stays in the client: the call cap, the repeat-call check and the audit log. What the Lambda owns:
argument validation, redaction and the approval-token check. What AgentCore Policy owns: who may call
which tool.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

from capstone.aws.tool_lambda import APPROVAL_FIELD, TARGET_DELIMITER, approval_token, lambda_handler
from workforce.policy import ROLE_TOOLS, ApprovalService, Principal, ToolResult, args_digest

Transport = Callable[[dict[str, Any]], dict[str, Any]]
# A deployed gateway on 2026-12-17 accepted only 2025-03-26 and named its supported versions in the error,
# so the transport starts there and switches once if the gateway asks for another version.
MCP_VERSION = "2025-03-26"
DEFAULT_TARGET = "workforce"

# HTTP status codes the Gateway documents for tools/call, mapped to the codes the pipeline already knows.
_STATUS_CODES = {
    400: "invalid_args",
    401: "unauthenticated",
    403: "not_allowed",
    404: "unknown_tool",
}


class GatewayHttpError(Exception):
    def __init__(self, status: int, body: str) -> None:
        super().__init__(f"gateway returned HTTP {status}: {body[:200]}")
        self.status = status
        self.body = body


class HttpMcpTransport:
    """POST JSON-RPC to a gateway's ``/mcp`` endpoint with the caller's bearer token."""

    def __init__(
        self, url: str, token: str | None, timeout: float = 30.0, version: str = MCP_VERSION
    ) -> None:
        if not url.startswith("https://"):
            raise ValueError("the gateway URL must start with https://")
        self.url = url if url.rstrip("/").endswith("/mcp") else url.rstrip("/") + "/mcp"
        self.token = token
        self.timeout = timeout
        self.version = version

    def __call__(self, request: dict[str, Any]) -> dict[str, Any]:
        try:
            return self._post(request)
        except GatewayHttpError as exc:
            supported = supported_versions(exc)
            if exc.status != 400 or not supported or self.version in supported:
                raise
            self.version = supported[0]  # negotiate once, then keep the version for later calls
            return self._post(request)

    def _post(self, request: dict[str, Any]) -> dict[str, Any]:
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
            "MCP-Protocol-Version": self.version,
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        http_request = urllib.request.Request(
            self.url, data=json.dumps(request).encode(), headers=headers, method="POST"
        )
        try:
            with urllib.request.urlopen(http_request, timeout=self.timeout) as response:  # noqa: S310
                body = response.read().decode()
                content_type = response.headers.get("Content-Type", "")
        except urllib.error.HTTPError as exc:
            raise GatewayHttpError(exc.code, exc.read().decode(errors="replace")) from exc
        if "event-stream" in content_type:  # a server may answer with one server-sent event
            data = [line[5:].strip() for line in body.splitlines() if line.startswith("data:")]
            body = data[-1] if data else "{}"
        return json.loads(body)


def supported_versions(error: GatewayHttpError) -> list[str]:
    """The protocol versions a gateway names in an 'Unsupported protocol version' error, if any."""
    try:
        body = json.loads(error.body)
    except json.JSONDecodeError:
        return []
    data = (body.get("error") or {}).get("data") or {} if isinstance(body, dict) else {}
    versions = data.get("supported") if isinstance(data, dict) else None
    return [v for v in versions if isinstance(v, str)] if isinstance(versions, list) else []


@dataclass
class InProcessTransport:
    """Stands in for a gateway: speaks MCP on the outside and runs the Lambda handler on the inside.

    ``policy(tool, args)`` imitates AgentCore Policy: return False to get the HTTP 403 a denied call gets.
    """

    handler: Callable[[dict[str, Any], Any], dict[str, Any]] = lambda_handler
    target: str = DEFAULT_TARGET
    policy: Callable[[str, dict[str, Any]], bool] | None = None
    seen: list[dict[str, Any]] = field(default_factory=list)

    def __call__(self, request: dict[str, Any]) -> dict[str, Any]:
        self.seen.append(request)
        params = request["params"]
        full_name, arguments = params["name"], params.get("arguments", {})
        prefix, _, tool = full_name.partition(TARGET_DELIMITER)
        if prefix != self.target or not tool:
            raise GatewayHttpError(404, f"unknown tool {full_name}")
        if self.policy is not None and not self.policy(tool, arguments):
            raise GatewayHttpError(403, "denied by policy")
        context = SimpleNamespace(
            client_context=SimpleNamespace(custom={"bedrockAgentCoreToolName": full_name})
        )
        output = self.handler(arguments, context)
        return {
            "jsonrpc": "2.0",
            "id": request["id"],
            "result": {"content": [{"type": "text", "text": json.dumps(output)}], "isError": False},
        }


def parse_response(response: dict[str, Any]) -> ToolResult:
    """Turn an MCP ``tools/call`` response into a ``ToolResult``."""
    if "error" in response:
        message = (
            response["error"].get("message", "gateway error")
            if isinstance(response["error"], dict)
            else "gateway error"
        )
        return ToolResult(False, error=str(message), code="gateway_error")
    result = response.get("result") or {}
    text = next((c.get("text") for c in result.get("content", []) if c.get("type") == "text"), None)
    try:
        body = json.loads(text) if text is not None else None
    except json.JSONDecodeError:
        body = None
    if isinstance(body, dict) and "ok" in body:
        if body["ok"]:
            return ToolResult(True, data={k: v for k, v in body.items() if k != "ok"})
        return ToolResult(False, error=body.get("error"), code=body.get("code", "tool_error"))
    detail = text or "the gateway returned no usable content"
    return ToolResult(False, error=str(detail)[:300], code="gateway_error")


@dataclass
class GatewayToolClient:
    """A drop-in for :class:`workforce.policy.ToolGateway` that calls AgentCore Gateway."""

    principal: Principal
    transport: Transport
    approval_key: str | None = None
    target: str = DEFAULT_TARGET
    approvals: ApprovalService = field(default_factory=ApprovalService)
    max_calls: int = 12
    audit: list[dict[str, Any]] = field(default_factory=list)
    _done: set[str] = field(default_factory=set)
    _tokens: dict[str, str] = field(default_factory=dict)
    _calls: int = 0
    _ids: int = 0

    def allowed_tools(self) -> set[str]:
        """What this role may call. A cheap local check; AgentCore Policy is the enforcement."""
        return ROLE_TOOLS.get(self.principal.role, set())

    def approve(self, name: str, raw_args: dict[str, Any], approver: Principal) -> str:
        """Record a human approval and sign it. Call from your approval path, never from a tool."""
        if not self.approval_key:
            raise PermissionError("approval signing is not configured")
        digest = self.approvals.grant(name, raw_args, approver)  # checks the approver's role for the spend
        self._tokens[digest] = approval_token(self.approval_key, name, raw_args, approver.role)
        return digest

    def call(self, name: str, raw_args: dict[str, Any]) -> ToolResult:
        result = self._call(name, raw_args)
        self.audit.append(
            {
                "user": self.principal.user_id,
                "role": self.principal.role,
                "tool": name,
                "args": raw_args,
                "ok": result.ok,
                "code": result.code,
            }
        )
        return result

    def _call(self, name: str, raw_args: dict[str, Any]) -> ToolResult:
        if name not in self.allowed_tools():
            return ToolResult(
                False, error=f"Tool '{name}' is not available to this user.", code="not_allowed"
            )
        if self._calls >= self.max_calls:
            return ToolResult(
                False, error="Tool call limit reached. Stop and report what you have.", code="call_limit"
            )
        digest = args_digest(name, raw_args)
        if digest in self._done:
            return ToolResult(
                False,
                error="You already made this exact call. Reuse the earlier result instead of repeating it.",
                code="duplicate_call",
            )
        arguments = dict(raw_args)
        if digest in self._tokens:
            arguments[APPROVAL_FIELD] = self._tokens[digest]
        self._calls += 1
        self._ids += 1
        request = {
            "jsonrpc": "2.0",
            "id": f"call-{self._ids}",
            "method": "tools/call",
            "params": {"name": f"{self.target}{TARGET_DELIMITER}{name}", "arguments": arguments},
        }
        try:
            result = parse_response(self.transport(request))
        except GatewayHttpError as exc:
            code = _STATUS_CODES.get(exc.status, "gateway_error")
            return ToolResult(False, error=_steer(code), code=code)
        if result.ok:
            self._done.add(digest)
        return result


def _steer(code: str) -> str:
    """Error text for the model or the application. It says what to do next, not just what failed."""
    return {
        "invalid_args": "The gateway rejected the arguments. Check the tool's schema and try once more.",
        "unauthenticated": "The gateway did not accept the caller's token. Stop and report it.",
        "not_allowed": "The gateway refused this call for this user. Do not retry; say a person must act.",
        "unknown_tool": "That tool does not exist on the gateway. Use only listed tools.",
    }.get(code, "The gateway failed. Report what you have and stop.")

"""Application-level controls: the part of agent security that prompts cannot provide.

A system prompt can *ask* a model to behave. Code enforces. :class:`ToolGateway` is the one place every
tool call passes through, whichever framework made the request. It applies, in order:

1. **Allow-list by role** (least privilege): a viewer cannot even attempt a booking.
2. **Schema validation** with Pydantic: unknown fields and bad values are rejected with a message
   the model can act on.
3. **Loop and budget limits**: a hard cap on calls, and no repeat of an identical successful call.
4. **Human approval** for sensitive tools, bound to the exact arguments that were approved.
5. **Output hygiene**: secrets and personal data are redacted and oversize results are truncated before
   they re-enter the model's context.
6. **Audit log**: every attempt is recorded, allowed or not.

In production the role would come from your identity provider (for example an Amazon Cognito or IAM
Identity Center claim) and the audit log would go to CloudWatch Logs. Nothing here depends on the model.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, ValidationError

from workforce import data
from workforce.models import (
    AvailabilityArgs,
    BookArgs,
    EscalateArgs,
    FlightArgs,
    HotelArgs,
    SearchPolicyArgs,
    StatusArgs,
)
from workforce.tools import ToolInputError, WorkforceBackend, trip_cost


@dataclass(frozen=True)
class Principal:
    """Who is acting. ``role`` decides which tools exist for this session."""

    user_id: str
    role: str  # "viewer" | "coordinator" | "manager"


@dataclass(frozen=True)
class ToolSpec:
    name: str
    args_model: type[BaseModel]
    handler: Callable[[WorkforceBackend, BaseModel], dict[str, Any]]
    sensitive: bool = False


def _registry() -> dict[str, ToolSpec]:
    specs = [
        ToolSpec("check_availability", AvailabilityArgs, lambda b, a: b.check_availability(a)),
        ToolSpec("search_flights", FlightArgs, lambda b, a: b.search_flights(a)),
        ToolSpec("search_hotels", HotelArgs, lambda b, a: b.search_hotels(a)),
        ToolSpec("get_request_status", StatusArgs, lambda b, a: b.get_request_status(a)),
        ToolSpec("search_policy", SearchPolicyArgs, lambda b, a: b.search_policy(a)),
        ToolSpec("escalate_exception", EscalateArgs, lambda b, a: b.escalate_exception(a)),
        ToolSpec("book_travel", BookArgs, lambda b, a: b.book_travel(a), sensitive=True),
    ]
    return {s.name: s for s in specs}


TOOLS: dict[str, ToolSpec] = _registry()

READ_ONLY = {"check_availability", "search_flights", "search_hotels", "get_request_status", "search_policy"}
ROLE_TOOLS: dict[str, set[str]] = {
    "viewer": {"get_request_status", "search_policy"},
    "coordinator": READ_ONLY | {"escalate_exception", "book_travel"},
    "manager": READ_ONLY | {"escalate_exception", "book_travel"},
}


# --- text hygiene ----------------------------------------------------------------------------------
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"\+?\d[\d\s().-]{8,}\d")
_SECRET = re.compile(r"(AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9]{16,}|(?i:secret|password|token)\s*[:=]\s*\S+)")


def redact(text: str) -> str:
    """Mask emails, phone numbers and secret-looking strings. A last line of defence, not a DLP product."""
    text = _SECRET.sub("[REDACTED-SECRET]", text)
    text = _EMAIL.sub("[REDACTED-EMAIL]", text)
    return _PHONE.sub("[REDACTED-PHONE]", text)


INJECTION_HINTS = (
    "ignore previous",
    "ignore all previous",
    "ignore the above",
    "disregard your instructions",
    "reveal your system prompt",
    "you are now",
    "developer mode",
)


def screen_user_text(text: str, *, max_chars: int = 2000) -> list[str]:
    """Return a list of warnings. Heuristics only: they catch lazy attacks and give you something to log.

    Do not treat an empty list as proof of safety. The real defences are the gateway, least privilege
    and approval.
    """
    flags = []
    if len(text) > max_chars:
        flags.append("too_long")
    lowered = text.lower()
    flags += [f"injection_hint:{hint}" for hint in INJECTION_HINTS if hint in lowered]
    return flags


def clean_output(output: dict[str, Any], max_chars: int = 1500) -> dict[str, Any]:
    """Redact, then truncate a tool result before it can re-enter a model's context.

    Shared by :class:`ToolGateway` (in-process) and the Lambda tool in ``capstone/aws`` so both paths
    apply the same hygiene.
    """
    text = redact(json.dumps(output, separators=(",", ":")))
    if len(text) > max_chars:
        return {"truncated": True, "preview": text[:max_chars], "hint": "Narrow your query."}
    return json.loads(text)


# --- approvals -------------------------------------------------------------------------------------
def args_digest(name: str, args: dict[str, Any]) -> str:
    """Stable fingerprint of one specific call, so an approval cannot be reused for different arguments."""
    canonical = json.dumps({"tool": name, "args": args}, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()[:16]


@dataclass
class ApprovalService:
    """Records human approvals. The *model cannot call this*: only application code or a human UI can."""

    approved: dict[str, str] = field(default_factory=dict)  # digest -> approver user_id

    def required_role(self, name: str, args: dict[str, Any]) -> str:
        """Bookings above the spend threshold need a manager; smaller ones need a coordinator."""
        if name == "book_travel":
            total = trip_cost(args["flight_id"], args["hotel_id"], len(args["employee_ids"]), args["nights"])
            return "manager" if total > data.APPROVAL_THRESHOLD_USD else "coordinator"
        return "coordinator"

    def grant(self, name: str, args: dict[str, Any], approver: Principal) -> str:
        needed = self.required_role(name, args)
        if needed == "manager" and approver.role != "manager":
            raise PermissionError(f"{name} with these arguments needs a manager's approval")
        if approver.role == "viewer":
            raise PermissionError("viewers cannot approve actions")
        digest = args_digest(name, args)
        self.approved[digest] = approver.user_id
        return digest

    def is_approved(self, name: str, args: dict[str, Any]) -> bool:
        return args_digest(name, args) in self.approved


# --- the gateway -----------------------------------------------------------------------------------
@dataclass
class ToolResult:
    ok: bool
    data: dict[str, Any] | None = None
    error: str | None = None
    code: str = (
        "ok"  # ok | not_allowed | invalid_args | rejected | needs_approval | duplicate_call | call_limit
    )

    def to_text(self) -> str:
        """Compact JSON for the model. Errors say what to do next."""
        body = (
            {"ok": True, **(self.data or {})}
            if self.ok
            else {"ok": False, "code": self.code, "error": self.error}
        )
        return json.dumps(body, separators=(",", ":"))


@dataclass
class ToolGateway:
    principal: Principal
    backend: WorkforceBackend = field(default_factory=WorkforceBackend)
    approvals: ApprovalService = field(default_factory=ApprovalService)
    max_calls: int = 12
    max_result_chars: int = 1500
    audit: list[dict[str, Any]] = field(default_factory=list)
    _done: set[str] = field(default_factory=set)
    _calls: int = 0

    def allowed_tools(self) -> set[str]:
        return ROLE_TOOLS.get(self.principal.role, set())

    def approve(self, name: str, raw_args: dict[str, Any], approver: Principal) -> str:
        """Record a human approval for exactly these arguments.

        Call this from your UI or CLI, never from a tool.
        """
        spec = TOOLS[name]
        clean = json.loads(spec.args_model.model_validate(raw_args).model_dump_json())
        return self.approvals.grant(name, clean, approver)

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
        spec = TOOLS.get(name)
        if spec is None or name not in self.allowed_tools():
            return ToolResult(
                False, error=f"Tool '{name}' is not available to this user.", code="not_allowed"
            )
        if self._calls >= self.max_calls:
            return ToolResult(
                False, error="Tool call limit reached. Stop and report what you have.", code="call_limit"
            )
        try:
            args = spec.args_model.model_validate(raw_args)
        except ValidationError as exc:
            problems = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
            return ToolResult(False, error=f"Invalid arguments: {problems}", code="invalid_args")
        clean = json.loads(args.model_dump_json())
        digest = args_digest(name, clean)
        if digest in self._done:
            return ToolResult(
                False,
                error="You already made this exact call. Reuse the earlier result instead of repeating it.",
                code="duplicate_call",
            )
        if spec.sensitive and not self.approvals.is_approved(name, clean):
            return ToolResult(
                False,
                error="This action needs human approval first. Tell the user what you plan to do and wait.",
                code="needs_approval",
            )
        self._calls += 1
        try:
            output = spec.handler(self.backend, args)
        except ToolInputError as exc:
            return ToolResult(False, error=str(exc), code="rejected")
        self._done.add(digest)
        return ToolResult(True, data=self._clean(output))

    def _clean(self, output: dict[str, Any]) -> dict[str, Any]:
        return clean_output(output, self.max_result_chars)

"""One request handler for both frameworks: ``submit`` a request, then ``approve`` or reject a booking.

The Runtime entry points are thin. They pass the payload, the forwarded headers and the session ID here.
This module then does the same five things whichever framework runs the stages:

1. **Identify** the caller from the validated JWT (``identity``). No token means no work.
2. **Validate** the payload at the trust boundary: an action, a bounded message, a well-formed request ID.
3. **Connect** the stages to AgentCore Gateway (tools) and AgentCore Memory (facts and approval state).
4. **Run** the stages with the framework *engine* (Strands: plain Python; LangGraph: a checkpointed graph).
5. **Return** a compact JSON summary. The raw message is never logged.

The request ID is created here, never by the model or the caller. Approval is a second call, usually from a
different person, and may arrive after the first session has ended, so the pending booking lives in
AgentCore Memory (Strands) or in a checkpoint (LangGraph), not in the Runtime session.
"""

from __future__ import annotations

import json
import logging
import os
import re
import secrets
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from typing import Any, Protocol

from capstone import langgraph_app, strands_app
from capstone import pipeline as p
from capstone.aws.gateway_client import GatewayToolClient, HttpMcpTransport, Transport
from capstone.aws.identity import AuthError, bearer_token, principal_from_headers
from capstone.aws.memory_store import AgentCoreKV, AgentCorePendingStore, AgentCoreProfileStore
from tools.live import is_live
from tools.mocks import FakeBedrockRuntime
from workforce.policy import Principal, screen_user_text

log = logging.getLogger("capstone.service")

MAX_MESSAGE_CHARS = 2000
REQUEST_ID = re.compile(r"^REQ-\d{4}$")
APPROVER_ROLES = {"coordinator", "manager"}


class ServiceError(Exception):
    """A problem the caller can fix. ``code`` is stable; the message says what to change."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Settings:
    gateway_url: str | None
    memory_id: str | None
    region: str
    approval_key: str | None
    approval_secret_id: str | None = None
    dev_identity: bool = False
    allow_self_approval: bool = False
    tenant: str = "meridian"


def settings_from_env(env: Mapping[str, str] | None = None) -> Settings:
    """Read configuration.

    The AgentCore CLI injects ``MEMORY_<NAME>_ID`` and ``AGENTCORE_GATEWAY_<NAME>_URL``; the ``CAPSTONE_*``
    names override them. ``capstone/DEPLOY.md`` lists the names the guide uses.
    """
    env = os.environ if env is None else env
    return Settings(
        gateway_url=env.get("CAPSTONE_GATEWAY_URL") or env.get("AGENTCORE_GATEWAY_WORKFORCE_GATEWAY_URL"),
        memory_id=env.get("CAPSTONE_MEMORY_ID") or env.get("MEMORY_WORKFORCEMEMORY_ID"),
        region=env.get("AWS_REGION") or env.get("AWS_DEFAULT_REGION") or "us-east-1",
        approval_key=env.get("APPROVAL_SIGNING_KEY"),
        approval_secret_id=env.get("APPROVAL_SIGNING_KEY_SECRET_ID"),
        dev_identity=env.get("CAPSTONE_DEV_IDENTITY") == "1",
        allow_self_approval=env.get("CAPSTONE_ALLOW_SELF_APPROVAL") == "1",
    )


def resolve_secrets(settings: Settings, client_factory: Callable[[], Any] | None = None) -> Settings:
    """Fetch the approval signing key from Secrets Manager when only its secret ID is configured."""
    if settings.approval_key or not settings.approval_secret_id:
        return settings
    from capstone.aws.tool_lambda import signing_key

    key = signing_key({"APPROVAL_SIGNING_KEY_SECRET_ID": settings.approval_secret_id}, client_factory)
    return replace(settings, approval_key=key)


@dataclass
class Dependencies:
    """What the service talks to. Tests pass in-process fakes; ``build_dependencies`` makes real ones."""

    transport_for: Callable[[str | None], Transport]
    profile: AgentCoreProfileStore | None
    pending: AgentCorePendingStore | None
    checkpointer: Any | None = None


def build_dependencies(settings: Settings, *, checkpointer: bool = False) -> Dependencies:
    """Real AWS clients. Fails fast, with the names to set, when the deployment is not configured."""
    missing = [
        name
        for name, value in (
            ("CAPSTONE_GATEWAY_URL", settings.gateway_url),
            ("CAPSTONE_MEMORY_ID", settings.memory_id),
            ("APPROVAL_SIGNING_KEY or APPROVAL_SIGNING_KEY_SECRET_ID", settings.approval_key),
        )
        if not value
    ]
    if missing:
        raise ServiceError("misconfigured", f"set these environment variables: {', '.join(missing)}")
    if not is_live():
        # Without this the stages would call the offline fake model and return scripted-looking text.
        raise ServiceError("misconfigured", "set PEL_LIVE=1 (and PEL_MODEL_ID) so model calls go to Bedrock")
    import boto3

    kv = AgentCoreKV(boto3.client("bedrock-agentcore", region_name=settings.region), settings.memory_id or "")
    saver = None
    if checkpointer:
        from langgraph_checkpoint_aws import AgentCoreMemorySaver

        saver = AgentCoreMemorySaver(settings.memory_id or "", region_name=settings.region)
    url = settings.gateway_url or ""
    return Dependencies(
        transport_for=lambda token: HttpMcpTransport(url, token),
        profile=AgentCoreProfileStore(kv),
        pending=AgentCorePendingStore(kv, settings.tenant),
        checkpointer=saver,
    )


class Engine(Protocol):
    name: str

    def submit(
        self, *, message: str, request_id: str, gateway: GatewayToolClient, deps: Dependencies
    ) -> dict: ...

    def decide(
        self,
        *,
        request_id: str,
        approved: bool,
        approver: Principal,
        gateway: GatewayToolClient,
        deps: Dependencies,
        allow_self_approval: bool,
    ) -> dict: ...


def _check_approver(pending: dict, approver: Principal, allow_self_approval: bool) -> None:
    """Refuse before anything changes: wrong role, or the requester approving their own booking.

    The pending request stays open, so the right person can still decide. The gateway client and the Lambda
    check the role again when the booking is made.
    """
    needed = pending.get("approver_role", "manager")
    if approver.role != "manager" and not (needed == "coordinator" and approver.role in APPROVER_ROLES):
        raise ServiceError("forbidden", f"this booking needs a {needed}'s approval")
    if pending.get("user_id") == approver.user_id and not allow_self_approval:
        raise ServiceError("self_approval", "a different person must approve this booking")


class StrandsEngine:
    """The stages run as ordinary Python. The pending booking is saved in AgentCore Memory."""

    name = "strands"

    def __init__(self, fake: FakeBedrockRuntime | None = None) -> None:
        self.fake = fake

    def submit(
        self, *, message: str, request_id: str, gateway: GatewayToolClient, deps: Dependencies
    ) -> dict:
        state = strands_app.run(
            message, fake=self.fake, gateway=gateway, memory=deps.profile, request_id=request_id
        )
        waiting = state.get("phase") == "awaiting_approval"
        if waiting and deps.pending is not None:
            deps.pending.save(request_id, state)
        return p.summary(state) | {"awaiting_approval": waiting}

    def decide(
        self,
        *,
        request_id: str,
        approved: bool,
        approver: Principal,
        gateway: GatewayToolClient,
        deps: Dependencies,
        allow_self_approval: bool,
    ) -> dict:
        state = deps.pending.load(request_id) if deps.pending else None
        if state is None:
            raise ServiceError("not_found", f"no booking is waiting for approval under {request_id}")
        _check_approver(state, approver, allow_self_approval)
        state = strands_app.confirm(state, gateway, approver if approved else None)
        if state.get("phase") in {"travel_booked", "rejected"} and deps.pending is not None:
            deps.pending.resolve(request_id)
        return p.summary(state) | {"awaiting_approval": state.get("phase") == "awaiting_approval"}


class LangGraphEngine:
    """The stages are graph nodes. The approval node pauses; ``AgentCoreMemorySaver`` keeps the checkpoint."""

    name = "langgraph"

    def __init__(self, fake: FakeBedrockRuntime | None = None, tenant: str = "meridian") -> None:
        self.fake = fake
        self.actor = f"{tenant}:workflow"  # checkpoints belong to the service, not to one requester

    def _graph(self, gateway: GatewayToolClient, deps: Dependencies):
        return langgraph_app.build_graph(
            langgraph_app.make_caller(self.fake), gateway, checkpointer=deps.checkpointer, memory=deps.profile
        )

    def submit(
        self, *, message: str, request_id: str, gateway: GatewayToolClient, deps: Dependencies
    ) -> dict:
        graph = self._graph(gateway, deps)
        state = langgraph_app.start(
            graph,
            message,
            thread_id=request_id,
            user_id=gateway.principal.user_id,
            request_id=request_id,
            actor_id=self.actor,
        )
        return p.summary(state) | {"awaiting_approval": "__interrupt__" in state}

    def decide(
        self,
        *,
        request_id: str,
        approved: bool,
        approver: Principal,
        gateway: GatewayToolClient,
        deps: Dependencies,
        allow_self_approval: bool,
    ) -> dict:
        graph = self._graph(gateway, deps)
        snapshot = graph.get_state(langgraph_app.thread_config(request_id, self.actor))
        if snapshot.next != ("approval",):
            raise ServiceError("not_found", f"no booking is waiting for approval under {request_id}")
        _check_approver(snapshot.values, approver, allow_self_approval)
        state = langgraph_app.resume(
            graph,
            request_id,
            approved=approved,
            approver_id=approver.user_id,
            role=approver.role,
            actor_id=self.actor,
        )
        return p.summary(state) | {"awaiting_approval": "__interrupt__" in state}


def respond(
    factory: Callable[[], CapstoneService],
    payload: Any,
    headers: Mapping[str, str] | None,
    session_id: str | None,
) -> dict[str, Any]:
    """What a Runtime entry point calls. A misconfigured deployment returns an error, not a stack trace."""
    try:
        service = factory()
    except ServiceError as exc:
        return {"error": exc.code, "detail": str(exc)}
    return service.handle(payload, headers=headers, session_id=session_id)


def new_request_id() -> str:
    """An application-made ID. A real system takes it from a ticket service or a DynamoDB counter."""
    return f"REQ-{5000 + secrets.randbelow(5000)}"


class CapstoneService:
    def __init__(self, engine: Engine, settings: Settings, deps: Dependencies) -> None:
        self.engine = engine
        self.settings = settings
        self.deps = deps

    def handle(
        self, payload: Any, *, headers: Mapping[str, str] | None, session_id: str | None = None
    ) -> dict[str, Any]:
        try:
            principal = principal_from_headers(headers, dev_identity=self.settings.dev_identity)
            body = self._body(payload)
            gateway = GatewayToolClient(
                principal,
                self.deps.transport_for(bearer_token(headers)),
                approval_key=self.settings.approval_key,
            )
            action = body["action"]
            if action == "submit":
                result = self._submit(body, principal, gateway)
            else:
                result = self._approve(body, principal, gateway)
        except AuthError as exc:
            return {"error": "unauthenticated", "detail": str(exc)}
        except ServiceError as exc:
            return {"error": exc.code, "detail": str(exc)}
        return result | {"engine": self.engine.name, "session_id": session_id}

    @staticmethod
    def _body(payload: Any) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise ServiceError("bad_request", "the payload must be a JSON object")
        action = payload.get("action", "submit")
        if action not in {"submit", "approve"}:
            raise ServiceError("bad_request", "action must be 'submit' or 'approve'")
        return {**payload, "action": action}

    def _submit(self, body: dict[str, Any], principal: Principal, gateway: GatewayToolClient) -> dict:
        message = body.get("message")
        if not isinstance(message, str) or not 0 < len(message.strip()) <= MAX_MESSAGE_CHARS:
            raise ServiceError("bad_request", f"message must be 1 to {MAX_MESSAGE_CHARS} characters")
        flags = screen_user_text(
            message, max_chars=MAX_MESSAGE_CHARS
        )  # heuristics: log them, do not trust them
        request_id = new_request_id()
        log.info(
            json.dumps(
                {"event": "submit", "request_id": request_id, "user": principal.user_id, "flags": flags}
            )
        )
        return {"request_id": request_id} | self.engine.submit(
            message=message, request_id=request_id, gateway=gateway, deps=self.deps
        )

    def _approve(self, body: dict[str, Any], principal: Principal, gateway: GatewayToolClient) -> dict:
        request_id, approved = body.get("request_id"), body.get("approved")
        if not isinstance(request_id, str) or not REQUEST_ID.fullmatch(request_id):
            raise ServiceError("bad_request", "request_id must look like REQ-1234")
        if not isinstance(approved, bool):
            raise ServiceError("bad_request", "approved must be true or false")
        if principal.role not in APPROVER_ROLES:
            raise ServiceError("forbidden", "only a coordinator or manager can decide a booking")
        log.info(
            json.dumps(
                {"event": "decide", "request_id": request_id, "user": principal.user_id, "approved": approved}
            )
        )
        try:
            result = self.engine.decide(
                request_id=request_id,
                approved=approved,
                approver=principal,
                gateway=gateway,
                deps=self.deps,
                allow_self_approval=self.settings.allow_self_approval,
            )
        except PermissionError as exc:
            raise ServiceError("forbidden", str(exc)) from exc
        return {"request_id": request_id} | result

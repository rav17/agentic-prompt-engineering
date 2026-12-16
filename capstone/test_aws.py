"""The capstone on AWS, offline: Gateway tools, AgentCore Memory, JWT identity and both frameworks.

Nothing here touches AWS. The Gateway is an in-process stand-in that runs the real Lambda handler, and
AgentCore Memory is ``FakeAgentCoreMemory`` behind a real boto3 client. The model's replies are scripted, as
in ``test_capstone.py``, so these tests prove the wiring and the controls, not model quality.
"""

import base64
import json
import os
import subprocess
import sys

import pytest

from capstone.aws import bundle, tool_schemas
from capstone.aws.gateway_client import (
    GatewayHttpError,
    GatewayToolClient,
    HttpMcpTransport,
    InProcessTransport,
    parse_response,
)
from capstone.aws.identity import AuthError, principal_from_headers, role_from_claims
from capstone.aws.memory_store import AgentCorePendingStore, AgentCoreProfileStore
from capstone.aws.offline import OfflineAws
from capstone.aws.service import (
    ServiceError,
    Settings,
    build_dependencies,
    respond,
    settings_from_env,
)
from capstone.aws.tool_lambda import approval_token, run_tool
from capstone.scripts import SCENARIOS
from tools.live import is_live
from workforce.policy import Principal
from workforce.tools import WorkforceBackend

pytestmark = [
    pytest.mark.skipif(is_live(), reason="offline test"),
    pytest.mark.filterwarnings("ignore::DeprecationWarning"),
]

CLEAN_ENV = {"SYSTEMROOT": os.environ.get("SYSTEMROOT", ""), "PATH": ""}  # nothing from this repo on the path
KEY = "test-signing-key"
MEMORY_ID = "capstone_memory-abc1234567"
WELDER = SCENARIOS["welder_houston"]["message"]
BIG_CREW = SCENARIOS["big_crew_needs_manager"]["message"]


def jwt(sub: str, groups: tuple[str, ...] = ()) -> dict[str, str]:
    """Request headers carrying an unsigned test token. Runtime would have validated a real one."""

    def part(data: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()

    token = f"{part({'alg': 'none'})}.{part({'sub': sub, 'cognito:groups': list(groups)})}.sig"
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def world():
    aws = OfflineAws().install()
    yield aws
    aws.close()


ENGINES = pytest.mark.parametrize("engine", ["strands", "langgraph"])


# --- the tool schema ------------------------------------------------------------------------------
def test_committed_tool_schema_matches_the_tools():
    assert tool_schemas.TOOLS_JSON.read_text(encoding="utf-8") == tool_schemas.render()


def test_tool_schema_uses_only_what_the_gateway_accepts():
    allowed_keys = {"type", "description", "properties", "required", "items"}

    def check(node):
        assert set(node) <= allowed_keys, set(node) - allowed_keys
        for child in node.get("properties", {}).values():
            check(child)
        if "items" in node:
            check(node["items"])

    tools = tool_schemas.gateway_tools()
    assert [t["name"] for t in tools][-1] == "book_travel" or "book_travel" in [t["name"] for t in tools]
    for tool in tools:
        assert tool["description"] and tool["inputSchema"]["type"] == "object"
        check(tool["inputSchema"])


def test_only_the_booking_tool_accepts_an_approval_token():
    by_name = {t["name"]: t for t in tool_schemas.gateway_tools()}
    assert "approval_token" in by_name["book_travel"]["inputSchema"]["properties"]
    assert "approval_token" not in by_name["check_availability"]["inputSchema"]["properties"]
    assert "approval_token" not in by_name["book_travel"]["inputSchema"]["required"]


# --- the Lambda tool ------------------------------------------------------------------------------
def test_lambda_rejects_unknown_tools_and_bad_arguments():
    backend = WorkforceBackend()
    assert run_tool("drop_tables", {}, backend, KEY).code == "not_allowed"
    bad = run_tool("search_flights", {"origin": "Pune", "destination": "Houston", "extra": 1}, backend, KEY)
    assert bad.code == "invalid_args" and "extra" in bad.error


def test_lambda_refuses_a_booking_without_a_valid_token():
    backend = WorkforceBackend()
    args = {"employee_ids": ["E100"], "flight_id": "FL-PNQ-HOU-1", "hotel_id": "HT-HOU-2", "nights": 4}
    assert run_tool("book_travel", args, backend, KEY).code == "needs_approval"
    forged = {**args, "approval_token": "0" * 32}
    assert run_tool("book_travel", forged, backend, KEY).code == "needs_approval"
    assert run_tool("book_travel", args, backend, None).code == "misconfigured"  # fails closed
    assert backend.bookings == []


def test_lambda_token_is_bound_to_the_exact_arguments_and_a_high_enough_role():
    backend = WorkforceBackend()
    args = {"employee_ids": ["E100"], "flight_id": "FL-PNQ-HOU-1", "hotel_id": "HT-HOU-2", "nights": 4}
    token = approval_token(KEY, "book_travel", args, "coordinator")
    assert run_tool("book_travel", {**args, "approval_token": token}, backend, KEY).ok
    other = {**args, "nights": 5}  # a different booking: the same token must not work
    assert run_tool("book_travel", {**other, "approval_token": token}, backend, KEY).code == "needs_approval"
    big = {**args, "employee_ids": ["E100", "E101"]}  # over the spend threshold: needs a manager
    coordinator_token = approval_token(KEY, "book_travel", big, "coordinator")
    assert (
        run_tool("book_travel", {**big, "approval_token": coordinator_token}, backend, KEY).code
        == "needs_approval"
    )
    manager_token = approval_token(KEY, "book_travel", big, "manager")
    assert run_tool("book_travel", {**big, "approval_token": manager_token}, backend, KEY).ok


# --- the gateway client ---------------------------------------------------------------------------
def _client(role="coordinator", policy=None, **kwargs):
    backend = WorkforceBackend()
    transport = InProcessTransport(
        handler=lambda event, ctx: json.loads(
            run_tool(
                ctx.client_context.custom["bedrockAgentCoreToolName"].split("___", 1)[1], event, backend, KEY
            ).to_text()
        ),
        policy=policy,
    )
    return GatewayToolClient(Principal("u1", role), transport, approval_key=KEY, **kwargs), transport, backend


def test_calls_go_out_as_mcp_tools_call_with_the_target_prefix():
    gateway, transport, _ = _client()
    result = gateway.call("search_hotels", {"city": "Houston"})
    assert result.ok and result.data["hotels"][0]["id"]
    request = transport.seen[0]
    assert request["method"] == "tools/call"
    assert request["params"]["name"] == "workforce___search_hotels"


def test_a_policy_denial_becomes_a_steering_not_allowed_result():
    gateway, _, _ = _client(policy=lambda tool, args: tool != "search_hotels")
    result = gateway.call("search_hotels", {"city": "Houston"})
    assert not result.ok and result.code == "not_allowed" and "person" in result.error


def test_a_viewer_cannot_even_try_a_booking_and_repeats_are_refused():
    gateway, transport, _ = _client(role="viewer")
    assert gateway.call("book_travel", {}).code == "not_allowed"
    assert transport.seen == []  # refused locally, nothing was sent
    gateway, _, _ = _client()
    assert gateway.call("search_hotels", {"city": "Houston"}).ok
    assert gateway.call("search_hotels", {"city": "Houston"}).code == "duplicate_call"


def test_the_call_cap_stops_a_runaway_loop():
    gateway, _, _ = _client(max_calls=2)
    gateway.call("search_hotels", {"city": "Houston"})
    gateway.call("search_flights", {"origin": "Pune", "destination": "Houston"})
    assert gateway.call("search_policy", {"query": "travel limits"}).code == "call_limit"


def test_approval_is_signed_for_the_exact_booking_and_needs_the_right_role():
    gateway, _, backend = _client()
    args = {"employee_ids": ["E100"], "flight_id": "FL-PNQ-HOU-1", "hotel_id": "HT-HOU-2", "nights": 4}
    assert gateway.call("book_travel", args).code == "needs_approval"
    with pytest.raises(PermissionError):
        gateway.approve("book_travel", args, Principal("v", "viewer"))
    gateway.approve("book_travel", args, Principal("lead-1", "coordinator"))
    assert gateway.call("book_travel", args).ok
    assert len(backend.bookings) == 1


def test_http_status_codes_map_to_steering_codes():
    def failing(status):
        def transport(request):
            raise GatewayHttpError(status, "x")

        return GatewayToolClient(Principal("u", "coordinator"), transport, approval_key=KEY)

    assert failing(400).call("search_hotels", {"city": "a"}).code == "invalid_args"
    assert failing(401).call("search_hotels", {"city": "b"}).code == "unauthenticated"
    assert failing(403).call("search_hotels", {"city": "c"}).code == "not_allowed"
    assert failing(500).call("search_hotels", {"city": "d"}).code == "gateway_error"


def test_parse_response_handles_errors_and_odd_content():
    assert parse_response({"error": {"message": "boom"}}).code == "gateway_error"
    assert (
        parse_response({"result": {"content": [{"type": "text", "text": "not json"}]}}).code
        == "gateway_error"
    )
    ok = parse_response({"result": {"content": [{"type": "text", "text": '{"ok":true,"n":1}'}]}})
    assert ok.ok and ok.data == {"n": 1}


def test_the_real_transport_insists_on_https():
    with pytest.raises(ValueError):
        HttpMcpTransport("http://gw.example/mcp", "token")
    assert HttpMcpTransport("https://gw.example", "t").url.endswith("/mcp")


def test_the_transport_switches_to_a_protocol_version_the_gateway_supports(monkeypatch):
    from capstone.aws import gateway_client as gc

    seen = []
    refusal = json.dumps(
        {"jsonrpc": "2.0", "id": "1", "error": {"code": -32600, "data": {"supported": ["2025-03-26"]}}}
    )

    def post(self, request):
        seen.append(self.version)
        if self.version != "2025-03-26":
            raise GatewayHttpError(400, refusal)
        return {"jsonrpc": "2.0", "id": request["id"], "result": {"tools": []}}

    monkeypatch.setattr(gc.HttpMcpTransport, "_post", post)
    transport = HttpMcpTransport("https://gw.example", "t", version="2099-01-01")
    assert transport({"jsonrpc": "2.0", "id": "1", "method": "tools/list"})["result"] == {"tools": []}
    assert seen == ["2099-01-01", "2025-03-26"] and transport.version == "2025-03-26"
    transport({"jsonrpc": "2.0", "id": "2", "method": "tools/list"})
    assert seen[-1] == "2025-03-26"  # no second negotiation
    with pytest.raises(GatewayHttpError):  # a 400 without a version list is not retried
        monkeypatch.setattr(
            gc.HttpMcpTransport, "_post", lambda self, r: (_ for _ in ()).throw(GatewayHttpError(400, "x"))
        )
        transport({"jsonrpc": "2.0", "id": "3", "method": "tools/list"})


# --- AgentCore Memory -----------------------------------------------------------------------------
def test_profile_facts_round_trip_and_are_not_rewritten_when_unchanged(world):
    store = AgentCoreProfileStore(world.kv)
    assert store.get("meridian", "u1") == {}
    store.put("meridian", "u1", {"origin_city": "Pune"})
    store.put("meridian", "u1", {"origin_city": "Pune"})  # unchanged: no second event
    assert world.memory.meter.events_created == 1
    store.put("meridian", "u1", {"origin_city": "Chennai"})
    assert store.get("meridian", "u1") == {"origin_city": "Chennai"}  # newest wins
    assert store.get("meridian", "u2") == {}  # another user's facts never leak


def test_state_events_are_written_with_extraction_skipped(world):
    world.kv.put("meridian:u1", "profile", {"origin_city": "Pune"})
    assert world.memory._events[0]["_extraction_mode"] == "SKIP"


def test_pending_bookings_save_load_and_resolve_without_raw_message_text(world):
    pending = AgentCorePendingStore(world.kv)
    assert pending.load("REQ-5001") is None
    pending.save("REQ-5001", {"phase": "awaiting_approval", "message": "private text", "user_id": "u1"})
    state = pending.load("REQ-5001")
    assert state == {"phase": "awaiting_approval", "user_id": "u1"}
    pending.resolve("REQ-5001")
    assert pending.load("REQ-5001") is None


def test_memory_ids_must_match_the_service_patterns(world):
    with pytest.raises(ValueError):
        world.kv.put("bad actor!", "profile", {})
    with pytest.raises(ValueError):
        world.kv.put("meridian:u1", "bad:session", {})


# --- identity and configuration -------------------------------------------------------------------
def test_identity_comes_from_the_forwarded_token_and_defaults_to_least_privilege():
    assert principal_from_headers(jwt("u1", ("manager",))) == Principal("u1", "manager")
    assert principal_from_headers(jwt("u2")) == Principal("u2", "viewer")
    assert role_from_claims({"role": "coordinator", "cognito:groups": ["viewer"]}) == "coordinator"
    assert role_from_claims({"role": "root"}) == "viewer"  # an unknown role earns nothing
    with pytest.raises(AuthError):
        principal_from_headers({})
    with pytest.raises(AuthError):
        principal_from_headers({"Authorization": "Bearer not-a-jwt"})
    assert principal_from_headers({}, dev_identity=True).user_id == "dev-user"


def test_settings_read_the_names_the_agentcore_cli_injects():
    env = {
        "AGENTCORE_GATEWAY_WORKFORCE_GATEWAY_URL": "https://gw.example/mcp",
        "MEMORY_WORKFORCEMEMORY_ID": MEMORY_ID,
        "APPROVAL_SIGNING_KEY": KEY,
        "AWS_REGION": "eu-west-1",
    }
    settings = settings_from_env(env)
    assert (settings.gateway_url, settings.memory_id, settings.region) == (
        "https://gw.example/mcp",
        MEMORY_ID,
        "eu-west-1",
    )
    assert (
        settings_from_env({**env, "CAPSTONE_MEMORY_ID": "other-abcdefghij"}).memory_id == "other-abcdefghij"
    )
    assert not settings.dev_identity and not settings.allow_self_approval


def test_a_deployment_that_is_not_configured_answers_with_an_error():
    with pytest.raises(ServiceError, match="CAPSTONE_GATEWAY_URL"):
        build_dependencies(settings_from_env({}))
    configured = settings_from_env(
        {
            "CAPSTONE_GATEWAY_URL": "https://g.example",
            "CAPSTONE_MEMORY_ID": MEMORY_ID,
            "APPROVAL_SIGNING_KEY": KEY,
        }
    )
    with pytest.raises(ServiceError, match="PEL_LIVE"):  # offline: refuse to answer with the fake model
        build_dependencies(configured)

    def broken():
        raise ServiceError("misconfigured", "set something")

    assert respond(broken, {}, {}, "s")["error"] == "misconfigured"


# --- the service, end to end, on both frameworks --------------------------------------------------
@ENGINES
def test_submit_pauses_for_approval_and_a_second_person_books_it(world, engine):
    service = world.service(engine, "welder_houston")
    submitted = service.handle(
        {"message": WELDER}, headers=jwt("requester-1", ("coordinator",)), session_id="s1"
    )
    assert submitted["awaiting_approval"] and submitted["engine"] == engine
    assert submitted["pending_booking"]["flight_id"] == "FL-PNQ-HOU-1"
    assert world.backend.bookings == []  # the Lambda refused: no approval yet
    request_id = submitted["request_id"]

    # A later call, from another person and a fresh service object (a new Runtime session).
    later = world.service(engine, "welder_houston")
    later.engine.fake = service.engine.fake  # keep the scripted replies that remain
    decided = later.handle(
        {"action": "approve", "request_id": request_id, "approved": True},
        headers=jwt("lead-1", ("coordinator",)),
        session_id="s2",
    )
    assert decided["phase"] == "travel_booked", decided
    assert len(world.backend.bookings) == 1
    assert world.backend.bookings[0]["employee_ids"] == submitted["pending_booking"]["employee_ids"]


@ENGINES
def test_the_requester_cannot_approve_their_own_booking_unless_allowed(world, engine):
    service = world.service(engine, "welder_houston")
    request_id = service.handle({"message": WELDER}, headers=jwt("u1", ("coordinator",)))["request_id"]
    decide = {"action": "approve", "request_id": request_id, "approved": True}
    assert service.handle(decide, headers=jwt("u1", ("coordinator",)))["error"] == "self_approval"
    assert world.backend.bookings == []
    service.settings = Settings(**{**service.settings.__dict__, "allow_self_approval": True})
    assert service.handle(decide, headers=jwt("u1", ("coordinator",)))["phase"] == "travel_booked"


@ENGINES
def test_a_viewer_cannot_decide_and_a_missing_request_is_reported(world, engine):
    service = world.service(engine, "welder_houston")
    request_id = service.handle({"message": WELDER}, headers=jwt("u1", ("coordinator",)))["request_id"]
    decide = {"action": "approve", "request_id": request_id, "approved": True}
    assert service.handle(decide, headers=jwt("v1", ("viewer",)))["error"] == "forbidden"
    missing = {"action": "approve", "request_id": "REQ-9999", "approved": True}
    assert service.handle(missing, headers=jwt("lead-1", ("coordinator",)))["error"] == "not_found"


@ENGINES
def test_a_rejection_books_nothing(world, engine):
    service = world.service(engine, "welder_houston")
    request_id = service.handle({"message": WELDER}, headers=jwt("u1", ("coordinator",)))["request_id"]
    rejected = service.handle(
        {"action": "approve", "request_id": request_id, "approved": False},
        headers=jwt("lead-1", ("coordinator",)),
    )
    assert rejected["phase"] == "rejected" and world.backend.bookings == []


@ENGINES
def test_a_big_crew_needs_a_manager(world, engine):
    service = world.service(engine, "big_crew_needs_manager")
    submitted = service.handle({"message": BIG_CREW}, headers=jwt("u1", ("coordinator",)))
    assert submitted["approver_role"] == "manager"
    request_id = submitted["request_id"]
    decide = {"action": "approve", "request_id": request_id, "approved": True}
    denied = service.handle(decide, headers=jwt("lead-1", ("coordinator",)))
    assert denied["error"] == "forbidden" and "manager" in denied["detail"] and world.backend.bookings == []
    booked = service.handle(decide, headers=jwt("boss-1", ("manager",)))
    assert booked["phase"] == "travel_booked" and len(world.backend.bookings) == 1


@ENGINES
def test_a_shortfall_escalates_through_the_gateway_and_never_books(world, engine):
    service = world.service(engine, "shortfall")
    result = service.handle(
        {"message": SCENARIOS["shortfall"]["message"]}, headers=jwt("u1", ("coordinator",))
    )
    assert result["phase"] == "escalated" and not result["awaiting_approval"]
    assert len(world.backend.escalations) == 1 and world.backend.bookings == []


@ENGINES
def test_a_returning_requester_is_remembered_in_agentcore_memory(world, engine):
    first = world.service(engine, "welder_houston")
    assert first.handle({"message": WELDER}, headers=jwt("u1", ("coordinator",)))["awaiting_approval"]
    second = world.service(engine, "returning_requester")
    result = second.handle(
        {"message": SCENARIOS["returning_requester"]["message"]}, headers=jwt("u1", ("coordinator",))
    )
    assert result["recalled"] == {"origin_city": "Pune"}
    other = world.service(engine, "returning_requester")  # a different user gets nothing from u1's profile
    assert (
        other.handle(
            {"message": SCENARIOS["returning_requester"]["message"]}, headers=jwt("u2", ("coordinator",))
        )["phase"]
        == "needs_info"
    )


@ENGINES
def test_bad_requests_are_refused_at_the_boundary(world, engine):
    service = world.service(engine, "welder_houston")
    anonymous = service.handle({"message": WELDER}, headers={})
    assert anonymous["error"] == "unauthenticated"
    headers = jwt("u1", ("coordinator",))
    assert service.handle("just text", headers=headers)["error"] == "bad_request"
    assert service.handle({"action": "delete"}, headers=headers)["error"] == "bad_request"
    assert service.handle({"message": "x" * 2001}, headers=headers)["error"] == "bad_request"
    assert (
        service.handle({"action": "approve", "request_id": "nope", "approved": True}, headers=headers)[
            "error"
        ]
        == "bad_request"
    )
    assert (
        service.handle({"action": "approve", "request_id": "REQ-1234", "approved": "yes"}, headers=headers)[
            "error"
        ]
        == "bad_request"
    )
    assert world.backend.bookings == [] and world.memory.meter.events_created == 0


def test_a_policy_that_denies_booking_stops_the_flow_even_with_a_valid_approval():
    # Policy lets the agent ask to book (it gets needs_approval) but denies the approved booking call.
    world = OfflineAws(policy=lambda tool, args: not (tool == "book_travel" and "approval_token" in args))
    world.install()
    try:
        service = world.service("strands", "welder_houston")
        request_id = service.handle({"message": WELDER}, headers=jwt("u1", ("coordinator",)))["request_id"]
        result = service.handle(
            {"action": "approve", "request_id": request_id, "approved": True},
            headers=jwt("lead-1", ("coordinator",)),
        )
        assert result["phase"] == "booking_error" and world.backend.bookings == []
    finally:
        world.close()


@ENGINES
def test_a_viewer_can_ask_for_status_but_a_mobilization_never_reaches_the_gateway(world, engine):
    viewer = jwt("v1", ("viewer",))
    mobilization = world.service(engine, "welder_houston").handle({"message": WELDER}, headers=viewer)
    assert mobilization["phase"] == "escalated" and "not available" in mobilization["escalation_reason"]
    assert world.transport.seen == [] and world.backend.escalations == []
    status = world.service(engine, "status").handle(
        {"message": SCENARIOS["status"]["message"]}, headers=viewer
    )
    assert status["phase"] == "status_reported"


# --- bundles --------------------------------------------------------------------------------------
@pytest.mark.parametrize("framework", ["strands", "langgraph"])
def test_an_agent_bundle_imports_with_nothing_else_on_the_path(tmp_path, framework):
    folder = bundle.build_agent(framework, tmp_path / framework)
    assert (folder / "main.py").is_file() and "bedrock-agentcore" in (folder / "pyproject.toml").read_text()
    assert not list(folder.rglob("test_*.py")) and not list(folder.rglob("README.md"))
    code = f"import main, capstone.aws.{framework}_runtime as r; assert r.app is main.app; print('ok')"
    run = subprocess.run(
        [sys.executable, "-c", code], cwd=folder, capture_output=True, text=True, env=CLEAN_ENV, timeout=120
    )
    assert run.returncode == 0 and "ok" in run.stdout, run.stderr[-800:]


def test_the_lambda_bundle_runs_the_handler_on_its_own(tmp_path):
    folder = bundle.build_lambda(tmp_path / "fn")
    code = (
        "import handler\n"
        "from types import SimpleNamespace as N\n"
        "ctx = N(client_context=N(custom={'bedrockAgentCoreToolName': 'workforce___search_hotels'}))\n"
        "print(handler.lambda_handler({'city': 'Houston'}, ctx)['ok'])\n"
    )
    run = subprocess.run(
        [sys.executable, "-c", code], cwd=folder, capture_output=True, text=True, env=CLEAN_ENV, timeout=60
    )
    assert run.returncode == 0 and run.stdout.strip() == "True", run.stderr[-800:]
    assert not (folder / "tools").exists()  # the Lambda needs no agent code


def test_the_signing_key_can_come_from_secrets_manager_and_is_fetched_once():
    from capstone.aws import tool_lambda
    from capstone.aws.service import resolve_secrets

    class Secrets:
        calls = 0

        def get_secret_value(self, SecretId):  # noqa: N803
            Secrets.calls += 1
            return {"SecretString": "from-secret"}

    tool_lambda._SECRET_CACHE.clear()
    env = {"APPROVAL_SIGNING_KEY_SECRET_ID": "capstone/approval"}
    assert tool_lambda.signing_key(env, Secrets) == "from-secret"
    assert tool_lambda.signing_key(env, Secrets) == "from-secret" and Secrets.calls == 1
    assert tool_lambda.signing_key({"APPROVAL_SIGNING_KEY": "plain", **env}) == "plain"
    assert tool_lambda.signing_key({}) is None  # no key: the Lambda fails closed for bookings
    assert resolve_secrets(settings_from_env(env), Secrets).approval_key == "from-secret"

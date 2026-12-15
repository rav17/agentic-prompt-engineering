"""The live spending guard, tested offline with botocore Stubber (no AWS calls)."""

import boto3
import pytest
from botocore.stub import Stubber

from tools.live_budget import BudgetExceeded, LiveMeter

USAGE = {"inputTokens": 1000, "outputTokens": 100, "totalTokens": 1100}
REPLY = {
    "output": {"message": {"role": "assistant", "content": [{"text": "ok"}]}},
    "stopReason": "end_turn",
    "usage": USAGE,
    "metrics": {"latencyMs": 1},
}


def _client(meter: LiveMeter):
    session = boto3.Session(aws_access_key_id="x", aws_secret_access_key="y", region_name="us-east-1")
    meter.install(session)  # before creating clients: clients copy the session's handlers
    return session.client("bedrock-runtime")


def _converse(client, model="amazon.nova-pro-v1:0"):
    return client.converse(modelId=model, messages=[{"role": "user", "content": [{"text": "hi"}]}])


def test_usage_and_cost_are_recorded_per_call():
    meter = LiveMeter()
    client = _client(meter)
    with Stubber(client) as stub:
        stub.add_response("converse", REPLY)
        _converse(client)
    assert meter.calls[0]["model"] == "amazon.nova-pro-v1:0"
    assert meter.usage_for()["inputTokens"] == 1000 and meter.spent_usd > 0


def _unreachable_client(meter: LiveMeter):
    """No Stubber: if the guard failed, the call would hit a closed local port, never AWS."""
    session = boto3.Session(aws_access_key_id="x", aws_secret_access_key="y", region_name="us-east-1")
    meter.install(session)
    return session.client("bedrock-runtime", endpoint_url="http://127.0.0.1:9")


def test_call_limit_stops_the_next_call_before_it_is_sent():
    meter = LiveMeter(max_calls=1)
    meter.record("Converse", "amazon.nova-pro-v1:0", USAGE)
    with pytest.raises(BudgetExceeded, match="call limit"):
        _converse(_unreachable_client(meter))
    assert len(meter.calls) == 1


def test_spend_limit_stops_further_calls():
    meter = LiveMeter(cap_usd=1e-9)
    meter.record("Converse", "amazon.nova-pro-v1:0", USAGE)
    with pytest.raises(BudgetExceeded, match="spend limit"):
        _converse(_unreachable_client(meter))


def test_streaming_calls_are_refused_because_they_cannot_be_metered():
    meter = LiveMeter()
    client = _client(meter)
    with pytest.raises(BudgetExceeded, match="not metered"):
        client.converse_stream(modelId="m", messages=[{"role": "user", "content": [{"text": "hi"}]}])


def test_failed_calls_are_not_recorded_as_spend():
    meter = LiveMeter()
    client = _client(meter)
    with Stubber(client) as stub:
        stub.add_client_error("converse", "AccessDeniedException", "no agreement")
        with pytest.raises(Exception, match="AccessDenied"):
            _converse(client)
    assert meter.calls == []


def test_runtime_refuses_a_live_session_when_not_live(monkeypatch):
    from workforce import runtime

    monkeypatch.delenv("PEL_LIVE", raising=False)
    with pytest.raises(RuntimeError, match="PEL_LIVE=1"):
        runtime.live_session()


# --- Per-call services and the shared live session ---------------------------------------------------------

RETRIEVE_REPLY = {"retrievalResults": [{"content": {"text": "rule"}, "score": 0.9}]}


def _session(meter: LiveMeter):
    session = boto3.Session(aws_access_key_id="x", aws_secret_access_key="y", region_name="us-east-1")
    return meter.install(session)


def test_knowledge_base_calls_count_toward_the_call_limit_at_zero_cost():
    meter = LiveMeter(max_calls=1)
    client = _session(meter).client("bedrock-agent-runtime")
    with Stubber(client) as stub:
        stub.add_response("retrieve", RETRIEVE_REPLY)
        client.retrieve(knowledgeBaseId="KB12345678", retrievalQuery={"text": "hotel"})
    assert meter.calls == [
        {"operation": "Retrieve", "model": "bedrock-agent-runtime", "usage": {}, "cost_usd": 0.0}
    ]
    unreachable = _session(meter).client("bedrock-agent-runtime", endpoint_url="http://127.0.0.1:9")
    with pytest.raises(BudgetExceeded, match="call limit"):
        unreachable.retrieve(knowledgeBaseId="KB12345678", retrievalQuery={"text": "flight"})


def test_agentcore_calls_count_toward_the_call_limit():
    meter = LiveMeter(max_calls=0)
    client = _session(meter).client("bedrock-agentcore", endpoint_url="http://127.0.0.1:9")
    with pytest.raises(BudgetExceeded, match="call limit"):
        client.list_events(memoryId="mem-1234567890", sessionId="s1", actorId="a1")


@pytest.fixture
def live_env(monkeypatch):
    """PEL_LIVE=1 with dummy credentials and a fresh meter. Calls are answered locally, never by AWS."""
    from tools import live_budget

    for name in ("AWS_PROFILE", "AWS_SESSION_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PEL_LIVE", "1")
    monkeypatch.setenv("PEL_MODEL_ID", "amazon.nova-pro-v1:0")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "x")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "y")
    monkeypatch.setenv("PEL_LIVE_MAX_CALLS", "50")
    live_budget.reset_live_state()
    yield live_budget
    live_budget.reset_live_state()


def _answer_locally(session, operation="Converse", parsed=REPLY):
    """Short-circuit the HTTP call (as Stubber does) on every client made from ``session`` afterwards."""
    import copy

    from botocore.awsrequest import AWSResponse

    def handler(**_):  # a fresh copy each time: callers may modify the parsed response
        return AWSResponse("https://local", 200, {}, None), copy.deepcopy(parsed)

    session.events.register(f"before-call.bedrock-runtime.{operation}", handler)


def test_every_live_entry_point_shares_one_meter(live_env):
    from examples.m05_framework_memory import kb_retriever
    from examples.m09_evaluation import agentcore_eval
    from tools import live
    from workforce import runtime

    assert runtime.live_session() is live_env.live_session() and runtime.live_meter() is live_env.live_meter()
    raw = live.bedrock_runtime()
    with Stubber(raw) as stub:
        stub.add_response("converse", REPLY)
        _converse(raw)
    kb = kb_retriever.live_client()
    with Stubber(kb) as stub:
        stub.add_response("retrieve", RETRIEVE_REPLY)
        kb.retrieve(knowledgeBaseId="KB12345678", retrievalQuery={"text": "hotel"})
    assert agentcore_eval.live_client().meta.service_model.service_name == "bedrock-agentcore"
    assert [c["operation"] for c in live_env.live_meter().calls] == ["Converse", "Retrieve"]


@pytest.mark.parametrize("module", ["strands_agent", "langgraph_agent"])
def test_prompt_caching_agents_are_metered_in_live_mode(live_env, module):
    import importlib

    from examples.m07_bedrock_prompt_caching.common import QUESTIONS

    _answer_locally(live_env.live_session())
    agent = importlib.import_module(f"examples.m07_bedrock_prompt_caching.{module}")
    result = agent.run()
    assert result["mode"] == "live"
    assert result["usage"]["calls"] == len(QUESTIONS) and result["usage"]["spent_usd"] > 0
    assert {c["operation"] for c in live_env.live_meter().calls} == {"Converse"}


def test_eval_runner_live_client_is_metered(live_env, tmp_path, capsys):
    from evals import run_evals

    _answer_locally(live_env.live_session())
    prompt = tmp_path / "variant.md"
    prompt.write_text("Return only JSON.", encoding="utf-8")
    run_evals.main([str(prompt), "--live", "--format", "json"])
    assert live_env.live_meter().calls and all(
        c["operation"] == "Converse" for c in live_env.live_meter().calls
    )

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

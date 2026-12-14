import pytest

from examples.m03_router.router import FALLBACK, ROUTES, ScriptedClassifier, route_message


def decide(reply: str, threshold: float = 0.75):
    return route_message("any message", ScriptedClassifier([reply]), threshold)


def test_confident_known_label_is_routed_with_its_tools():
    decision = decide('{"label": "delivery", "confidence": 0.94}')

    assert decision.route == "delivery"
    assert decision.reason == "ok"
    assert decision.allowed_tools == ("lookup_order", "carrier_status")


def test_low_confidence_goes_to_the_fallback_and_keeps_the_label_for_review():
    decision = decide('{"label": "billing", "confidence": 0.55}')

    assert decision.route == FALLBACK
    assert decision.reason == "low_confidence"
    assert decision.label == "billing"
    assert decision.allowed_tools == ()


def test_confidence_equal_to_the_threshold_is_accepted():
    assert decide('{"label": "billing", "confidence": 0.75}').route == "billing"


def test_label_outside_the_allowlist_is_not_routed_even_with_high_confidence():
    decision = decide('{"label": "payment", "confidence": 0.99}')

    assert decision.route == FALLBACK
    assert decision.reason == "unknown_label"


@pytest.mark.parametrize(
    "reply",
    [
        "billing",
        "{not json",
        '{"label": "billing"}',
        '{"label": "billing", "confidence": "high"}',
        '{"label": "billing", "confidence": 1.7}',
        "null",
    ],
)
def test_malformed_classifier_output_falls_back(reply):
    decision = decide(reply)

    assert decision.route == FALLBACK
    assert decision.reason == "invalid_output"


def test_the_classifier_cannot_pick_the_fallback_label_directly():
    decision = decide('{"label": "clarify", "confidence": 0.99}')

    assert decision.reason == "unknown_label"


def test_no_route_exposes_a_payment_tool():
    tools = {tool for route_tools in ROUTES.values() for tool in route_tools}

    assert not {t for t in tools if "pay" in t or "refund" in t or "transfer" in t}

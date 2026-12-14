"""fetch_prices against a tiny Price List fixture with the real file layout."""

import json

import pytest
import yaml

from tools import fetch_prices
from tools.fetch_prices import AGENTCORE, BEDROCK, FOUNDATION_MODELS, build_pricing


def offer(rows):
    products, terms = {}, {}
    for i, (attrs, unit, usd) in enumerate(rows):
        sku = f"SKU{i}"
        products[sku] = {"attributes": {"regionCode": "us-east-1", **attrs}}
        terms[sku] = {
            f"{sku}.T": {"priceDimensions": {f"{sku}.T.D": {"unit": unit, "pricePerUnit": {"USD": usd}}}}
        }
    return {"publicationDate": "2026-12-12T00:00:00Z", "products": products, "terms": {"OnDemand": terms}}


def claude_rows(name, input_price):
    svc = f"{name} (Amazon Bedrock Edition)"
    return [
        (
            {"servicename": svc, "usagetype": "USE1-MP:USE1_input_tokens_global_standard-Units"},
            "1M tokens",
            str(input_price),
        ),
        (
            {"servicename": svc, "usagetype": "USE1-MP:USE1_input_tokens_standard-Units"},
            "1M tokens",
            str(input_price * 1.1),
        ),
        (
            {
                "servicename": svc,
                "usagetype": "USE1-MP:USE1_cache_write_tokens_1h_long_ctx_global_standard-Units",
            },
            "1M tokens",
            "9",
        ),
    ]


def fixture_offers(drop_agentcore_rate=False):
    fm_rows = (
        claude_rows("Claude Sonnet 5.5", 2.0)
        + claude_rows("Claude Haiku 5.5", 0.1)
        + claude_rows("Claude Opus 5.5", 4.0)
    )
    fm_rows.append(
        (
            {
                "servicename": "Claude Sonnet 5.5 (Amazon Bedrock Edition)",
                "usagetype": "USE1-MP:USE1_input_tokens_global_standard-Units",
                "regionCode": "eu-west-1",
            },
            "1M tokens",
            "999",
        )
    )
    nova_rows = []
    for code in ("NovaMicro", "NovaLite", "NovaPro", "Nova2.0Lite"):
        nova_rows += [
            ({"usagetype": f"USE1-{code}-input-tokens"}, "1K tokens", "0.00006"),
            ({"usagetype": f"USE1-{code}-input-tokens-batch"}, "1K tokens", "0.00003"),
            (
                {"usagetype": f"USE1-{code}-cache-read-input-token-count-cross-region-global"},
                "1K tokens",
                "0.000015",
            ),
        ]
    ac_rows = [
        ({"usagetype": f"USE1-{u}"}, "x", "0.5")
        for group in fetch_prices.AGENTCORE_RATES.values()
        for v in group.values()
        for u in (v.values() if isinstance(v, dict) else [v])
    ]
    if drop_agentcore_rate:
        ac_rows = ac_rows[1:]
    return {FOUNDATION_MODELS: offer(fm_rows), BEDROCK: offer(nova_rows), AGENTCORE: offer(ac_rows)}


def test_build_pricing_extracts_tiers_and_normalizes_units():
    pricing = build_pricing(fixture_offers(), "us-east-1", "2026-12-12")
    sonnet = pricing["models"]["claude-sonnet-5-5"]
    assert sonnet["global"]["input"] == 2.0  # eu-west-1 row ignored
    assert sonnet["standard"]["input"] == pytest.approx(2.2)
    assert sonnet["global_long_ctx"]["cache_write_1h"] == 9.0
    lite = pricing["models"]["nova-lite"]
    assert lite["standard"] == {"input": pytest.approx(0.06)}  # batch row excluded; 1K -> 1M tokens
    assert lite["global"] == {"cache_read": pytest.approx(0.015)}
    assert pricing["agentcore"]["runtime"]["consumption_v2_arm"] == {"vcpu_hour": 0.5, "gb_hour": 0.5}
    assert pricing["sources"][AGENTCORE]["publication_date"] == "2026-12-12T00:00:00Z"
    assert pricing["retrieved_on"] == "2026-12-12"


def test_missing_rate_fails_loudly():
    with pytest.raises(LookupError):
        build_pricing(fixture_offers(drop_agentcore_rate=True), "us-east-1", "2026-12-12")


def test_cli_offline_dir(tmp_path):
    for name, data in fixture_offers().items():
        (tmp_path / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
    out = tmp_path / "pricing.yaml"
    assert (
        fetch_prices.main(["--offline-dir", str(tmp_path), "--out", str(out), "--retrieved-on", "2026-12-12"])
        == 0
    )
    assert yaml.safe_load(out.read_text(encoding="utf-8"))["models"]["nova-micro"]["standard"]["input"] > 0


def test_committed_pricing_yaml_has_provenance():
    pricing = yaml.safe_load(fetch_prices.DEFAULT_OUT.read_text(encoding="utf-8"))
    assert pricing["retrieved_on"]
    assert all(
        s["source_url"].startswith("https://pricing.us-east-1.amazonaws.com/") and s["publication_date"]
        for s in pricing["sources"].values()
    )
    assert set(fetch_prices.MODELS) <= set(pricing["models"])

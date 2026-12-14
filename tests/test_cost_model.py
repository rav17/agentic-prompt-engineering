"""Cost model checks, including the worked examples on https://aws.amazon.com/bedrock/agentcore/pricing/."""

import pytest

from tools.cost_model import (
    bedrock_cost,
    gateway_cost,
    main,
    memory_ltm_cost,
    memory_stm_cost,
    model_rates,
    runtime_cost,
)

PRICING = {
    "models": {
        "claude-sonnet-5-5": {
            "global": {
                "input": 2.0,
                "output": 10.0,
                "cache_read": 0.1,
                "cache_write": 2.5,
                "cache_write_1h": 4.0,
            },
            "standard": {"input": 2.2, "output": 11.0, "cache_read": 0.11, "cache_write": 2.75},
        },
        "nova-lite": {"standard": {"input": 0.06, "output": 0.24, "cache_read": 0.015, "cache_write": 0.0}},
        "nova-2-lite": {"standard": {"input": 0.33, "output": 2.75}},
    },
    "agentcore": {
        "runtime": {"consumption_v2_arm": {"vcpu_hour": 0.1276, "gb_hour": 0.0169}},
        "memory": {
            "stm_ingest_per_gb": 1.0,
            "stm_read_per_gb": 0.2,
            "stm_storage_per_gb_month": 0.1,
            "ltm_storage_builtin_per_record_month": 0.00075,
            "ltm_storage_override_per_record_month": 0.00025,
            "ltm_retrieval_per_request": 0.0005,
        },
        "gateway": {
            "api_invocation": 0.000005,
            "search_api_invocation": 0.000025,
            "tool_index_month": 0.0002,
        },
    },
}


def test_memory_matches_pricing_page_example():
    # 100,000 events x 3 KB (billed 12 KB), each read once, 30-day TTL; 10,000 LTM records; 20,000 retrievals.
    stm = memory_stm_cost(events=100_000, avg_event_bytes=3_000, pricing=PRICING)
    ltm = memory_ltm_cost(10_000, 20_000, pricing=PRICING)
    assert stm["items"] == pytest.approx({"stm_ingest": 1.20, "stm_read": 0.24, "stm_storage": 0.03})
    assert ltm["items"] == pytest.approx({"ltm_storage": 7.50, "ltm_retrieval": 10.00})
    assert stm["total"] + ltm["total"] == pytest.approx(18.97)
    assert memory_ltm_cost(1_000, 0, strategy="override", pricing=PRICING)["total"] == pytest.approx(0.25)


def test_runtime_matches_pricing_page_example():
    # 60 s active CPU at 1 vCPU; memory 300 s x 1 GB + 150 s x 2 GB + 150 s x 2.5 GB.
    # The pricing page shows $0.006703 because it rounds each line.
    result = runtime_cost(60, 1, [(300, 1), (150, 2), (150, 2.5)], pricing=PRICING)
    assert result["items"]["cpu"] == pytest.approx(0.002127, abs=1e-6)
    assert result["items"]["memory"] == pytest.approx(0.004576, abs=2e-6)
    assert result["total"] * 1_000_000 == pytest.approx(6_703, abs=1)


def test_bedrock_tiers_and_usage_aliases():
    usage = {"inputTokens": 1_000_000, "outputTokens": 100_000, "cacheReadInputTokens": 2_000_000}
    glob = bedrock_cost("global.anthropic.claude-sonnet-5-5", usage, pricing=PRICING)
    std = bedrock_cost("us.anthropic.claude-sonnet-5-5", usage, pricing=PRICING)
    assert glob["tier"] == "global" and glob["total"] == pytest.approx(2.0 + 1.0 + 0.2)
    assert std["tier"] == "standard" and std["total"] == pytest.approx(2.2 + 1.1 + 0.22)
    lc = bedrock_cost(
        "global.anthropic.claude-sonnet-5-5",
        {"input_tokens": 10, "cache_creation_input_tokens": 10},
        pricing=PRICING,
    )
    assert set(lc["items"]) == {"input", "cache_write"}


def test_longest_model_key_wins_and_unknown_model_raises():
    assert model_rates("amazon.nova-2-lite-v1:0", PRICING)["model_key"] == "nova-2-lite"
    assert (
        model_rates("global.amazon.nova-lite-v1:0", PRICING)["tier"] == "standard"
    )  # no global tier: fall back
    with pytest.raises(KeyError):
        model_rates("meta.llama-9", PRICING)


def test_gateway_cost():
    assert gateway_cost(1_000_000, 10_000, 100, pricing=PRICING)["total"] == pytest.approx(5 + 0.25 + 0.02)
    assert gateway_cost(0, 0, 100, months=2, pricing=PRICING)["total"] == pytest.approx(0.04)


def test_gateway_cli(capsys):
    assert (
        main(
            [
                "gateway",
                "--invocations",
                "1000000",
                "--search-calls",
                "10000",
                "--tools-indexed",
                "100",
                "--months",
                "2",
            ]
        )
        == 0
    )
    assert "**5.290000**" in capsys.readouterr().out


def test_cli_uses_generated_pricing_yaml(capsys):
    assert (
        main(
            [
                "memory",
                "--events",
                "100000",
                "--avg-event-bytes",
                "3000",
                "--ltm-records",
                "10000",
                "--ltm-retrievals",
                "20000",
            ]
        )
        == 0
    )
    assert "**18.970000**" in capsys.readouterr().out

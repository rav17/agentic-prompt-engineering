import pytest
import yaml

from tools.token_budget import ledger_from_converse, ledger_from_spec, main

SPEC = {
    "name": "support",
    "model_id": "global.anthropic.claude-sonnet-5-5",
    "calls_per_session": 4,
    "cached_sections": ["system"],
    "sections": {
        "system": "x" * 4000,  # 1,000 approx. tokens
        "memory": "<user_context>Prefers email.</user_context>",
        "history": [{"role": "user", "content": "abcd"}],
        "user": "abcdefgh",
        "output": 100,
    },
}


def test_ledger_from_spec_counts_sections_and_session_usage():
    ledger = ledger_from_spec(SPEC)
    assert ledger.tokens["system"] == 1000
    assert ledger.tokens["history"] == 1 + 3
    assert ledger.tokens["user"] == 2 + 3
    usage = ledger.usage_per_session()
    assert usage["cacheWriteInputTokens"] == 1000
    assert usage["cacheReadInputTokens"] == 3000
    assert usage["inputTokens"] == (ledger.input_tokens - 1000) * 4


def test_cached_prefix_below_minimum_is_not_cached():
    small = {**SPEC, "sections": {**SPEC["sections"], "system": "short system prompt"}}
    usage = ledger_from_spec(small).usage_per_session()
    assert usage["cacheReadInputTokens"] == 0 and usage["cacheWriteInputTokens"] == 0


def test_ledger_from_converse_splits_user_context_into_memory():
    request = {
        "modelId": "global.anthropic.claude-sonnet-5-5",
        "system": [{"text": "x" * 40}, {"cachePoint": {"type": "default"}}],
        "messages": [
            {"role": "user", "content": [{"text": "earlier"}]},
            {"role": "assistant", "content": [{"text": "reply"}]},
            {
                "role": "user",
                "content": [
                    {"text": "<user_context>Prefers email.</user_context>"},
                    {"text": "Where is my order?"},
                ],
            },
        ],
    }
    ledger = ledger_from_converse(request)
    assert ledger.tokens["system"] == 10
    assert ledger.tokens["memory"] > 0
    assert ledger.tokens["history"] == 2 + 3 + 2 + 3
    assert ledger.tokens["user"] == 5 + 3


def test_cli_budget_gate(tmp_path, capsys):
    path = tmp_path / "spec.yaml"
    path.write_text(yaml.safe_dump(SPEC), encoding="utf-8")
    assert main([str(path)]) == 0
    out = capsys.readouterr().out
    assert "counts **approx.**" in out and "| system | 1,000 |" in out
    assert main([str(path), "--budget", "100"]) == 1


def test_cli_live_needs_explicit_opt_in(tmp_path, monkeypatch):
    path = tmp_path / "spec.yaml"
    path.write_text(yaml.safe_dump(SPEC), encoding="utf-8")
    monkeypatch.delenv("PEL_LIVE", raising=False)
    monkeypatch.chdir(tmp_path)  # no developer .env
    with pytest.raises(SystemExit):
        main([str(path), "--live"])

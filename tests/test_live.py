import pytest

from tools.live import is_live, load_env, model_id
from tools.live_budget import bedrock_runtime


def test_load_env_sets_missing_values_without_overriding_existing_environment(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# comment\nPEL_LIVE=1\nPEL_MODEL_ID='example-model'\nAWS_REGION=\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("PEL_LIVE", raising=False)
    monkeypatch.setenv("PEL_MODEL_ID", "preexisting-model")

    loaded = load_env(env_file)

    assert loaded == {"PEL_LIVE": "1"}
    assert is_live()
    assert model_id() == "preexisting-model"


def test_bedrock_runtime_refuses_to_create_a_client_without_opt_in(monkeypatch):
    monkeypatch.delenv("PEL_LIVE", raising=False)

    with pytest.raises(RuntimeError, match="PEL_LIVE=1"):
        bedrock_runtime()

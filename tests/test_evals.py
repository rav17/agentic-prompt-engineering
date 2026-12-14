from pathlib import Path

import pytest

from evals.judge import first_json_object, judge
from evals.run_evals import load_dataset, main, run_variant

EVALS = Path(__file__).resolve().parent.parent / "evals"


def test_first_json_object_inside_prose():
    assert first_json_object('Sure! {"a": 1} done') == {"a": 1}
    assert first_json_object("no json {here") is None


@pytest.mark.parametrize(
    ("output", "checks", "ok"),
    [
        ('{"category": "billing"}', {"json_fields": {"category": "billing"}}, True),
        ('{"category": "other"}', {"json_fields": {"category": "billing"}}, False),
        ("Refund issued", {"must_include": ["refund"], "must_not_include": ["sorry"]}, True),
        ("Sorry, refund issued", {"must_not_include": ["sorry"]}, False),
        ("one two three", {"max_words": 2}, False),
        ("{}", {"regex": r"^\{"}, True),
    ],
)
def test_judge(output, checks, ok):
    assert judge(output, checks)[0] is ok


def test_offline_replay_compares_variants():
    dataset = load_dataset(EVALS / "datasets" / "ticket_triage.jsonl")
    verbose = run_variant(EVALS / "prompts" / "ticket_verbose.md", dataset)
    compact = run_variant(EVALS / "prompts" / "ticket_compact.md", dataset)
    assert compact.pass_rate == 1.0
    assert [f["id"] for f in verbose.failures] == ["t08"]  # scripted failure, shows how failures are reported
    assert compact.usage["input"] < verbose.usage["input"] / 2
    assert compact.mode == "offline replay"


def test_live_requires_explicit_opt_in(tmp_path, monkeypatch):
    monkeypatch.delenv("PEL_LIVE", raising=False)
    monkeypatch.chdir(tmp_path)  # no developer .env
    with pytest.raises(SystemExit):
        main([str(EVALS / "prompts" / "ticket_compact.md"), "--live"])

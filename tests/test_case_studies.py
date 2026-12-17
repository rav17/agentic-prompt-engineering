import json
from pathlib import Path

import pytest
import yaml

from evals.run_evals import load_dataset, run_variant
from tools.token_budget import ledger_from_spec

ROOT = Path(__file__).parents[1]
CASE_STUDIES = ("retail", "helpdesk", "claims", "travel", "sre", "policy_qa", "selfheal")


@pytest.mark.parametrize("case", CASE_STUDIES)
def test_case_study_offline_replay_contract(case):
    prompts = ROOT / "evals" / "prompts" / "case_studies"
    dataset = load_dataset(ROOT / "evals" / "datasets" / "case_studies" / f"{case}.jsonl")

    naive = run_variant(prompts / f"{case}_naive.md", dataset)
    optimized = run_variant(prompts / f"{case}_optimized.md", dataset)

    assert naive.mode == optimized.mode == "offline replay"
    assert naive.passed == optimized.passed == len(dataset)


def test_case_study_ledger_specs_parse_and_cached_prefix_is_eligible():
    specs = ROOT / "examples" / "case_studies"
    for path in specs.glob("*.yaml"):
        spec = yaml.safe_load(path.read_text(encoding="utf-8"))
        ledger = ledger_from_spec(spec, path.parent)
        assert ledger.input_tokens > 0
        assert ledger.output_tokens > 0

    retail = yaml.safe_load((specs / "retail_optimized.yaml").read_text(encoding="utf-8"))
    ledger = ledger_from_spec(retail, specs)
    assert ledger.cached_tokens >= ledger.min_cache_tokens


def test_case_study_jsonl_files_are_valid():
    datasets = ROOT / "evals" / "datasets" / "case_studies"
    for path in datasets.glob("*.jsonl"):
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert rows
        assert all({"id", "input", "checks", "reference_output"} <= row.keys() for row in rows)

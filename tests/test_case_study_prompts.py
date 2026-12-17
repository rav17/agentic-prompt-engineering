"""The prompts shown inside each case study must be identical to the files the ledger and evals use."""

from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
DOCS = ROOT / "docs" / "10-case-studies"
PROMPTS = ROOT / "evals" / "prompts" / "case_studies"
CASES = {
    "retail": "01-retail-support.md",
    "helpdesk": "02-it-helpdesk-triage.md",
    "claims": "03-insurance-claims.md",
    "travel": "04-travel-booking.md",
    "sre": "05-sre-incident-response.md",
    "policy_qa": "06-policy-qa.md",
    "selfheal": "07-devops-self-healing.md",
}


@pytest.mark.parametrize("case", sorted(CASES))
@pytest.mark.parametrize("variant", ["naive", "optimized"])
def test_prompt_shown_in_the_page_matches_the_file(case, variant):
    page = (DOCS / CASES[case]).read_text(encoding="utf-8")
    prompt = (PROMPTS / f"{case}_{variant}.md").read_text(encoding="utf-8").strip("\n")
    source = f"evals/prompts/case_studies/{case}_{variant}.md"
    assert f"```text\n{prompt}\n```" in page, (
        f"{CASES[case]} must show the {variant} prompt exactly as in {source}"
    )

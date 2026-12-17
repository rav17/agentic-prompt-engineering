"""Each case study's token ledger table must equal what tools.token_budget computes from its specs."""

import re
from pathlib import Path

import pytest
import yaml

from tools.token_budget import ledger_from_spec

ROOT = Path(__file__).parents[1]
DOCS = ROOT / "docs" / "10-case-studies"
SPECS = ROOT / "examples" / "case_studies"
CASES = {
    "retail": "01-retail-support.md",
    "helpdesk": "02-it-helpdesk-triage.md",
    "claims": "03-insurance-claims.md",
    "travel": "04-travel-booking.md",
    "sre": "05-sre-incident-response.md",
    "policy_qa": "06-policy-qa.md",
    "selfheal": "07-devops-self-healing.md",
}


def _ledger(case: str, variant: str):
    spec = yaml.safe_load((SPECS / f"{case}_{variant}.yaml").read_text(encoding="utf-8"))
    return ledger_from_spec(spec, SPECS)


def _number(cell: str) -> int | None:
    cell = cell.replace("*", "").replace(",", "").strip()
    return int(cell) if re.fullmatch(r"-?\d+", cell) else None


def _table_rows(doc: str) -> list[list[str]]:
    text = (DOCS / doc).read_text(encoding="utf-8")
    section = re.search(r"^## 4\. Token ledger\n(.*?)(?=^## 5\.)", text, re.S | re.M)
    assert section, f"{doc} has no '## 4. Token ledger' section"
    lines = [ln for ln in section.group(1).splitlines() if ln.startswith("|") and not ln.startswith("|---")]
    return [[c.strip() for c in ln.strip("|").split("|")] for ln in lines[1:]]


@pytest.mark.parametrize("case", sorted(CASES))
def test_ledger_table_matches_the_tools(case):
    naive, optimized = _ledger(case, "naive"), _ledger(case, "optimized")
    checked = 0
    for cells in _table_rows(CASES[case]):
        name = cells[0].replace("*", "").strip().lower()
        shown = [_number(c) for c in cells[1:3]]
        if name == "input total":
            expected = [naive.input_tokens, optimized.input_tokens]
        elif name.startswith("output"):
            expected = [naive.output_tokens, optimized.output_tokens]
        elif name in naive.tokens:
            expected = [naive.tokens[name], optimized.tokens[name]]
        else:
            continue
        assert shown == expected, f"{CASES[case]} row '{name}': page shows {shown}, tools give {expected}"
        checked += 1
    assert checked >= 8, "expected the seven sections plus input total and output"

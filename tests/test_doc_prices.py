"""Guard against stale dollar figures in lessons.

Prices are stored only in `tools/pricing.yaml`. A lesson may quote a dollar figure only as the worked
output of a repo tool, and only if it states the date of the price snapshot it came from. These tests
fail when the snapshot is refreshed (so a person re-runs the commands and updates the lesson), when an
unlisted page starts quoting prices, or when a case study's headline figures stop matching the tools.
"""

import re
from pathlib import Path

import pytest
import yaml

from tools.cost_model import bedrock_cost, load_pricing
from tools.token_budget import ledger_from_spec

ROOT = Path(__file__).parents[1]
DOCS = ROOT / "docs"
SPECS = ROOT / "examples" / "case_studies"

CASE_DOCS = {
    "retail": "10-case-studies/01-retail-support.md",
    "helpdesk": "10-case-studies/02-it-helpdesk-triage.md",
    "claims": "10-case-studies/03-insurance-claims.md",
    "travel": "10-case-studies/04-travel-booking.md",
    "sre": "10-case-studies/05-sre-incident-response.md",
    "policy_qa": "10-case-studies/06-policy-qa.md",
    "selfheal": "10-case-studies/07-devops-self-healing.md",
}
# Pages allowed to quote prices, with the reason. Everything else must stay free of dollar figures.
PRICE_DOCS = {
    *CASE_DOCS.values(),
    "06-small-prompts-and-cost/customer-cost-estimate.md",
    "00-start-here/pattern-selector.md",
}

PRICE_LIKE = re.compile(r"\$\d[\d,]*\.\d{2,}")  # $2.00, $0.003240, $1,486.50 (not "$26")
CODE_FENCE = re.compile(r"^```.*?^```[ \t]*$", re.S | re.M)


def _prose(path: Path) -> str:
    return CODE_FENCE.sub("", path.read_text(encoding="utf-8"))


def _snapshot_date() -> str:
    return str(load_pricing()["retrieved_on"])


@pytest.mark.parametrize("rel", sorted(PRICE_DOCS))
def test_pages_that_quote_prices_state_the_snapshot_date(rel):
    text = (DOCS / rel).read_text(encoding="utf-8")
    assert _snapshot_date() in text, (
        f"{rel} quotes prices but does not mention the price snapshot date {_snapshot_date()}. "
        "After refreshing tools/pricing.yaml, re-run the commands in the page and update it."
    )


def test_unlisted_pages_do_not_quote_prices():
    offenders = []
    for path in DOCS.rglob("*.md"):
        rel = path.relative_to(DOCS).as_posix()
        if rel.startswith("reference/") or rel in PRICE_DOCS:
            continue
        if PRICE_LIKE.search(_prose(path)):
            offenders.append(rel)
    assert not offenders, f"dollar figures found in {offenders}; keep prices in tools/pricing.yaml"


def _headline(spec_path: Path) -> str:
    """The figure a case study should quote: per session when the spec has several calls, else per call."""
    spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    ledger = ledger_from_spec(spec, spec_path.parent)
    if ledger.calls_per_session > 1:
        usage = ledger.usage_per_session()
    else:
        usage = {"input": ledger.input_tokens, "output": ledger.output_tokens}
    return f"${bedrock_cost(ledger.model_id, usage)['total']:.6f}"


@pytest.mark.parametrize("case", sorted(CASE_DOCS))
def test_case_study_figures_match_the_tools(case):
    text = (DOCS / CASE_DOCS[case]).read_text(encoding="utf-8")
    for variant in ("naive", "optimized"):
        figure = _headline(SPECS / f"{case}_{variant}.yaml")
        assert figure in text, f"{CASE_DOCS[case]} should quote {figure} for the {variant} design"

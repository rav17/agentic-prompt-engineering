"""Lint the prompts we ship: the seven reference agent templates and the workforce prompt files.

Templates contain design-time placeholders such as ``{{company_name}}``. They are filled once, not per
request, so each template is filled with sample values and the result is linted: the check is on what a
learner would actually deploy.
"""

import re
from pathlib import Path

import pytest

from tools.prompt_lint import lint_text
from tools.templates import placeholders, render

ROOT = Path(__file__).parents[1]
FENCE = "`" * 3
TEMPLATES_DOC = ROOT / "docs" / "reference" / "agent-templates.md"
EXPECTED = [
    "Research Agent",
    "Customer Support Agent",
    "Data Analysis Agent",
    "AWS Operations Agent",
    "Travel Coordination Agent",
    "Orchestrator Agent",
    "Specialized Worker Agent",
]
PROMPTS = sorted((ROOT / "workforce" / "prompts").glob("*.md"))
BASELINE = "coordinator_verbose.md"  # deliberately bad: the cost exercise starts from it


def _templates() -> dict[str, str]:
    text = TEMPLATES_DOC.read_text(encoding="utf-8")
    blocks = re.findall(rf"^## (.+?)\n.*?^{FENCE}\n(.*?)^{FENCE}", text, re.S | re.M)
    return {title.strip(): body for title, body in blocks}


def _filled(body: str) -> str:
    return render(body, {p: f"Example {p.replace('_', ' ')}" for p in placeholders(body)})


def test_all_seven_templates_are_present():
    assert list(_templates()) == EXPECTED


@pytest.mark.parametrize("title", EXPECTED)
def test_filled_template_has_no_lint_findings(title):
    findings = lint_text(_filled(_templates()[title]), title)
    assert findings == [], [(f.rule, f.message) for f in findings]


@pytest.mark.parametrize("title", EXPECTED)
def test_template_states_role_rules_and_output(title):
    body = _templates()[title]
    assert "ROLE" in body and "RULES" in body and "OUTPUT" in body
    assert "SCOPE" in body or "SPECIALIST AGENTS" in body


@pytest.mark.parametrize("path", [p for p in PROMPTS if p.name != BASELINE], ids=lambda p: p.name)
def test_shipped_prompt_has_no_lint_findings(path):
    findings = lint_text(path.read_text(encoding="utf-8"), path.name)
    assert findings == [], [(f.rule, f.message) for f in findings]


def test_the_verbose_baseline_is_still_flagged():
    rules = {
        f.rule for f in lint_text((ROOT / "workforce" / "prompts" / BASELINE).read_text(encoding="utf-8"))
    }
    assert {"PL006", "PL007"} <= rules

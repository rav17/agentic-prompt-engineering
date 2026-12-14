from pathlib import Path

import pytest

from tools.prompt_lint import lint_text, lint_tools, main

ROOT = Path(__file__).resolve().parent.parent


def rules(findings, severity=None):
    return {f.rule for f in findings if severity is None or f.severity == severity}


@pytest.mark.parametrize(
    ("text", "rule", "severity"),
    [
        ("Today is {current_date}. Reply in JSON.", "PL001", "error"),
        ("Hello {{user_name}}. Reply in JSON.", "PL001", "error"),
        ("Policy effective 2026-01-01. Reply in JSON.", "PL001", "warn"),
        ("Refunds go to the card.\nRefunds go to the card.\nReply in JSON.", "PL002", "warn"),
        ("You MUST NEVER guess. Reply in JSON.", "PL003", "warn"),
        ("Be helpful to customers.", "PL004", "info"),
        ("Please kindly reply in JSON.", "PL007", "info"),
    ],
)
def test_rule_triggers(text, rule, severity):
    assert any(f.rule == rule and f.severity == severity for f in lint_text(text))


def test_dynamic_values_are_fine_outside_the_cached_prefix():
    assert "PL001" not in rules(lint_text("Today is {current_date}.", prefix=False))


def test_static_business_hours_are_not_flagged():
    assert "PL001" not in rules(lint_text("Support hours are 9:00-17:00. Reply in JSON."))


def test_long_prompt_without_delimiters_and_budget():
    text = "Answer the question in one sentence. " * 60
    assert {"PL006", "PL008"} <= rules(lint_text(text, max_tokens=100))
    assert "PL006" not in rules(lint_text("<rules>\n" + text + "\n</rules>"))


def test_long_tool_description():
    tools = [
        {
            "toolSpec": {
                "name": "lookup",
                "description": "Look up an order. " * 40,
                "inputSchema": {"json": {}},
            }
        },
        {"cachePoint": {"type": "default"}},
    ]
    assert rules(lint_tools(tools)) == {"PL005"}


def test_sample_prompts(capsys):
    verbose = ROOT / "evals" / "prompts" / "ticket_verbose.md"
    compact = ROOT / "evals" / "prompts" / "ticket_compact.md"
    assert main([str(compact), "--strict"]) == 0
    assert main([str(verbose), "--strict"]) == 1
    assert "PL002" in capsys.readouterr().out

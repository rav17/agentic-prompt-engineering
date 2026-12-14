import pytest

from tools.templates import (
    DOCS,
    MODULES,
    TEMPLATES,
    TemplateError,
    build,
    lesson_templates,
    placeholders,
    render,
)

LESSONS = [p for m in MODULES for p in sorted((DOCS / m).glob("*.md"))]


def test_placeholders_are_unique_and_in_order():
    assert placeholders("{{b}} then {{a}} then {{b}}") == ["b", "a"]


def test_render_fills_every_placeholder():
    assert render("Hello {{name}}, {{task}}.", {"name": "Ana", "task": "go"}) == "Hello Ana, go."


def test_render_refuses_missing_values():
    with pytest.raises(TemplateError, match="missing values for: task"):
        render("{{name}} {{task}}", {"name": "Ana"})


def test_render_refuses_unknown_values():
    with pytest.raises(TemplateError, match="not in the template: extra"):
        render("{{name}}", {"name": "Ana", "extra": "x"})


@pytest.mark.parametrize("lesson", LESSONS, ids=lambda p: p.name)
def test_every_lesson_has_a_template_with_balanced_placeholders(lesson):
    _, blocks = lesson_templates(lesson)
    assert blocks, "Section 3 has no template block"
    for label, _, body in blocks:
        assert body.strip(), f"empty block: {label}"
        assert body.count("{{") == body.count("}}"), f"unbalanced braces in: {label}"


def test_committed_templates_match_the_lessons():
    expected = build()
    stale = [
        str(path.relative_to(TEMPLATES))
        for path, content in expected.items()
        if not path.exists() or path.read_text(encoding="utf-8") != content
    ]
    assert not stale, f"run `python -m tools.templates` to refresh: {stale}"


def test_no_extra_files_in_templates_folder():
    expected = {p for p in build()}
    actual = {p for p in TEMPLATES.rglob("*.md")}
    assert actual == expected

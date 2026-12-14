"""Every full lesson keeps the ten-section template and a quiz that asks learners to reason."""

import re
from pathlib import Path

import pytest

DOCS = Path(__file__).parents[1] / "docs"
NUMBERED = re.compile(r"^## (\d+)\. (.+?)\s*$", re.M)
EXPECTED = [
    "why it matters",
    "technique",
    "template",
    "bad",
    "token and cost",
    "agentic twist",
    "framework snippets",
    "pitfalls",
    "exercise",
    "sources",
]


# Case studies use their own ten sections.
CASE_STUDY_SECTIONS = [
    "scenario",
    "naive",
    "optimized",
    "token ledger",
    "cost formula",
    "offline evaluation",
    "framework implementation",
    "lessons",
    "exercise",
    "sources",
]


def _full_lessons() -> list[Path]:
    """Lessons that use the ten-section template (they have a '## 9.' heading)."""
    found = []
    for path in sorted(DOCS.rglob("*.md")):
        if "reference" in path.relative_to(DOCS).parts:
            continue
        if re.search(r"^## 9\. ", path.read_text(encoding="utf-8"), re.M):
            found.append(path)
    return found


LESSONS = _full_lessons()


def _id(path: Path) -> str:
    return path.relative_to(DOCS).as_posix()


def test_the_template_is_in_use_widely():
    assert len(LESSONS) >= 60


@pytest.mark.parametrize("path", LESSONS, ids=_id)
def test_lesson_has_the_ten_sections_in_order(path: Path):
    headings = NUMBERED.findall(path.read_text(encoding="utf-8"))
    numbers = [int(n) for n, _ in headings]
    assert numbers[:10] == list(range(1, 11)), f"sections found: {numbers}"
    expected = CASE_STUDY_SECTIONS if "10-case-studies" in path.as_posix() else EXPECTED
    for number, (_, title) in enumerate(headings[:10]):
        assert expected[number] in title.lower(), f"section {number + 1} is '{title}'"


@pytest.mark.parametrize("path", LESSONS, ids=_id)
def test_exercise_has_a_solution_and_quiz_asks_for_reasoning(path: Path):
    text = path.read_text(encoding="utf-8")
    section = re.search(r"^## 9\. .*?\n(.*?)(?=^## 10\.|\Z)", text, re.S | re.M).group(1)
    assert "<details>" in section, "the exercise needs a solution inside <details>"
    assert "**Answer:**" not in section, (
        "write scenario questions with answers in <details>, not 'Answer:' lines"
    )
    is_case_study = "10-case-studies" in path.as_posix()
    if not is_case_study:
        assert "**Quiz**" in section, "add a **Quiz** with scenario questions"
        quiz = section.split("**Quiz**", 1)[1]
        assert "<details>" in quiz, "put the quiz answers inside <details>"

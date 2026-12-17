"""Lessons in modules 01 to 05 carry the three Template v2 orientation pieces, rendered safely."""

from pathlib import Path

import pytest

from tools.templates import DOCS, MODULES

LESSONS = [p for m in MODULES for p in sorted((DOCS / m).glob("*.md"))]
PIECES = (
    "**In one sentence:**",
    "**At a glance:**",
    "**Where this template sits in the full request:**",
)


def _id(path: Path) -> str:
    return f"{path.parent.name}/{path.name}"


@pytest.mark.parametrize("lesson", LESSONS, ids=_id)
def test_lesson_has_the_v2_orientation_pieces(lesson: Path):
    text = lesson.read_text(encoding="utf-8")
    missing = [piece for piece in PIECES if piece not in text]
    assert not missing, f"{_id(lesson)} is missing {missing}"


@pytest.mark.parametrize("lesson", LESSONS, ids=_id)
def test_takeaway_and_glance_table_are_separate_blocks(lesson: Path):
    """A line that touches a table row is parsed as part of the table, so blank lines must separate them."""
    lines = lesson.read_text(encoding="utf-8").splitlines()
    problems = []
    for i, line in enumerate(lines):
        if line.startswith("**In one sentence:**") and i + 1 < len(lines) and lines[i + 1].strip():
            problems.append(f"line {i + 1}: the takeaway needs a blank line after it")
        if line == "**At a glance:**":
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            if j < len(lines) and lines[j].strip():
                problems.append(f"line {j + 1}: the At a glance table needs a blank line after it")
    assert not problems, problems

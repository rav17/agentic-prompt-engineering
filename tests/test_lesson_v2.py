"""Every ten-section page carries the Template v2 orientation pieces, rendered safely.

Lessons need the takeaway, an At a glance table and a where-this-template-sits note. Case studies have no
"Why it matters" section and no copyable template, so they need only the At a glance table.
"""

import re
from pathlib import Path

import pytest

from tools.templates import DOCS

TAKEAWAY = "**In one sentence:**"
PLACEMENT = "**Where this template sits in the full request:**"
GLANCE = re.compile(r"\*\*At a glance[.:]\*\*")
SECTION_9 = re.compile(r"^## 9\. ", re.M)


def _pages() -> list[Path]:
    found = []
    for path in sorted(DOCS.rglob("*.md")):
        if "reference" in path.relative_to(DOCS).parts:
            continue
        if SECTION_9.search(path.read_text(encoding="utf-8")):
            found.append(path)
    return found


PAGES = _pages()


def _id(path: Path) -> str:
    return path.relative_to(DOCS).as_posix()


def _is_case_study(path: Path) -> bool:
    return "10-case-studies" in path.relative_to(DOCS).parts


def test_the_ten_section_pages_are_all_covered():
    assert len(PAGES) >= 90


@pytest.mark.parametrize("page", PAGES, ids=_id)
def test_page_has_the_v2_orientation_pieces(page: Path):
    text = page.read_text(encoding="utf-8")
    missing = [] if GLANCE.search(text) else ["At a glance"]
    if not _is_case_study(page):
        missing += [piece for piece in (TAKEAWAY, PLACEMENT) if piece not in text]
    assert not missing, f"{_id(page)} is missing {missing}"


@pytest.mark.parametrize("page", PAGES, ids=_id)
def test_takeaway_and_glance_table_are_separate_blocks(page: Path):
    """A line that touches a table row is parsed as part of the table, so blank lines must separate them."""
    lines = page.read_text(encoding="utf-8").splitlines()
    problems = []
    for i, line in enumerate(lines):
        if line.startswith(TAKEAWAY) and i + 1 < len(lines) and lines[i + 1].strip():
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

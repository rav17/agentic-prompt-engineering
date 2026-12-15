"""The Small Prompts, Small Bills playbook: 38 techniques, each tagged, listed and guarded."""

import re
from pathlib import Path

import pytest

PLAYBOOK = Path(__file__).parents[1] / "docs" / "06-small-prompts-and-cost"
HEADING = re.compile(r'^### <a id="(technique-(\d+)-[^"]+)"></a>Technique \d+ .*?(\[[^\]]+\].*)$', re.M)
TAGS = {"[Any]", "[Bedrock]", "[Strands]", "[LangGraph]", "[AC-Memory]", "[AC-Runtime]"}


def _sections() -> dict[str, tuple[int, str, str]]:
    """anchor -> (number, tags, section text up to the next ### or ## heading)."""
    found = {}
    for page in sorted(PLAYBOOK.glob("[a-g]-*.md")):
        text = page.read_text(encoding="utf-8")
        for match in HEADING.finditer(text):
            rest = text[match.end() :]
            end = re.search(r"^#{2,3} ", rest, re.M)
            body = rest[: end.start() if end else None]
            found[match.group(1)] = (int(match.group(2)), match.group(3), body)
    return found


SECTIONS = _sections()


def test_there_are_38_numbered_techniques():
    assert sorted(n for n, _, _ in SECTIONS.values()) == list(range(1, 39))


@pytest.mark.parametrize("anchor", sorted(SECTIONS, key=lambda a: SECTIONS[a][0]))
def test_each_technique_is_tagged_guarded_and_in_the_summary(anchor):
    _, tags, body = SECTIONS[anchor]
    assert set(re.findall(r"\[[^\]]+\]", tags)) <= TAGS, f"unknown tag in {tags}"
    guards = re.findall(r"^\*\*Quality guard:\*\* (.+)$", body, re.M)
    assert len(guards) == 1, "each technique needs exactly one **Quality guard:** line"
    assert len(guards[0]) > 40, "say which check guards the change, or why none is needed"
    assert f"#{anchor})" in (PLAYBOOK / "00-summary.md").read_text(encoding="utf-8")

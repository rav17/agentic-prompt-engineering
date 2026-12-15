"""Every relative link and #anchor in the Markdown files must point at something that exists."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
FENCE = re.compile(r"^```.*?^```[ \t]*$", re.S | re.M)
LINK = re.compile(r"\]\(([^)\s]*)\)")
REF_DEF = re.compile(r"^\[[^\]]+\]:\s*(\S+)", re.M)
SKIP_DIRS = {".venv", "node_modules", ".git", "__pycache__", ".archify"}
# Locally installed third-party agent skills (git-ignored); their docs use placeholder links.
SKIP_PREFIXES = (".kiro/skills/",)


def _markdown_files() -> list[Path]:
    return sorted(
        p
        for p in ROOT.rglob("*.md")
        if not SKIP_DIRS & set(p.relative_to(ROOT).parts)
        and not p.relative_to(ROOT).as_posix().startswith(SKIP_PREFIXES)
    )


def _slug(heading: str) -> str:
    text = re.sub(r"<[^>]+>", "", heading)
    text = re.sub(r"[`*_\[\]()]", "", text).strip().lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def _anchors(path: Path) -> set[str]:
    text = FENCE.sub("", path.read_text(encoding="utf-8"))
    found = set(re.findall(r'<a\s+(?:id|name)="([^"]+)"', text))
    seen: dict[str, int] = {}
    for match in re.finditer(r"^#{1,6}\s+(.+?)\s*$", text, re.M):
        slug = _slug(match.group(1))
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        found.add(slug if count == 0 else f"{slug}-{count}")
    return found


def _links(path: Path) -> list[str]:
    text = FENCE.sub("", path.read_text(encoding="utf-8"))
    return LINK.findall(text) + REF_DEF.findall(text)


FILES = _markdown_files()


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_links_and_anchors_resolve(path: Path):
    problems = []
    for link in _links(path):
        if link.startswith(("http://", "https://", "mailto:")) or not link:
            continue
        target, _, fragment = link.partition("#")
        dest = path if not target else (path.parent / target).resolve()
        if not dest.exists():
            problems.append(f"missing file: {link}")
        elif fragment and dest.suffix == ".md" and fragment not in _anchors(dest):
            problems.append(f"missing anchor: {link}")
    assert not problems, problems

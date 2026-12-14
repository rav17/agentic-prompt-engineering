"""Extract the reusable prompt templates from lesson Section 3 and render them.

The lessons are the source of truth. `python -m tools.templates` rebuilds `templates/` from them,
and `tests/test_templates.py` fails if the committed files drift from the lessons.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
TEMPLATES = ROOT / "templates"
MODULES = (
    "01-foundations",
    "02-core-patterns",
    "03-reasoning-and-acting",
    "04-agentic-prompt-design",
    "05-context-engineering",
)

PLACEHOLDER = re.compile(r"\{\{([^{}]+)\}\}")
SECTION_3 = re.compile(r"^## 3\. .*?\n(.*?)^## 4\. ", re.S | re.M)
BLOCK = re.compile(r"^```(\w*)\n(.*?)^```[ \t]*$", re.S | re.M)  # fences at line start only


class TemplateError(ValueError):
    """Raised when rendering is asked to leave a placeholder unfilled or to use an unknown one."""


def placeholders(text: str) -> list[str]:
    """Placeholder names in order of first appearance, without duplicates."""
    seen: dict[str, None] = {}
    for match in PLACEHOLDER.finditer(text):
        seen.setdefault(match.group(1).strip(), None)
    return list(seen)


def render(text: str, values: dict[str, str]) -> str:
    """Fill `{{name}}` placeholders. Missing or unknown names raise, so nothing ships half-filled."""
    needed = set(placeholders(text))
    missing = sorted(needed - set(values))
    unknown = sorted(set(values) - needed)
    if missing:
        raise TemplateError(f"missing values for: {', '.join(missing)}")
    if unknown:
        raise TemplateError(f"values given for names not in the template: {', '.join(unknown)}")
    return PLACEHOLDER.sub(lambda m: values[m.group(1).strip()], text)


def _label(before: str, index: int) -> str:
    """Name a block from the last non-empty line before it, or fall back to a number."""
    lines = [line.strip() for line in before.splitlines() if line.strip()]
    if lines:
        label = re.sub(r"[*`]", "", lines[-1]).rstrip(":").strip()
        if len(label) > 90:  # a long intro line: use its first sentence
            label = label.split(". ")[0].strip()
        label = label.rstrip(".:").strip()
        if 0 < len(label) <= 90:
            return label
    return f"Template {index}"


def lesson_templates(lesson: Path) -> tuple[str, list[tuple[str, str, str]]]:
    """Return the lesson title and its (label, fence language, body) template blocks."""
    text = lesson.read_text(encoding="utf-8")
    title = text.splitlines()[0].lstrip("# ").strip()
    section = SECTION_3.search(text)
    if section is None:
        raise TemplateError(f"{lesson.name} has no Section 3")
    body = section.group(1)
    blocks, cursor = [], 0
    for index, match in enumerate(BLOCK.finditer(body), start=1):
        blocks.append((_label(body[cursor : match.start()], index), match.group(1) or "text", match.group(2)))
        cursor = match.end()
    return title, blocks


def render_file(lesson: Path) -> str:
    title, blocks = lesson_templates(lesson)
    module = lesson.parent.name
    names = placeholders("\n".join(body for _, _, body in blocks))
    out = [
        f"# Template: {title}",
        "",
        f"Source lesson: [{module}/{lesson.name}](../../docs/{module}/{lesson.name}). "
        "Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.",
        "",
        "Placeholders: " + (", ".join(f"`{{{{{n}}}}}`" for n in names) if names else "none"),
        "",
    ]
    for label, lang, body in blocks:
        out += [f"## {label}", "", f"```{lang}", body.rstrip("\n"), "```", ""]
    return "\n".join(out).rstrip("\n") + "\n"


def readme(entries: list[tuple[str, str, str, int, int]]) -> str:
    out = [
        "# Prompt templates",
        "",
        "Copy-paste prompts taken from Section 3 of each lesson in modules 01 to 05. Replace every "
        "`{{placeholder}}` before use. Placeholder text is descriptive, so read what each one asks for. "
        "`tools/templates.py` can fill them from a dictionary and refuses to leave one empty.",
        "",
        "These files are generated. To change a template, edit the lesson and run "
        "`python -m tools.templates`. A test fails if the two drift apart.",
        "",
        "| Module | Template | Variants | Placeholders |",
        "|---|---|---:|---:|",
    ]
    for module, name, title, variants, count in entries:
        out.append(f"| {module} | [{title}](./{module}/{name}) | {variants} | {count} |")
    return "\n".join(out) + "\n"


def build() -> dict[Path, str]:
    """Every file `templates/` should contain, keyed by path."""
    files: dict[Path, str] = {}
    entries = []
    for module in MODULES:
        for lesson in sorted((DOCS / module).glob("*.md")):
            title, blocks = lesson_templates(lesson)
            files[TEMPLATES / module / lesson.name] = render_file(lesson)
            names = placeholders("\n".join(body for _, _, body in blocks))
            entries.append((module, lesson.name, title, len(blocks), len(names)))
    files[TEMPLATES / "README.md"] = readme(entries)
    return files


def main() -> int:
    files = build()
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
    print(f"wrote {len(files)} files under {TEMPLATES.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

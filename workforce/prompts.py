"""Load the prompt files in ``workforce/prompts`` so code never embeds long prompt strings.

Keeping prompts in files makes them diffable, versionable and testable (see ``examples/m09_evaluation``).
"""

from __future__ import annotations

from functools import cache
from pathlib import Path

PROMPT_DIR = Path(__file__).parent / "prompts"


@cache
def load(name: str) -> str:
    """Return the text of ``prompts/<name>.md`` with trailing whitespace trimmed."""
    path = PROMPT_DIR / f"{name}.md"
    if not path.is_file():
        raise FileNotFoundError(f"no prompt named {name!r} in {PROMPT_DIR}")
    return path.read_text(encoding="utf-8").strip()


def available() -> list[str]:
    return sorted(p.stem for p in PROMPT_DIR.glob("*.md"))

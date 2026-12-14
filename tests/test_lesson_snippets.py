"""Every Python block a lesson labels **Runnable** must run on its own, offline."""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from tools.templates import DOCS, ROOT

FENCE = re.compile(r"^```python\n(.*?)^```[ \t]*$", re.S | re.M)


def _runnable_blocks() -> list[tuple[str, str]]:
    found = []
    lessons = sorted(p for p in DOCS.rglob("*.md") if "reference" not in p.relative_to(DOCS).parts)
    for lesson in lessons:
        text = lesson.read_text(encoding="utf-8")
        for index, match in enumerate(FENCE.finditer(text), start=1):
            lead_in = " ".join([ln for ln in text[: match.start()].splitlines() if ln.strip()][-3:])
            if "**Runnable" in lead_in:
                found.append((f"{lesson.parent.name}/{lesson.name}#{index}", match.group(1)))
    return found


BLOCKS = _runnable_blocks()


def test_lessons_contain_runnable_snippets():
    assert len(BLOCKS) >= 15


@pytest.mark.parametrize("code", [b[1] for b in BLOCKS], ids=[b[0] for b in BLOCKS])
def test_runnable_snippet_runs(code: str, tmp_path: Path):
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(ROOT)},
    )
    assert result.returncode == 0, result.stderr[-500:]

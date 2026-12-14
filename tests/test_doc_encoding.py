"""Markdown and Python files must be clean UTF-8: no byte-order mark and no mojibake.

Mojibake appears when a UTF-8 file is read as Windows-1252 and written back (for example by PowerShell
``Get-Content`` / ``Set-Content`` on Windows). The text stays valid UTF-8, so other tests miss it, but
characters such as the run marker and em dashes turn into sequences like ``\u00e2\u20ac``.
"""

from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
SKIP_DIRS = {".venv", "node_modules", ".git", "__pycache__", ".ruff_cache"}
# Sequences produced when common UTF-8 punctuation is misread as Windows-1252.
MOJIBAKE = ("\u00e2\u20ac", "\u00e2\u2013", "\u00c3\u00a9", "\u00c2\u00a0")


def _files() -> list[Path]:
    return sorted(
        p
        for p in ROOT.rglob("*")
        if p.suffix in {".md", ".py"} and p.is_file() and not SKIP_DIRS & set(p.relative_to(ROOT).parts)
    )


@pytest.mark.parametrize("path", _files(), ids=lambda p: p.relative_to(ROOT).as_posix())
def test_file_is_clean_utf8(path: Path):
    raw = path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), "remove the UTF-8 byte-order mark"
    text = raw.decode("utf-8")
    found = [m for m in MOJIBAKE if m in text]
    assert not found, f"mojibake {found!r}: the file was probably re-saved with the wrong encoding"

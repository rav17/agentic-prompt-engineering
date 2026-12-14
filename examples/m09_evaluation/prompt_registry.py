"""File-based prompt version registry.

Saves prompt text under ``evals/registry/{name}/{YYYYMMDD_HHMMSS}.md`` so you can:
- Track how a prompt changed over time and when each version was used.
- Diff two versions to see the character and token delta.
- Roll back to an earlier version without touching the live prompt file.

This is a learning-grade implementation. Production registries use a database (DynamoDB works well)
or a managed service like Amazon Bedrock Prompt Management.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from tools.tokens import approx_tokens

REGISTRY_DIR = Path(__file__).parents[2] / "evals" / "registry"


def _version_dir(name: str) -> Path:
    return REGISTRY_DIR / name


def register(name: str, text: str) -> str:
    """Save ``text`` as a new version. Returns the version id (timestamp string)."""
    version_dir = _version_dir(name)
    version_dir.mkdir(parents=True, exist_ok=True)
    base = datetime.now(UTC).strftime("%Y%m%d_%H%M%S_%f")
    # The clock can return the same value twice on fast machines; add a counter until the id is unique.
    version_id, n = base, 0
    while (version_dir / f"{version_id}.md").exists():
        n += 1
        version_id = f"{base}_{n:03d}"
    path = version_dir / f"{version_id}.md"
    path.write_text(text, encoding="utf-8")
    return version_id


def latest(name: str) -> tuple[str, str] | None:
    """Return ``(version_id, text)`` for the most recent version, or ``None`` if none exist."""
    version_dir = _version_dir(name)
    if not version_dir.exists():
        return None
    files = sorted(version_dir.glob("*.md"))
    if not files:
        return None
    latest_file = files[-1]
    return latest_file.stem, latest_file.read_text(encoding="utf-8")


def history(name: str) -> list[dict]:
    """Return metadata for all versions of a prompt, oldest first."""
    version_dir = _version_dir(name)
    if not version_dir.exists():
        return []
    return [
        {
            "version": f.stem,
            "chars": len(f.read_text(encoding="utf-8")),
            "tokens": approx_tokens(f.read_text(encoding="utf-8")),
        }
        for f in sorted(version_dir.glob("*.md"))
    ]


def diff_versions(name: str, v1: str, v2: str) -> dict:
    """Character and token delta between two version ids."""
    version_dir = _version_dir(name)
    t1 = (version_dir / f"{v1}.md").read_text(encoding="utf-8")
    t2 = (version_dir / f"{v2}.md").read_text(encoding="utf-8")
    return {
        "chars_delta": len(t2) - len(t1),
        "tokens_delta": approx_tokens(t2) - approx_tokens(t1),
    }


def main() -> None:
    name = "_demo_prompt"
    v1 = register(name, "You are a helpful assistant. Reply in one sentence.")
    v2 = register(name, "You coordinate workforce. Reply in at most 3 lines.")
    print(f"v1={v1}  v2={v2}")
    print("history:", history(name))
    print("diff:", diff_versions(name, v1, v2))
    print("latest:", latest(name)[0])  # type: ignore[index]
    # clean up demo entries
    for f in (_version_dir(name) / f"{v1}.md", _version_dir(name) / f"{v2}.md"):
        f.unlink(missing_ok=True)
    if not list(_version_dir(name).iterdir()):
        _version_dir(name).rmdir()


if __name__ == "__main__":
    main()

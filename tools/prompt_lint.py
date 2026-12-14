"""Prompt linter: cost and quality smells in system prompts and tool specs.

Rules (severity in brackets):

* PL001 [error]  per-request placeholder ({current_date}, {{user_name}}...) in a cacheable prefix;
                 [warn] for a literal date or UUID there (fine only if it never changes)
* PL002 [warn]   duplicate line or rule (wasted tokens; conflicting copies drift apart)
* PL003 [warn]   ALL-CAPS emphasis (MUST, NEVER, CRITICAL...); current models over-apply shouted rules
* PL004 [info]   no output-format instruction
* PL005 [warn]   tool description longer than the limit (default 120 approx. tokens)
* PL006 [info]   long prompt without delimiters (XML tags, Markdown headings or fences)
* PL007 [info]   filler phrases that cost tokens and add no instruction
* PL008 [error]  prompt larger than --max-tokens

Files: ``.md``/``.txt`` are linted as a system prompt (a cacheable prefix unless ``--not-prefix``).
``.json`` is either a list of tool specs or a Converse request (``system`` + ``toolConfig``).

CLI::

    python -m tools.prompt_lint prompts/*.md [--strict] [--max-tokens 2000] [--format json]
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from tools.tokens import approx_tokens

SEVERITY_ORDER = {"info": 0, "warn": 1, "error": 2}

_DYNAMIC_PATTERNS = [
    (
        re.compile(
            r"\{\{?\s*[\w.]*(?:date|time|now|today|user|session|request|trace|uuid|id|name)[\w.]*\s*\}?\}",
            re.I,
        ),
        "error",
        "a per-request placeholder",
    ),
    (
        re.compile(r"\b20\d\d-[01]\d-[0-3]\d(?:[T ][0-2]\d:[0-5]\d(?::[0-5]\d)?)?"),
        "warn",
        "a literal date (a cache miss every time it changes)",
    ),
    (re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I), "warn", "a UUID"),
]
_SHOUT = re.compile(
    r"\b(?:MUST|NEVER|ALWAYS|CRITICAL|IMPORTANT|ABSOLUTELY|DO NOT|DON'T|UNDER NO CIRCUMSTANCES)\b"
)
_OUTPUT_HINT = re.compile(
    r"\b(?:format|respond|reply|answer|return|output|json|schema|markdown|bullet|table|sentences?|words?|"
    r"numbered|list|lines?|characters?|<\w+>)\b",
    re.I,
)
_DELIMITER = re.compile(r"(?m)^(?:#{1,6} |```|<\w[\w-]*>|---\s*$)")
_FILLER = re.compile(
    r"\b(?:please|kindly|feel free to|i would like you to|i want you to|make sure (?:that )?you|"
    r"it is (?:very )?important (?:that|to)|as an ai(?: language model)?|thank you)\b",
    re.I,
)


@dataclass
class Finding:
    rule: str
    severity: str
    path: str
    line: int
    message: str
    fix: str


def _lines(text: str) -> list[tuple[int, str]]:
    return list(enumerate(text.splitlines(), start=1))


def lint_text(
    text: str,
    path: str = "<prompt>",
    *,
    prefix: bool = True,
    max_tokens: int | None = None,
    long_prompt_tokens: int = 300,
) -> list[Finding]:
    """Lint one prompt. ``prefix=True`` means the text sits in the cached prefix (system prompt, tools)."""
    out: list[Finding] = []
    if prefix:
        for n, line in _lines(text):
            for pattern, severity, what in _DYNAMIC_PATTERNS:
                for m in pattern.finditer(line):
                    out.append(
                        Finding(
                            "PL001",
                            severity,
                            path,
                            n,
                            f"{what} in a cacheable prefix: {m.group(0)!r}",
                            "Move per-request values to the end of the latest user message, after the "
                            "last cache point, so the prefix stays byte-identical.",
                        )
                    )
    seen: dict[str, int] = {}
    for n, line in _lines(text):
        key = re.sub(r"\W+", " ", line).strip().lower()
        if len(key) < 12:
            continue
        if key in seen:
            out.append(
                Finding(
                    "PL002", "warn", path, n, f"duplicate of line {seen[key]}", "Keep one copy of each rule."
                )
            )
        else:
            seen[key] = n
    for n, line in _lines(text):
        hits = _SHOUT.findall(line)
        if hits:
            out.append(
                Finding(
                    "PL003",
                    "warn",
                    path,
                    n,
                    f"shouted emphasis: {', '.join(dict.fromkeys(hits))}",
                    "State the rule calmly and give the reason; reserve emphasis for one true "
                    "hard constraint.",
                )
            )
    if prefix and text.strip() and not _OUTPUT_HINT.search(text):
        out.append(
            Finding(
                "PL004",
                "info",
                path,
                1,
                "no output-format instruction",
                "Say what shape the answer takes (length, sections, JSON schema).",
            )
        )
    tokens = approx_tokens(text)
    if tokens > long_prompt_tokens and not _DELIMITER.search(text):
        out.append(
            Finding(
                "PL006",
                "info",
                path,
                1,
                f"{tokens} approx. tokens with no delimiters",
                "Group instructions, context and examples under XML tags or Markdown headings.",
            )
        )
    for n, line in _lines(text):
        m = _FILLER.search(line)
        if m:
            out.append(
                Finding(
                    "PL007",
                    "info",
                    path,
                    n,
                    f"filler phrase: {m.group(0)!r}",
                    "Use a direct instruction; filler costs tokens on every call.",
                )
            )
    if max_tokens is not None and tokens > max_tokens:
        out.append(
            Finding(
                "PL008",
                "error",
                path,
                1,
                f"{tokens} approx. tokens > budget {max_tokens}",
                "Cut duplicate rules, move rarely used rules to tools or retrieval, shorten examples.",
            )
        )
    return out


def lint_tools(
    tools: list[dict[str, Any]], path: str = "<tools>", *, max_description_tokens: int = 120
) -> list[Finding]:
    """Lint tool specs (``toolSpec`` dicts or Converse ``{"toolSpec": ...}`` entries)."""
    out: list[Finding] = []
    for i, tool in enumerate(tools, start=1):
        spec = tool.get("toolSpec", tool)
        if "cachePoint" in tool:
            continue
        desc = str(spec.get("description", ""))
        tokens = approx_tokens(desc)
        if tokens > max_description_tokens:
            out.append(
                Finding(
                    "PL005",
                    "warn",
                    path,
                    i,
                    f"tool {spec.get('name')!r} description is {tokens} approx. tokens",
                    "Say what the tool does and when to use it in 1-3 sentences; put details in "
                    "parameter descriptions or the tool result.",
                )
            )
        out += [
            f
            for f in lint_text(desc, f"{path}#{spec.get('name')}", prefix=True)
            if f.rule in ("PL001", "PL003")
        ]
    return out


def lint_file(
    path: Path, *, prefix: bool = True, max_tokens: int | None = None, max_description_tokens: int = 120
) -> list[Finding]:
    text = path.read_text(encoding="utf-8")
    if path.suffix != ".json":
        return lint_text(text, str(path), prefix=prefix, max_tokens=max_tokens)
    data = json.loads(text)
    if isinstance(data, list):
        return lint_tools(data, str(path), max_description_tokens=max_description_tokens)
    system = "\n".join(b.get("text", "") for b in data.get("system", []) if isinstance(b, dict))
    findings = lint_text(system, f"{path}#system", prefix=True, max_tokens=max_tokens) if system else []
    tools = data.get("toolConfig", {}).get("tools", [])
    return findings + lint_tools(tools, f"{path}#tools", max_description_tokens=max_description_tokens)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lint prompts for cost and quality smells")
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument(
        "--not-prefix", action="store_true", help="text is not in a cached prefix (skip PL001/PL004)"
    )
    parser.add_argument("--max-tokens", type=int)
    parser.add_argument("--max-description-tokens", type=int, default=120)
    parser.add_argument("--strict", action="store_true", help="exit 1 on warnings as well as errors")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)

    findings = [
        f
        for p in args.paths
        for f in lint_file(
            p,
            prefix=not args.not_prefix,
            max_tokens=args.max_tokens,
            max_description_tokens=args.max_description_tokens,
        )
    ]
    if args.format == "json":
        print(json.dumps([asdict(f) for f in findings], indent=2))
    else:
        for f in findings:
            print(f"{f.path}:{f.line}: {f.rule} [{f.severity}] {f.message}\n    fix: {f.fix}")
        print(f"{len(findings)} finding(s)")
    threshold = SEVERITY_ORDER["warn" if args.strict else "error"]
    return 1 if any(SEVERITY_ORDER[f.severity] >= threshold for f in findings) else 0


if __name__ == "__main__":
    raise SystemExit(main())

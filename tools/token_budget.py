"""Token budget ledger: how many tokens each prompt section costs, per call and per session.

Sections: system, tools, memory, history, retrieved, user, output. Input can be a YAML/JSON *spec* or a
captured Converse request. Counts are labeled **approx.** (offline, chars/4) unless ``--live`` asks the free
Bedrock CountTokens API for the real input total.

Spec format (YAML or JSON)::

    name: support-agent
    model_id: global.anthropic.claude-sonnet-5-5
    calls_per_session: 6          # optional, default 1
    cached_sections: [tools, system]  # optional: billed at the cache-read rate after the first call
    min_cache_tokens: 512         # optional: below this the prefix is not cached (512 = Claude 5.x)
    sections:
      system: "You are ..."       # or {file: prompts/system.md}
      tools: [{name, description, inputSchema}]   # or {file: tools.json}
      memory: "<user_context>...</user_context>"
      history: [{role: user, content: "..."}, ...]
      retrieved: "..."
      user: "..."
      output: 400                 # expected output tokens per call (a number)

CLI::

    python -m tools.token_budget spec.yaml [--format md|json] [--budget 4000] [--live]
    python -m tools.token_budget request.json --converse
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import yaml

from tools.live import is_live, load_env
from tools.tokens import MESSAGE_OVERHEAD_TOKENS, approx_tokens, block_text, messages_tokens

SECTIONS = ("system", "tools", "memory", "history", "retrieved", "user", "output")
INPUT_SECTIONS = SECTIONS[:-1]
CONTEXT_TAGS = ("user_context",)
# Claude 5.x minimum cacheable prefix on Bedrock; other models need more (see the prompt-caching docs).
DEFAULT_MIN_CACHE_TOKENS = 512


@dataclass
class Ledger:
    name: str
    model_id: str
    tokens: dict[str, int]
    mode: str = "approx."
    calls_per_session: int = 1
    cached_sections: list[str] = field(default_factory=list)
    min_cache_tokens: int = DEFAULT_MIN_CACHE_TOKENS
    real_input_total: int | None = None

    @property
    def input_tokens(self) -> int:
        return sum(self.tokens.get(s, 0) for s in INPUT_SECTIONS)

    @property
    def output_tokens(self) -> int:
        return self.tokens.get("output", 0)

    @property
    def cached_tokens(self) -> int:
        """Tokens in the cached prefix, or 0 when the prefix is below the model's caching minimum."""
        cached = sum(self.tokens.get(s, 0) for s in self.cached_sections)
        return cached if cached >= self.min_cache_tokens else 0

    def usage_per_session(self) -> dict[str, int]:
        """Converse-style usage summed over the session, assuming cached sections hit after the first call."""
        cached = self.cached_tokens
        calls = self.calls_per_session
        return {
            "inputTokens": (self.input_tokens - cached) * calls,
            "outputTokens": self.output_tokens * calls,
            "cacheWriteInputTokens": cached if calls else 0,
            "cacheReadInputTokens": cached * max(calls - 1, 0),
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            **asdict(self),
            "input_tokens": self.input_tokens,
            "usage_per_session": self.usage_per_session(),
        }


def _read_ref(value: Any, base: Path) -> Any:
    """Resolve ``{file: path}`` references relative to the spec file."""
    if isinstance(value, Mapping) and set(value) == {"file"}:
        path = base / value["file"]
        text = path.read_text(encoding="utf-8")
        return json.loads(text) if path.suffix == ".json" else text
    return value


def section_tokens(name: str, value: Any) -> int:
    """Approximate tokens for one section value."""
    if value is None:
        return 0
    if name == "output":
        return int(value)
    if name == "history":
        msgs = [{"role": m.get("role", "user"), "content": m.get("content", "")} for m in value]
        return messages_tokens(msgs)
    if name == "tools":
        return sum(approx_tokens(json.dumps(t, sort_keys=True)) for t in value)
    if isinstance(value, list):
        return sum(approx_tokens(block_text(v)) for v in value)
    return approx_tokens(str(value))


def ledger_from_spec(spec: Mapping[str, Any], base: Path = Path(".")) -> Ledger:
    sections = {k: _read_ref(v, base) for k, v in (spec.get("sections") or {}).items()}
    unknown = set(sections) - set(SECTIONS)
    if unknown:
        raise ValueError(f"unknown sections {sorted(unknown)}; use {SECTIONS}")
    tokens = {s: section_tokens(s, sections.get(s)) for s in SECTIONS}
    # The latest user turn is a message of its own, so it carries the per-message overhead.
    if tokens["user"]:
        tokens["user"] += MESSAGE_OVERHEAD_TOKENS
    return Ledger(
        name=spec.get("name", "prompt"),
        model_id=spec.get("model_id", "global.anthropic.claude-sonnet-5-5"),
        tokens=tokens,
        calls_per_session=int(spec.get("calls_per_session", 1)),
        cached_sections=list(spec.get("cached_sections", [])),
        min_cache_tokens=int(spec.get("min_cache_tokens", DEFAULT_MIN_CACHE_TOKENS)),
    )


def _split_user_message(message: Mapping[str, Any]) -> tuple[int, int]:
    """Split the latest user message into (memory tokens, user tokens). Memory = ``<user_context>`` blocks."""
    memory = user = 0
    for block in message.get("content", []):
        text = block_text(block)
        if any(text.lstrip().startswith(f"<{tag}>") for tag in CONTEXT_TAGS):
            memory += approx_tokens(text)
        else:
            user += approx_tokens(text)
    return memory, user + MESSAGE_OVERHEAD_TOKENS


def ledger_from_converse(request: Mapping[str, Any], name: str = "request", output_tokens: int = 0) -> Ledger:
    """Build a ledger from a captured Converse request (``FakeBedrockRuntime.calls[i].request``)."""
    messages = list(request.get("messages", []))
    last_user = messages.pop() if messages and messages[-1].get("role") == "user" else None
    memory, user = _split_user_message(last_user) if last_user else (0, 0)
    tools = request.get("toolConfig", {}).get("tools", [])
    tokens = {
        "system": sum(approx_tokens(block_text(b)) for b in request.get("system", [])),
        "tools": sum(approx_tokens(block_text(t)) for t in tools),
        "memory": memory,
        "history": messages_tokens(messages),
        "retrieved": 0,
        "user": user,
        "output": output_tokens,
    }
    return Ledger(name=name, model_id=request.get("modelId", ""), tokens=tokens)


def spec_to_converse(spec: Mapping[str, Any], base: Path = Path(".")) -> dict[str, Any]:
    """Render a spec as a Converse request so CountTokens can count it for real."""
    s = {k: _read_ref(v, base) for k, v in (spec.get("sections") or {}).items()}
    messages = [{"role": m["role"], "content": [{"text": m["content"]}]} for m in s.get("history") or []]
    user_text = "\n\n".join(str(s[k]) for k in ("memory", "retrieved", "user") if s.get(k))
    messages.append({"role": "user", "content": [{"text": user_text or "."}]})
    request: dict[str, Any] = {"messages": messages}
    if s.get("system"):
        request["system"] = [{"text": s["system"]}]
    if s.get("tools"):
        request["toolConfig"] = {"tools": [{"toolSpec": t} for t in s["tools"]]}
    return request


def format_markdown(ledger: Ledger, with_cost: bool = True) -> str:
    total_in = ledger.input_tokens or 1
    lines = [
        f"**{ledger.name}** - model `{ledger.model_id}` - counts **{ledger.mode}**",
        "",
        "| Section | Tokens | Share of input |",
        "|---|---:|---:|",
    ]
    for s in INPUT_SECTIONS:
        if ledger.tokens.get(s):
            lines.append(f"| {s} | {ledger.tokens[s]:,} | {ledger.tokens[s] / total_in:.0%} |")
    lines.append(f"| **input total** | **{ledger.input_tokens:,}** | 100% |")
    if ledger.output_tokens:
        lines.append(f"| output (expected) | {ledger.output_tokens:,} | |")
    if ledger.real_input_total is not None:
        diff = (ledger.input_tokens - ledger.real_input_total) / max(ledger.real_input_total, 1)
        lines.append(
            f"| input total, **real** (CountTokens) | {ledger.real_input_total:,} "
            f"| approx. off by {diff:+.0%} |"
        )
    if with_cost:
        try:
            from tools.cost_model import bedrock_cost

            per_call = bedrock_cost(
                ledger.model_id, {"input": ledger.input_tokens, "output": ledger.output_tokens}
            )
            per_session = bedrock_cost(ledger.model_id, ledger.usage_per_session())
        except (KeyError, FileNotFoundError):
            return "\n".join(lines)
        cached_note = ""
        if ledger.cached_sections:
            raw = sum(ledger.tokens.get(s, 0) for s in ledger.cached_sections)
            cached_note = f", cached: {', '.join(ledger.cached_sections)}"
            if not ledger.cached_tokens:
                cached_note += (
                    f" - but {raw} tokens is below the {ledger.min_cache_tokens}-token minimum, "
                    "so nothing is cached"
                )
        lines += [
            "",
            f"Estimated cost per call (no caching): **${per_call['total']:.6f}**. "
            f"Per session ({ledger.calls_per_session} calls{cached_note}): **${per_session['total']:.6f}**. "
            f"Prices from `tools/pricing.yaml` ({per_call['tier']} tier).",
        ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Per-section token ledger for a prompt")
    parser.add_argument(
        "path", type=Path, help="spec (.yaml/.json) or a Converse request (.json with --converse)"
    )
    parser.add_argument("--converse", action="store_true", help="the file is a captured Converse request")
    parser.add_argument("--format", choices=("md", "json"), default="md")
    parser.add_argument("--budget", type=int, help="exit 1 when input tokens exceed this budget")
    parser.add_argument(
        "--live", action="store_true", help="also count the input with Bedrock CountTokens (free)"
    )
    args = parser.parse_args(argv)
    load_env()
    if args.live and not is_live():
        parser.error(
            "--live calls AWS (CountTokens is free but needs credentials); set PEL_LIVE=1 to confirm"
        )

    data = yaml.safe_load(args.path.read_text(encoding="utf-8"))
    if args.converse:
        ledger = ledger_from_converse(data, name=args.path.stem)
        request = data
    else:
        ledger = ledger_from_spec(data, args.path.parent)
        request = spec_to_converse(data, args.path.parent)
    if args.live:
        from tools.tokens import count_tokens_bedrock

        ledger.real_input_total = count_tokens_bedrock(request, ledger.model_id)
    print(json.dumps(ledger.to_dict(), indent=2) if args.format == "json" else format_markdown(ledger))
    if args.budget is not None and ledger.input_tokens > args.budget:
        print(f"over budget: {ledger.input_tokens} > {args.budget} input tokens")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

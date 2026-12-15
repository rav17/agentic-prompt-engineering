"""Compare prompt variants on a golden set: pass rate, tokens and estimated cost.

Offline (default): replays hand-written outputs from the dataset (``scripted[variant]``, else
``reference_output``) through ``FakeBedrockRuntime``, so token counts come from the real request each
variant would send. Quality
numbers in offline mode only show that the harness works; measure quality with ``--live``.

Live (opt-in, costs money): set ``PEL_LIVE=1`` and pass ``--live``. Calls Bedrock Converse with
``PEL_MODEL_ID`` (default ``global.anthropic.claude-sonnet-5-5``) and ``--max-tokens``.

Usage::

    python -m evals.run_evals evals/prompts/ticket_verbose.md evals/prompts/ticket_compact.md
    python -m evals.run_evals evals/prompts/ticket_compact.md \
        --dataset evals/datasets/ticket_triage.jsonl --format json
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from evals.judge import judge
from tools import live, live_budget
from tools.cost_model import bedrock_cost, sum_usage
from tools.live import load_env
from tools.mocks import FakeBedrockRuntime
from tools.tokens import approx_tokens

DEFAULT_DATASET = Path(__file__).parent / "datasets" / "ticket_triage.jsonl"
DEFAULT_MODEL = live.DEFAULT_MODEL_ID


@dataclass
class VariantResult:
    variant: str
    prompt_tokens: int
    cases: int
    passed: int
    usage: dict[str, int]
    cost_usd: float
    mode: str
    failures: list[dict[str, Any]] = field(default_factory=list)

    @property
    def pass_rate(self) -> float:
        return self.passed / self.cases if self.cases else 0.0


def load_dataset(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def build_request(system_prompt: str, user_input: str, model_id: str, max_tokens: int) -> dict[str, Any]:
    return {
        "modelId": model_id,
        "system": [{"text": system_prompt}],
        "messages": [{"role": "user", "content": [{"text": user_input}]}],
        "inferenceConfig": {"maxTokens": max_tokens, "temperature": 0},
    }


def run_variant(
    prompt_path: Path,
    dataset: list[dict[str, Any]],
    *,
    client: Any = None,
    model_id: str = DEFAULT_MODEL,
    max_tokens: int = 200,
) -> VariantResult:
    name = prompt_path.stem
    system_prompt = prompt_path.read_text(encoding="utf-8").strip()
    live = client is not None
    if not live:
        client = FakeBedrockRuntime()
        for case in dataset:
            client.reply_text(case.get("scripted", {}).get(name, case["reference_output"]))
    usages, failures, passed = [], [], 0
    for case in dataset:
        response = client.converse(**build_request(system_prompt, case["input"], model_id, max_tokens))
        text = "".join(b.get("text", "") for b in response["output"]["message"]["content"])
        usages.append(response["usage"])
        ok, reasons = judge(text, case.get("checks", {}))
        passed += ok
        if not ok:
            failures.append({"id": case["id"], "reasons": reasons, "output": text[:200]})
    usage = sum_usage(usages)
    return VariantResult(
        variant=name,
        prompt_tokens=approx_tokens(system_prompt),
        cases=len(dataset),
        passed=passed,
        usage=usage,
        cost_usd=bedrock_cost(model_id, usage)["total"],
        mode="live" if live else "offline replay",
        failures=failures,
    )


def format_markdown(results: list[VariantResult]) -> str:
    base = results[0]
    lines = [
        f"Mode: **{base.mode}** - token counts **{'real' if base.mode == 'live' else 'approx.'}**",
        "",
        "| Variant | System prompt tokens | Input tokens (all cases) | Pass rate | Est. cost | vs first |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in results:
        delta = (r.cost_usd - base.cost_usd) / base.cost_usd if base.cost_usd else 0.0
        lines.append(
            f"| {r.variant} | {r.prompt_tokens:,} | {r.usage['input']:,} | {r.pass_rate:.0%} "
            f"| ${r.cost_usd:.6f} | {delta:+.0%} |"
        )
    for r in results:
        for f in r.failures:
            lines.append(f"\n- {r.variant} / {f['id']}: {'; '.join(f['reasons'])}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare prompt variants on a golden set")
    parser.add_argument(
        "prompts", nargs="+", type=Path, help="system prompt files; the file stem is the variant"
    )
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument(
        "--live", action="store_true", help="call Bedrock (needs PEL_LIVE=1 and AWS credentials)"
    )
    parser.add_argument("--max-tokens", type=int, default=200)
    parser.add_argument("--min-pass-rate", type=float, default=0.0, help="exit 1 if any variant scores lower")
    parser.add_argument("--format", choices=("md", "json"), default="md")
    args = parser.parse_args(argv)

    load_env()
    model_id = live.model_id()
    client = None
    if args.live:
        if not live.is_live():
            parser.error("--live calls Bedrock and costs money; set PEL_LIVE=1 to confirm")
        client = live_budget.bedrock_runtime()
    dataset = load_dataset(args.dataset)
    results = [
        run_variant(p, dataset, client=client, model_id=model_id, max_tokens=args.max_tokens)
        for p in args.prompts
    ]
    if args.format == "json":
        print(json.dumps([{**asdict(r), "pass_rate": r.pass_rate} for r in results], indent=2))
    else:
        print(format_markdown(results))
    return 1 if any(r.pass_rate < args.min_pass_rate for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())

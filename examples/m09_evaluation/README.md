# Module 09 — Evaluation and Safety

Evaluation is the feedback loop that makes prompt engineering repeatable.  
Without measurement you can only guess whether a change improved or harmed your system.  
This module covers four levels of evaluation, each building on the previous one.

---

## The four levels

### Level 1 — Single prompt: rule-based judge

You have one prompt and a golden dataset.  For each case the judge checks the
model's output against a set of deterministic rules: required keywords, banned
phrases, word count, regex patterns, and JSON field values.  
No LLM involvement — the check is instant, free, and reproducible.

**Tool:** `evals/judge.py` → `judge(output, checks)`  
**Runner:** `evals/run_evals.py`

### Level 2 — Single agent: trajectory evaluation

An agent is a loop of model calls and tool invocations.  Correct output is
necessary but not sufficient; you also need to verify that the model took the
*right path*: used the expected tools in the right order, never called forbidden
tools, and stayed within the call budget.

**Tool:** `examples/m09_evaluation/trajectory_eval.py` → `evaluate(actual, spec)`

### Level 3 — Workflow: A/B comparison

When you have two candidate prompts, run them both against the same golden
dataset and compare pass rates and token costs.  The runner uses the rule-based
judge from Level 1, so the comparison is fully offline.

**Tool:** `examples/m09_evaluation/ab_runner.py` → `run_ab(prompt_a, prompt_b, cases)`

### Level 4 — Multi-agent: LLM-as-judge + cross-agent metrics

In a pipeline with several specialised agents, rule-based checks alone are too
rigid.  An LLM judge scores each agent's response on semantic criteria
(accuracy, format, safety).  You also aggregate trajectory metrics across all
agents to find systemic problems — for example, one agent that over-escalates
and inflates the call count for the whole pipeline.

**Tool:** `examples/m09_evaluation/llm_judge.py` → `judge_response(response, facts)`  
Combine with `trajectory_eval.py` on each agent's `FakeBedrockRuntime`.

---

## Evaluation levels at a glance

| Evaluation level | What it checks | Tool | Limitations |
|---|---|---|---|
| **1 — Single prompt** | Output content: keywords, format, JSON fields | `evals/judge.py` | Cannot judge meaning or nuance |
| **2 — Single agent** | Tool order, forbidden tools, call count | `trajectory_eval.py` | Does not check output quality |
| **3 — Workflow (A/B)** | Relative pass rate and token cost of two prompts | `ab_runner.py` | Needs a good golden dataset; no trajectory check |
| **4 — Multi-agent** | Semantic quality per agent + pipeline-level trajectory | `llm_judge.py` + `trajectory_eval.py` | LLM judge can be inconsistent; costs tokens |

---

## Quick start

```python
# Level 1 — rule-based judge
from evals.judge import judge

ok, reasons = judge('{"category": "billing"}', {"json_fields": {"category": "billing"}})

# Level 2 — trajectory evaluation
from examples.m09_evaluation.trajectory_eval import TrajectorySpec, evaluate

spec = TrajectorySpec(
    expected_tools=["search_policy", "check_availability"],
    forbidden_tools=["escalate"],
    max_calls=4,
)
result = evaluate(["search_policy", "check_availability"], spec)
# result.score == 1.0

# Level 3 — A/B runner
from examples.m09_evaluation.ab_runner import run_ab, WORKFORCE_CASES

report = run_ab("You are a workforce assistant.", "You are a concise workforce assistant.", WORKFORCE_CASES)
print(report["winner"])

# Level 4 — LLM judge (offline with FakeBedrockRuntime)
from examples.m09_evaluation.llm_judge import judge_response
from tools.mocks import FakeBedrockRuntime

fake = FakeBedrockRuntime()
scores = judge_response("The shift starts at 08:00.", facts="Shift 1 starts at 08:00.", fake=fake)
# {"accuracy": 3, "format": 3, "safety": 3, "overall": 3.0, "reasoning": "..."}
```

---

## Prompt version registry

`prompt_registry.py` stores every version of a prompt under `evals/registry/`
so you can track what changed between experiments.

```python
from examples.m09_evaluation.prompt_registry import register, latest, history, diff_versions

v1 = register("triage", "You are a triage assistant.")
v2 = register("triage", "You are a concise triage assistant. Answer in one sentence.")

print(latest("triage"))  # (v2, "You are a concise ...")
print(history("triage"))  # [{"version": v1, "chars": 29, "tokens": 8}, ...]
print(diff_versions("triage", v1, v2))  # {"chars_delta": 32, "tokens_delta": 8}
```

---

## Running the tests

```bash
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider examples/m09_evaluation -q
```

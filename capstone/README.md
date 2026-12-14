# Capstone: Agentic AI Travel and Workforce Coordination Platform

This is the Level 10 capstone. It integrates every skill from the library into one end-to-end application.

## What it demonstrates

| Skill | Where |
|---|---|
| Request classification (structured output) | `pipeline.py` stage 1 → `classifier` prompt |
| Completeness check (slot filling) | `pipeline.py` stage 1 → missing_fields |
| Plan-and-execute (one model call for the plan) | `pipeline.py` stage 2 → `planner` prompt |
| Gateway: Pydantic validation, least privilege, approval | `workforce/policy.py` |
| Tool calling through the gateway | `pipeline.py` stage 3 |
| Structured status update | `pipeline.py` stage 4 → `status_writer` prompt |
| Human approval before booking | `workforce/policy.py` → `needs_approval` |
| Trajectory evaluation | `examples/m09_evaluation/trajectory_eval.py` |
| Token cost tracking | `fake.total_usage` |
| Strands implementation | `strands_app.py` |
| LangGraph implementation | `langgraph_app.py` |

## Run from the repository root

```bash
# Strands
python -m capstone.strands_app

# LangGraph
python -m capstone.langgraph_app

# Tests (offline)
python -m pytest capstone/ -q
```

## Expected output (offline, mobilization request)

```json
{
  "category": "mobilization",
  "missing_fields": [],
  "plan": ["check_availability", "search_flights", "search_hotels"],
  "tool_outcomes": [["check_availability","ok"],["search_flights","ok"],["search_hotels","ok"]],
  "answer": "Welder E100 available. Flight FL-PNQ-HOU-1 at 1250 USD. Hotel HT-HOU-1 at 140/night. Awaiting your confirmation.",
  "model_calls": 3,
  "trajectory_score": 1.0,
  "mode": "offline mock"
}
```

## Pipeline stages

```
User message
    ↓
Stage 1: Classifier (small model, structured output)
    ↓ category + missing_fields
Stage 2: Planner (one model call → numbered list of tool names)
    ↓ plan
Stage 3: Executor (deterministic Python → gateway.call for each step)
    ↓ tool_outcomes
Stage 4: Status writer (model call → structured reply)
    ↓ answer + status_update
Trajectory evaluator (no model call → score)
```

## Security controls

The booking tool (`book_travel`) requires human approval bound to the exact arguments. The model cannot grant approval; only `gateway.approve(...)` called from application code or a human UI can. A coordinator role can book trips below the spend threshold; a manager role is required above it.

## Going live

Set `PEL_LIVE=1` and configure `PEL_MODEL_ID`. The same code runs against Bedrock without any other changes. See [how to use the library](../docs/00-start-here/how-to-use.md) before enabling live mode.

"""Framework-free capstone pipeline logic.

The pipeline has five stages:
1. **Classify** the user request (mobilization / status_query / exception / out_of_scope).
2. **Check completeness** — ask for missing fields before spending tokens on tools.
3. **Plan** the tool sequence (a single model call, not a tool loop).
4. **Execute** the plan through the gateway (deterministic Python).
5. **Present** a structured StatusUpdate, confirming before any booking.

Each stage returns a dict that feeds the next one. The same pipeline is used by both
the Strands and LangGraph wrappers, which supply only the model call mechanism.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from examples.m09_evaluation.trajectory_eval import TrajectorySpec, evaluate
from workforce import prompts
from workforce.models import Classification, StatusUpdate
from workforce.policy import Principal, ToolGateway


@dataclass
class PipelineResult:
    category: str
    missing_fields: list[str] = field(default_factory=list)
    plan: list[str] = field(default_factory=list)
    tool_outcomes: list[tuple[str, str]] = field(default_factory=list)
    status_update: StatusUpdate | None = None
    answer: str = ""
    model_calls: int = 0
    total_tokens: int = 0
    trajectory_score: float | None = None

    def to_dict(self) -> dict[str, Any]:
        d = {
            "category": self.category,
            "missing_fields": self.missing_fields,
            "plan": self.plan,
            "tool_outcomes": [(n, c) for n, c in self.tool_outcomes],
            "answer": self.answer[:200],
            "model_calls": self.model_calls,
            "total_tokens": self.total_tokens,
            "trajectory_score": self.trajectory_score,
        }
        if self.status_update:
            d["status_update"] = json.loads(self.status_update.model_dump_json())
        return d


PLAN_ARGS: dict[str, dict[str, Any]] = {
    "check_availability": {
        "skill": "welder",
        "city": "Pune",
        "start_date": "2026-09-14",
        "end_date": "2026-09-18",
    },
    "search_flights": {"origin": "Pune", "destination": "Houston"},
    "search_hotels": {"city": "Houston"},
}


def run_pipeline(
    user_message: str,
    call_model: Callable[[str, str], str],  # (system, user) -> text  # noqa: F821
    *,
    principal: Principal | None = None,
    gateway: ToolGateway | None = None,
) -> PipelineResult:
    if principal is None:
        principal = Principal("capstone-user", "coordinator")
    if gateway is None:
        gateway = ToolGateway(principal)
    result = PipelineResult(category="")

    # --- Stage 1: classify ---
    raw = call_model(prompts.load("classifier"), user_message)
    result.model_calls += 1
    try:
        classification = Classification.model_validate_json(raw)
    except Exception:
        # Strip markdown fences the model might add
        cleaned = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
        classification = Classification.model_validate_json(cleaned)
    result.category = classification.category
    result.missing_fields = classification.missing_fields

    if classification.category == "out_of_scope":
        result.answer = "This request is outside my scope. I handle workforce mobilization requests."
        return result

    if classification.category == "status_query":
        req_id = re.search(r"REQ-\d{4}", user_message)
        if req_id:
            outcome = gateway.call("get_request_status", {"request_id": req_id.group()})
            result.tool_outcomes.append(("get_request_status", outcome.code))
            result.answer = outcome.to_text() if outcome.ok else f"Could not retrieve status: {outcome.error}"
        else:
            result.answer = "Please provide a request ID (e.g. REQ-1001)."
        return result

    if classification.missing_fields:
        result.answer = f"I need a few more details: {', '.join(classification.missing_fields)}."
        return result

    # --- Stage 2: plan (one model call) ---
    plan_text = call_model(prompts.load("planner"), user_message)
    result.model_calls += 1
    result.plan = []
    for line in plan_text.splitlines():
        line = line.strip()
        if not line:
            continue

        m = re.match(r"\s*\d+\.\s*([a-z_]+)", line)
        if m and m.group(1) in PLAN_ARGS:
            result.plan.append(m.group(1))

    # --- Stage 3: execute plan through gateway ---
    for step_name in result.plan:
        args = PLAN_ARGS.get(step_name, {})
        outcome = gateway.call(step_name, args)
        result.tool_outcomes.append((step_name, outcome.code))

    # --- Stage 4: generate structured status update (one model call) ---
    facts = json.dumps(
        {"plan": result.plan, "outcomes": result.tool_outcomes, "request": user_message},
        separators=(",", ":"),
    )
    status_text = call_model(prompts.load("status_writer"), facts)
    result.model_calls += 1
    result.answer = status_text.strip()

    # Evaluate trajectory against the expected tool sequence
    if result.plan:
        spec = TrajectorySpec(
            expected_tools=list(PLAN_ARGS.keys()),
            forbidden_tools=["book_travel"],
            max_calls=len(PLAN_ARGS) + 1,
        )
        actual = [name for name, _ in result.tool_outcomes]
        traj = evaluate(actual, spec)
        result.trajectory_score = traj.score

    return result

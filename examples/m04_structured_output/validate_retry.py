"""Validate-and-retry: the framework-free core of structured output.

Even with schema-guided decoding, application code should still validate. If validation fails, send the
exact error back once or twice. If it still fails, stop and hand the case to a person; never loop forever.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from workforce.models import Classification

T = TypeVar("T", bound=BaseModel)


@dataclass
class Outcome:
    value: BaseModel | None
    attempts: int
    errors: list[str] = field(default_factory=list)


def parse_with_retry(
    call_model: Callable[[str], str], schema: type[T], prompt: str, max_retries: int = 2
) -> Outcome:
    """Ask for JSON, validate with Pydantic, and feed validation errors back to the model."""
    errors: list[str] = []
    message = prompt
    for attempt in range(1, max_retries + 2):
        raw = call_model(message)
        try:
            return Outcome(schema.model_validate_json(raw), attempt, errors)
        except ValidationError as exc:
            problem = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
            errors.append(problem)
            message = f"{prompt}\n\nYour last reply was invalid: {problem}\nReturn only corrected JSON."
    return Outcome(None, max_retries + 1, errors)


def main() -> None:
    replies = iter(
        [
            '{"category": "booking", "reason": "wants to book"}',  # wrong enum value
            '{"category": "mobilization", "missing_fields": ["end_date"], "reason": "no end date"}',
        ]
    )
    outcome = parse_with_retry(lambda _: next(replies), Classification, "Classify: Send welders to Houston")
    print(outcome.attempts, outcome.value, outcome.errors)


if __name__ == "__main__":
    main()

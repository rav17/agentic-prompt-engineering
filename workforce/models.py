"""Pydantic models: tool argument schemas and structured agent outputs.

Two kinds live here:

* ``*Args`` models describe what a tool accepts. The gateway validates every call against them before any
  business code runs, so a model that invents a field or sends a bad date gets a clear error to fix.
* ``Classification``, ``MobilizationRequest`` and ``StatusUpdate`` describe what an agent returns to the
  application. Structured output turns free text into data that downstream code can trust.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _Strict(BaseModel):
    """Reject unknown fields so a hallucinated argument is an error, not silently ignored."""

    model_config = ConfigDict(extra="forbid")


class AvailabilityArgs(_Strict):
    skill: str = Field(description="Skill needed, lower case, e.g. 'welder'.")
    city: str = Field(description="City the employees would travel FROM (their home city).")
    start_date: date = Field(description="First day of work, ISO format YYYY-MM-DD.")
    end_date: date = Field(description="Last day of work, ISO format YYYY-MM-DD.")

    @model_validator(mode="after")
    def _ordered(self) -> AvailabilityArgs:
        if self.end_date < self.start_date:
            raise ValueError("end_date must not be before start_date")
        return self


class FlightArgs(_Strict):
    origin: str = Field(description="Departure city.")
    destination: str = Field(description="Arrival city.")


class HotelArgs(_Strict):
    city: str = Field(description="City to stay in.")


class BookArgs(_Strict):
    employee_ids: list[str] = Field(min_length=1, max_length=20, description="IDs such as 'E100'.")
    flight_id: str = Field(description="ID returned by search_flights.")
    hotel_id: str = Field(description="ID returned by search_hotels.")
    nights: int = Field(ge=1, le=60, description="Number of hotel nights.")


class StatusArgs(_Strict):
    request_id: str = Field(pattern=r"^REQ-\d{4}$", description="Request ID like 'REQ-1001'.")


class EscalateArgs(_Strict):
    request_id: str = Field(pattern=r"^REQ-\d{4}$", description="Request ID like 'REQ-1001'.")
    reason: str = Field(min_length=5, max_length=300, description="Why a human must step in.")
    severity: Literal["low", "medium", "high"] = "medium"


class SearchPolicyArgs(_Strict):
    query: str = Field(min_length=3, max_length=200, description="What policy question to look up.")


class Classification(BaseModel):
    """First-step routing result: what kind of request is this, and what is missing?"""

    category: Literal["mobilization", "status_query", "exception", "out_of_scope"]
    missing_fields: list[str] = Field(
        default_factory=list, description="Required details the user has not given."
    )
    reason: str = Field(max_length=200)


class MobilizationRequest(_Strict):
    """A fully specified request. Built only after every required field is known."""

    skill: str = Field(min_length=2, max_length=40)
    headcount: int = Field(ge=1, le=20)
    origin_city: str = Field(min_length=2, max_length=60)
    destination_city: str = Field(min_length=2, max_length=60)
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def _ordered(self) -> MobilizationRequest:
        if self.end_date < self.start_date:
            raise ValueError("end_date must not be before start_date")
        return self


class StatusUpdate(BaseModel):
    """What the platform sends to the requester. Short by design: it also feeds downstream agents."""

    request_id: str
    state: Literal["needs_info", "planned", "awaiting_approval", "travel_booked", "escalated"]
    summary: str = Field(max_length=280)
    next_action: str = Field(max_length=160)
    needs_human: bool = False

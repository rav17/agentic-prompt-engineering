"""Plain-Python business tools. No framework imports, no LLM.

These functions are the *application side* of tool calling. A model only ever asks for one of them by name
with some arguments; the :class:`workforce.policy.ToolGateway` validates the request and decides whether to
run it. Keeping them framework-free means Strands and LangGraph wrap the very same code.
"""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass, field
from typing import Any

from workforce import data
from workforce.models import (
    AvailabilityArgs,
    BookArgs,
    EscalateArgs,
    FlightArgs,
    HotelArgs,
    SearchPolicyArgs,
    StatusArgs,
)


class ToolInputError(ValueError):
    """The arguments were well-formed but name something that does not exist or break a rule.

    The message is written for the *model*: it says what to change, so the agent can retry correctly.
    """


def _norm(text: str) -> str:
    return text.strip().lower()


def trip_cost(flight_id: str, hotel_id: str, travelers: int, nights: int) -> int:
    """Total USD for ``travelers`` people: one flight each plus ``nights`` hotel nights each."""
    flight = next((f for f in data.FLIGHTS if f["id"] == flight_id), None)
    hotel = next((h for h in data.HOTELS if h["id"] == hotel_id), None)
    if flight is None:
        raise ToolInputError(
            f"Unknown flight_id '{flight_id}'. Call search_flights and use an id it returned."
        )
    if hotel is None:
        raise ToolInputError(f"Unknown hotel_id '{hotel_id}'. Call search_hotels and use an id it returned.")
    return travelers * (flight["price"] + hotel["nightly_rate"] * nights)


@dataclass
class WorkforceBackend:
    """In-memory stand-in for the HR, travel and ticketing systems. One instance per test or session."""

    bookings: list[dict[str, Any]] = field(default_factory=list)
    escalations: list[dict[str, Any]] = field(default_factory=list)
    _booking_ids: Any = field(default_factory=lambda: itertools.count(1), repr=False)
    _ticket_ids: Any = field(default_factory=lambda: itertools.count(1), repr=False)

    # --- read-only tools -------------------------------------------------------------------------
    def check_availability(self, a: AvailabilityArgs) -> dict[str, Any]:
        """Employees with the skill, based in the city, free on every day of the window."""
        days = {
            a.start_date.fromordinal(o).isoformat()
            for o in range(a.start_date.toordinal(), a.end_date.toordinal() + 1)
        }
        people = [
            {"id": e["id"], "name": e["name"]}
            for e in data.EMPLOYEES
            if _norm(a.skill) in e["skills"]
            and _norm(e["home_city"]) == _norm(a.city)
            and not days & set(e["unavailable"])
        ]
        return {"available": people, "count": len(people)}

    def search_flights(self, a: FlightArgs) -> dict[str, Any]:
        found = [
            {k: f[k] for k in ("id", "price", "stops")}
            for f in data.FLIGHTS
            if _norm(f["origin"]) == _norm(a.origin) and _norm(f["destination"]) == _norm(a.destination)
        ]
        if not found:
            raise ToolInputError(
                f"No flights from {a.origin} to {a.destination}. "
                "Check the city names or escalate if the route is real."
            )
        return {"flights": sorted(found, key=lambda f: f["price"])}

    def search_hotels(self, a: HotelArgs) -> dict[str, Any]:
        found = [
            {k: h[k] for k in ("id", "name", "nightly_rate")}
            for h in data.HOTELS
            if _norm(h["city"]) == _norm(a.city)
        ]
        if not found:
            raise ToolInputError(f"No hotels listed in {a.city}.")
        return {"hotels": sorted(found, key=lambda h: h["nightly_rate"])}

    def get_request_status(self, a: StatusArgs) -> dict[str, Any]:
        record = data.REQUESTS.get(a.request_id)
        if record is None:
            raise ToolInputError(f"{a.request_id} does not exist. Ask the user to confirm the request ID.")
        return {"request_id": a.request_id, **record}

    def search_policy(self, a: SearchPolicyArgs) -> dict[str, Any]:
        """Tiny keyword retriever. A real system would call a Bedrock Knowledge Base here."""
        words = set(re.findall(r"[a-z]+", a.query.lower())) - {
            "the",
            "a",
            "is",
            "for",
            "of",
            "to",
            "do",
            "we",
        }
        scored = []
        for doc in data.POLICY_SNIPPETS:
            hay = set(re.findall(r"[a-z]+", (doc["title"] + " " + doc["text"]).lower()))
            score = len(words & hay) / max(len(words), 1)
            scored.append((score, doc))
        top = [
            {"id": d["id"], "title": d["title"], "text": d["text"], "score": round(s, 2)}
            for s, d in sorted(scored, key=lambda x: -x[0])[:3]
            if s >= 0.2  # drop weak matches: irrelevant context costs tokens and distracts the model
        ]
        return {"matches": top}

    # --- write tools -----------------------------------------------------------------------------
    def book_travel(self, a: BookArgs) -> dict[str, Any]:
        """Create a booking. Sensitive: the gateway requires an approval first."""
        ids = {e["id"] for e in data.EMPLOYEES}
        unknown = [i for i in a.employee_ids if i not in ids]
        if unknown:
            raise ToolInputError(f"Unknown employee ids: {unknown}. Use ids from check_availability.")
        total = trip_cost(a.flight_id, a.hotel_id, len(a.employee_ids), a.nights)
        booking = {"booking_id": f"BK-{next(self._booking_ids):04d}", "total_usd": total, **a.model_dump()}
        self.bookings.append(booking)
        return booking

    def escalate_exception(self, a: EscalateArgs) -> dict[str, Any]:
        ticket = {"ticket_id": f"ESC-{next(self._ticket_ids):04d}", **a.model_dump()}
        self.escalations.append(ticket)
        return ticket

"""Synthetic data for the workforce and travel domain used by every new framework example.

Everything here is invented. The same data feeds the Strands and LangGraph examples, the evals and the
capstone, so the two frameworks always work on identical facts.
"""

from __future__ import annotations

from typing import Any

# Dates inside "unavailable" are ISO days when the person cannot travel.
EMPLOYEES: list[dict[str, Any]] = [
    {"id": "E100", "name": "Priya Nair", "skills": ["welder"], "home_city": "Pune", "unavailable": []},
    {"id": "E101", "name": "Tom Becker", "skills": ["welder"], "home_city": "Pune", "unavailable": []},
    {
        "id": "E102",
        "name": "Ana Souza",
        "skills": ["welder", "safety-lead"],
        "home_city": "Pune",
        "unavailable": ["2026-09-16"],
    },
    {"id": "E200", "name": "Li Wei", "skills": ["electrician"], "home_city": "Chennai", "unavailable": []},
    {"id": "E201", "name": "Omar Haddad", "skills": ["electrician"], "home_city": "Pune", "unavailable": []},
    {
        "id": "E300",
        "name": "Sara Lindqvist",
        "skills": ["crane-operator"],
        "home_city": "Pune",
        "unavailable": [],
    },
]

# flight_id -> option. Prices are in USD whole dollars to keep the examples readable.
FLIGHTS: list[dict[str, Any]] = [
    {"id": "FL-PNQ-HOU-1", "origin": "Pune", "destination": "Houston", "price": 1250, "stops": 1},
    {"id": "FL-PNQ-HOU-2", "origin": "Pune", "destination": "Houston", "price": 1890, "stops": 0},
    {"id": "FL-PNQ-DEN-1", "origin": "Pune", "destination": "Denver", "price": 1420, "stops": 1},
    {"id": "FL-MAA-HOU-1", "origin": "Chennai", "destination": "Houston", "price": 1310, "stops": 1},
]

HOTELS: list[dict[str, Any]] = [
    {"id": "HT-HOU-1", "city": "Houston", "nightly_rate": 140, "name": "Gulf Business Inn"},
    {"id": "HT-HOU-2", "city": "Houston", "nightly_rate": 210, "name": "Downtown Grand"},
    {"id": "HT-DEN-1", "city": "Denver", "nightly_rate": 165, "name": "Front Range Suites"},
]

# Existing requests the status and escalation tools can look up.
REQUESTS: dict[str, dict[str, Any]] = {
    "REQ-1001": {
        "state": "travel_booked",
        "summary": "2 welders to Houston, 2026-09-14 to 2026-09-18",
        "owner": "ops-team-a",
    },
    "REQ-1002": {
        "state": "waiting_for_availability",
        "summary": "1 crane operator to Denver, 2026-10-02 to 2026-10-04",
        "owner": "ops-team-b",
    },
}

# Spend above this needs a human manager to approve the booking.
APPROVAL_THRESHOLD_USD = 3000

# Policy knowledge a RAG example can retrieve instead of pasting into the system prompt.
POLICY_SNIPPETS: list[dict[str, str]] = [
    {
        "id": "POL-1",
        "title": "Booking approval",
        "text": "Any trip with total cost above 3000 USD needs written manager approval before booking.",
    },
    {
        "id": "POL-2",
        "title": "Flight class",
        "text": "Employees travel economy class. Business class needs a director exception.",
    },
    {
        "id": "POL-3",
        "title": "Safety lead",
        "text": "Crews of four or more welders must include one employee holding the safety-lead skill.",
    },
    {
        "id": "POL-4",
        "title": "Hotel limits",
        "text": "Hotel rates above 200 USD per night need a documented reason.",
    },
    {
        "id": "POL-5",
        "title": "Lunch menu",
        "text": "The canteen serves vegetarian options on Fridays.",
    },
]

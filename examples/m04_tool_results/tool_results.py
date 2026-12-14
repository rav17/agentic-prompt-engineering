"""Tool results that fit in context: preview, next-page cursor and errors that steer.

Two read-only tools over a small in-memory ticket list. Nothing here calls a model or a network.
The point is the shape of what the tools return to an agent:

* a short page, never the whole table
* a count of what was left out and the exact way to get it
* a cursor the model passes back unchanged
* errors that say what was wrong and what a valid call looks like
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

STATUSES = ("open", "waiting", "closed")
DEFAULT_LIMIT = 5
MAX_LIMIT = 10
PREVIEW_CHARS = 120


class ToolInputError(ValueError):
    """The call was well formed but the arguments are wrong. The message is shown to the model."""


def _make_tickets() -> list[dict[str, str]]:
    subjects = [
        "Late delivery",
        "Wrong size",
        "Damaged box",
        "Refund status",
        "Address change",
        "Missing item",
    ]
    tickets = []
    for i in range(36):
        status = STATUSES[i % 3]
        subject = subjects[i % len(subjects)]
        body = (
            f"Customer wrote about '{subject.lower()}'. "
            + "They attached photos, the carrier tracking history and three earlier messages. " * 6
        )
        tickets.append({"id": f"T-{1000 + i}", "status": status, "subject": subject, "body": body})
    return tickets


TICKETS = _make_tickets()


def _parse_cursor(cursor: str | None) -> int:
    if cursor is None:
        return 0
    prefix, _, number = cursor.partition(":")
    if prefix != "p" or not number.isdigit():
        raise ToolInputError(
            f"cursor '{cursor}' is not valid. Pass next_cursor exactly as returned, "
            "or omit cursor to start from the first page."
        )
    return int(number)


def search_tickets(status: str, limit: int = DEFAULT_LIMIT, cursor: str | None = None) -> str:
    """List support tickets with one status, one short page at a time."""
    if status not in STATUSES:
        raise ToolInputError(f"status must be one of {', '.join(STATUSES)}, got '{status}'.")
    if limit < 1:
        raise ToolInputError("limit must be 1 or more.")
    limit = min(limit, MAX_LIMIT)  # clamp quietly; the footer reports what was returned
    start = _parse_cursor(cursor)
    matches = [t for t in TICKETS if t["status"] == status]
    if start > len(matches):
        raise ToolInputError(f"cursor is past the end. There are {len(matches)} {status} tickets.")
    page = matches[start : start + limit]
    lines = [f"{t['id']} | {t['subject']}" for t in page]
    end = start + len(page)
    if end < len(matches):
        footer = (
            f"Showing {start + 1}-{end} of {len(matches)} {status} tickets. "
            f'More: call search_tickets again with cursor="p:{end}". '
            "To read one ticket, call get_ticket with its id."
        )
    else:
        footer = f"Showing {start + 1}-{end} of {len(matches)} {status} tickets. No more pages."
    return "\n".join([*lines, footer]) if page else footer


def get_ticket(ticket_id: str, offset: int = 0) -> str:
    """Read one ticket. The body is returned in previews of PREVIEW_CHARS characters."""
    ticket = next((t for t in TICKETS if t["id"] == ticket_id), None)
    if ticket is None:
        raise ToolInputError(
            f"no ticket '{ticket_id}'. Ticket ids look like 'T-1003'. Use search_tickets to find ids."
        )
    body = ticket["body"]
    if offset < 0 or offset > len(body):
        raise ToolInputError(f"offset must be between 0 and {len(body)}, got {offset}.")
    chunk = body[offset : offset + PREVIEW_CHARS]
    end = offset + len(chunk)
    head = f"{ticket['id']} | {ticket['status']} | {ticket['subject']}\n{chunk}"
    if end < len(body):
        return f"{head}\n[truncated: {len(body) - end} more characters. Call get_ticket with offset={end}.]"
    return f"{head}\n[end of ticket]"


TOOLS: dict[str, Callable[..., str]] = {"search_tickets": search_tickets, "get_ticket": get_ticket}


def call_tool(name: str, **kwargs: object) -> str:
    """Run one tool. Every failure becomes a result string the model can act on."""
    tool = TOOLS.get(name)
    if tool is None:
        return f"error: unknown tool '{name}'. Available tools: {', '.join(sorted(TOOLS))}."
    try:
        return tool(**kwargs)
    except ToolInputError as exc:
        return f"error: {exc}"
    except TypeError as exc:  # wrong or missing argument names
        return f"error: bad arguments for {name}: {exc}. Check the tool description."


@dataclass
class Dump:
    """What a naive tool would return: every ticket with its full body."""

    text: str

    @classmethod
    def of_status(cls, status: str) -> Dump:
        rows = [f"{t['id']} | {t['subject']} | {t['body']}" for t in TICKETS if t["status"] == status]
        return cls("\n".join(rows))


def main() -> None:
    cursor: str | None = None
    for page_number in range(1, 4):
        result = call_tool("search_tickets", status="open", limit=3, cursor=cursor)
        print(f"--- page {page_number} ---\n{result}")
        if "No more pages" in result:
            break
        cursor = result.rsplit('cursor="', 1)[1].split('"', 1)[0]
    print("--- one ticket ---")
    print(call_tool("get_ticket", ticket_id="T-1000"))
    print("--- steering error ---")
    print(call_tool("search_tickets", status="pending"))


if __name__ == "__main__":
    main()

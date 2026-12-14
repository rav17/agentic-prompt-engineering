from examples.m04_tool_results.tool_results import MAX_LIMIT, Dump, call_tool
from tools.tokens import approx_tokens


def _ids(result: str) -> list[str]:
    return [line.split(" | ")[0] for line in result.splitlines() if line.startswith("T-")]


def _cursor(result: str) -> str:
    return result.rsplit('cursor="', 1)[1].split('"', 1)[0]


def test_first_page_is_short_and_says_how_to_get_more():
    result = call_tool("search_tickets", status="open", limit=3)

    assert len(_ids(result)) == 3
    assert "Showing 1-3 of 12 open tickets" in result
    assert 'cursor="p:3"' in result


def test_following_the_cursor_walks_every_ticket_once():
    seen: list[str] = []
    cursor = None
    for _ in range(10):
        result = call_tool("search_tickets", status="closed", limit=3, cursor=cursor)
        seen += _ids(result)
        if "No more pages" in result:
            break
        cursor = _cursor(result)

    assert len(seen) == 12
    assert len(set(seen)) == 12


def test_limit_is_clamped_to_the_maximum():
    result = call_tool("search_tickets", status="waiting", limit=500)

    assert len(_ids(result)) == MAX_LIMIT
    assert 'cursor="p:10"' in result


def test_unknown_status_error_lists_valid_values():
    result = call_tool("search_tickets", status="pending")

    assert result.startswith("error: status must be one of open, waiting, closed")


def test_bad_cursor_error_says_to_pass_it_back_unchanged():
    result = call_tool("search_tickets", status="open", cursor="7")

    assert result.startswith("error: cursor '7' is not valid")
    assert "exactly as returned" in result


def test_get_ticket_returns_a_preview_with_the_next_offset():
    first = call_tool("get_ticket", ticket_id="T-1000")
    assert "[truncated:" in first
    offset = int(first.rsplit("offset=", 1)[1].rstrip(".]"))

    second = call_tool("get_ticket", ticket_id="T-1000", offset=offset)
    assert second != first
    assert len(first) < 300


def test_unknown_ticket_and_wrong_argument_name_both_steer():
    assert "Ticket ids look like 'T-1003'" in call_tool("get_ticket", ticket_id="1003")
    assert call_tool("get_ticket", id="T-1000").startswith("error: bad arguments for get_ticket")
    assert "Available tools: get_ticket, search_tickets" in call_tool("delete_ticket")


def test_a_page_costs_far_fewer_tokens_than_a_full_dump():
    page = call_tool("search_tickets", status="open", limit=5)
    dump = Dump.of_status("open").text

    assert approx_tokens(page) * 10 < approx_tokens(dump)

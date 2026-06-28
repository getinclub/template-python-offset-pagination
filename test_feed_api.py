"""CI grader — validates cursor-based pagination in feed_api.py."""

import inspect

import pytest

from feed_api import get_feed_page
from query_monitor import simulate_pagination


def test_function_accepts_cursor_parameter():
    sig = inspect.signature(get_feed_page)
    params = list(sig.parameters.keys())
    assert "cursor" in params or "last_seen_id" in params, (
        "Function should accept a 'cursor' or 'last_seen_id' parameter "
        "instead of 'page_number'."
    )
    assert "page_number" not in params, (
        "Remove page_number — use cursor-based (keyset) pagination."
    )


def test_first_page_no_offset():
    sig = inspect.signature(get_feed_page)
    param = "cursor" if "cursor" in sig.parameters else "last_seen_id"
    result = get_feed_page(**{param: None})

    assert "OFFSET" not in result.get("query", "").upper(), (
        "First page must not use OFFSET."
    )
    assert result["rows_scanned"] == 20, (
        "First page should only scan 20 rows. Did you remove the OFFSET logic?"
    )
    assert result["latency_ms"] < 10, "First page latency should be near instant."


def test_deep_page_uses_where_not_offset():
    sig = inspect.signature(get_feed_page)
    param = "cursor" if "cursor" in sig.parameters else "last_seen_id"
    result = get_feed_page(**{param: 100_000})

    query = result.get("query", "").upper()
    assert "OFFSET" not in query, (
        f"Deep page still uses OFFSET. Use `WHERE id < cursor` instead.\nQuery: {result.get('query')}"
    )
    assert "WHERE" in query and "ID" in query, (
        "Deep page must use a WHERE id < cursor clause for index seek."
    )
    assert result["rows_scanned"] == 20, (
        f"Deep page scanned {result['rows_scanned']} rows. "
        "Cursor pagination should scan exactly 20 rows."
    )
    assert result["latency_ms"] < 10, (
        f"Deep page latency is {result['latency_ms']}ms. "
        "Cursor-based pagination should be O(1) and take < 10ms regardless of depth."
    )


def test_pagination_simulation_passes():
    result = simulate_pagination(get_feed_page)
    combined = "\n\n".join(r.report for r in result.reports)
    assert result.success, f"Pagination simulation failed.\n\n{combined}\n\n{result.summary}"


def test_pagination_report_on_pass():
    result = simulate_pagination(get_feed_page)
    assert "✅ PAGINATION OPTIMIZED" in result.summary or all(
        "✅ DATABASE HEALTHY" in r.report for r in result.reports
    )

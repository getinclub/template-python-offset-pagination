"""
Query Execution Plan & Latency Monitor — simulates shallow vs deep pagination.
Used by CI; no real database required.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

TIMEOUT_MS = 3000


@dataclass
class QueryReport:
    label: str
    request: str
    query: str
    rows_scanned: int
    rows_returned: int
    latency_ms: float
    plan: str
    healthy: bool
    report: str


@dataclass
class PaginationSimResult:
    reports: list[QueryReport]
    success: bool
    summary: str


def _format_report(
    *,
    label: str,
    request: str,
    query: str,
    rows_scanned: int,
    latency_ms: float,
    plan: str,
) -> QueryReport:
    healthy = rows_scanned <= 20 and latency_ms < 10
    timeout = latency_ms >= TIMEOUT_MS

    lines = [
        f"🔍 {label}",
        "",
        f"Request: {request}",
        f"Query: {query}",
        "",
        "📊 EXECUTION PLAN:",
    ]

    if "OFFSET" in query.upper():
        discarded = max(rows_scanned - 20, 0)
        lines.append("-> Index Scan Backward on posts")
        lines.append(f"-> Rows Scanned & Discarded: {discarded:,}")
        lines.append("-> Rows Returned: 20")
    else:
        lines.append(f"-> {plan}")
        lines.append(f"-> Rows Scanned: {rows_scanned}")
        lines.append("-> Rows Returned: 20")

    lines.append("")
    icon = "⚡" if healthy else "🐢"
    lines.append(f"⏱️ LATENCY: {latency_ms:,.0f} ms {icon}")

    if healthy:
        lines.append("✅ DATABASE HEALTHY: Deep pagination resolved. Constant O(1) performance.")
    elif timeout:
        lines.append("❌ DATABASE OVERLOADED: Query exceeded 3000ms timeout threshold.")
    else:
        lines.append("❌ SLOW QUERY: Pagination still scanning too many rows.")

    return QueryReport(
        label=label,
        request=request,
        query=query,
        rows_scanned=rows_scanned,
        rows_returned=20,
        latency_ms=latency_ms,
        plan=plan,
        healthy=healthy,
        report="\n".join(lines),
    )


def simulate_pagination(get_feed_page: Callable[..., dict]) -> PaginationSimResult:
    """Simulate page 1, page 100, and deep scroll (page 5000 or cursor)."""
    import inspect

    sig = inspect.signature(get_feed_page)
    params = list(sig.parameters.keys())
    uses_cursor = "cursor" in params or "last_seen_id" in params

    reports: list[QueryReport] = []

    if uses_cursor:
        cursor_param = "cursor" if "cursor" in params else "last_seen_id"

        first = get_feed_page(**{cursor_param: None})
        reports.append(
            _format_report(
                label="Simulating User Scroll (First Page)...",
                request="GET /api/feed",
                query=first.get("query", ""),
                rows_scanned=first["rows_scanned"],
                latency_ms=first["latency_ms"],
                plan=first.get("plan", "Index Seek on posts (Primary Key)"),
            ),
        )

        mid = get_feed_page(**{cursor_param: 9980})
        reports.append(
            _format_report(
                label="Simulating User Scroll (Mid Feed)...",
                request="GET /api/feed?cursor=9980",
                query=mid.get("query", ""),
                rows_scanned=mid["rows_scanned"],
                latency_ms=mid["latency_ms"],
                plan=mid.get("plan", "Index Seek on posts (Primary Key)"),
            ),
        )

        deep = get_feed_page(**{cursor_param: 100_000})
        reports.append(
            _format_report(
                label="Simulating User Scroll (Using Cursor from last post)...",
                request="GET /api/feed?cursor=100000",
                query=deep.get("query", ""),
                rows_scanned=deep["rows_scanned"],
                latency_ms=deep["latency_ms"],
                plan=deep.get("plan", "Index Seek on posts (Primary Key)"),
            ),
        )
    else:
        for page, label in [
            (1, "Simulating User Scroll (Page 1)..."),
            (100, "Simulating User Scroll (Page 100)..."),
            (5000, "Simulating User Scroll (Page 5000)..."),
        ]:
            result = get_feed_page(page)
            reports.append(
                _format_report(
                    label=label,
                    request=f"GET /api/feed?page={page}",
                    query=result.get("query", ""),
                    rows_scanned=result["rows_scanned"],
                    latency_ms=result["latency_ms"],
                    plan=result.get("plan", "Index Scan Backward on posts"),
                ),
            )

    success = all(r.healthy for r in reports)
    if success:
        summary = (
            "✅ PAGINATION OPTIMIZED: All pages use index seeks — "
            "4ms latency at any scroll depth."
        )
    else:
        summary = (
            "❌ OFFSET TRAP ACTIVE: Deep pages scan thousands of rows — "
            "database CPU pinned, API timing out."
        )

    return PaginationSimResult(reports=reports, success=success, summary=summary)

"""
The Offset Pagination Trap — fix feed pagination to use cursor-based keyset seeks.

Edit get_feed_page() only. Do not modify mock infrastructure below.
"""

# ── Mock database (DO NOT MODIFY) ──────────────────────────────────────────────


class MockDB:
    def execute(self, query: str) -> dict:
        """Simulates query execution time based on OFFSET vs index seek."""
        if "OFFSET" in query.upper():
            offset_val = int(query.upper().split("OFFSET ")[1].split()[0])
            latency_ms = (offset_val / 100_000) * 4200
            return {
                "status": "success",
                "query": query,
                "rows_scanned": offset_val + 20,
                "latency_ms": latency_ms,
                "plan": "Index Scan Backward on posts (discarding rows via OFFSET)",
            }

        return {
            "status": "success",
            "query": query,
            "rows_scanned": 20,
            "latency_ms": 4,
            "plan": "Index Seek on posts (Primary Key)",
        }


db = MockDB()

# ── YOUR FIX ─────────────────────────────────────────────────────────────────


def get_feed_page(page_number: int) -> dict:
    """
    Fetches a page of posts.
    Frontend passes page_number (e.g., 1, 2, 3... 5000).
    """
    limit = 20
    offset = (page_number - 1) * limit

    # 🚨 BUG: OFFSET forces the DB to scan and discard 'offset' rows!
    query = f"SELECT * FROM posts ORDER BY id DESC LIMIT {limit} OFFSET {offset}"

    return db.execute(query)

# Challenge: The Offset Pagination Trap

Welcome to your GetIn Club Sandbox!

## Datadog — `SLOW_QUERY_DETECTED` on `/api/feed`

**SRE Team:** `SELECT * FROM posts ORDER BY id DESC LIMIT 20 OFFSET 100000` takes **4.2 seconds**. Database CPU at **90%**. One user on page 5000 is timing out the cluster.

**Root cause:** `OFFSET` is **O(N)** — the DB reads and discards every skipped row.

---

## The trap

```python
offset = (page_number - 1) * limit
query = f"... LIMIT {limit} OFFSET {offset}"  # 🚨 99,980 rows scanned & thrown away
```

Works fine on page 1 in dev. Destroys production at depth.

---

## Your task

Refactor **`get_feed_page()`** in `feed_api.py` to **cursor-based (keyset) pagination**:

1. Change the signature to **`get_feed_page(cursor: int | None = None)`** (or `last_seen_id`).
2. **First page** (`cursor=None`): `SELECT * FROM posts ORDER BY id DESC LIMIT 20`
3. **Next pages**: `SELECT * FROM posts WHERE id < {cursor} ORDER BY id DESC LIMIT 20`
4. **Remove all `OFFSET` usage.**

**Hint:**

```python
def get_feed_page(cursor: int | None = None) -> dict:
    limit = 20
    if cursor is None:
        query = f"SELECT * FROM posts ORDER BY id DESC LIMIT {limit}"
    else:
        query = f"SELECT * FROM posts WHERE id < {cursor} ORDER BY id DESC LIMIT {limit}"
    return db.execute(query)
```

Do **not** modify `MockDB` or `db`.

---

## Expected monitor (after fix)

```text
Request: GET /api/feed?cursor=100000
Query: SELECT * FROM posts WHERE id < 100000 ORDER BY id DESC LIMIT 20

-> Index Seek on posts (Primary Key)
-> Rows Scanned: 20

⏱️ LATENCY: 4 ms ⚡
✅ DATABASE HEALTHY
```

---

## Local setup

```bash
pip install -r requirements.txt
pytest -v
```

---

## Workflow

1. Fix `get_feed_page()` in `feed_api.py`.
2. Run `pytest -v`.
3. Commit, push, open a PR against `main`.

## Push as GitHub template

Repo name: **`template-python-offset-pagination`**

Enable **Settings → Template repository** after pushing to your org.

---

## Book vs Prod

| Book | Prod |
|------|------|
| Paginate with `LIMIT` + `OFFSET` | Deep `OFFSET` scans N rows — use `WHERE id < cursor` index seek |

## Want the full sprint?

Step up to **High-Scale Feed Architecture** — real-time inserts, deleted-post cursors, and denormalized read models.

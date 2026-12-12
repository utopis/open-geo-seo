"""Cron script: crawl newly cited URLs with polite delays into crawled_pages.

Usage: uv run python -m app.cron.cited_crawl
"""

from __future__ import annotations

import asyncio
import json
import sys

from app.connectors.content_fetcher import fetch_url_content, upsert_crawled_page
from app.db import get_db


async def crawl_uncrawled_citations(limit: int = 10, delay_seconds: float = 2.0) -> dict[str, int]:
    db = get_db()
    brands = db.fetchall("SELECT domains_json, is_primary FROM brands")
    own_domains = {d for b in brands if b["is_primary"] for d in json.loads(b["domains_json"] or "[]")}
    comp_domains = {d for b in brands if not b["is_primary"] for d in json.loads(b["domains_json"] or "[]")}

    rows = db.fetchall(
        """
        SELECT c.url, COUNT(*) AS cite_count
        FROM citations c
        LEFT JOIN crawled_pages cp ON cp.url = c.url
        WHERE cp.url IS NULL AND c.is_own_domain = FALSE
        GROUP BY c.url
        ORDER BY cite_count DESC
        LIMIT ?
        """,
        [limit],
    )

    crawled = 0
    failed = 0
    for idx, row in enumerate(rows):
        if idx > 0:
            await asyncio.sleep(delay_seconds)
        try:
            page = await fetch_url_content(row["url"], own_domains, comp_domains)
            upsert_crawled_page(db, page)
            crawled += 1
        except Exception as exc:
            failed += 1
            print(f"[cited_crawl] skipped {row['url']}: {exc}", file=sys.stderr)

    return {"crawled": crawled, "failed": failed, "candidates": len(rows)}


async def main() -> None:
    res = await crawl_uncrawled_citations()
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    asyncio.run(main())

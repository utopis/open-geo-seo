"""Cron script: run active buyer prompts across all configured AI search engines.

Usage: uv run python -m app.cron.geo_run
Does nothing unless at least one AI engine API key is configured in .env.
"""

from __future__ import annotations

import asyncio
import json

from app.connectors.ai_engines import run_geo_prompts
from app.db import get_db


async def main() -> None:
    db = get_db()
    result = await run_geo_prompts(db, limit=100)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())

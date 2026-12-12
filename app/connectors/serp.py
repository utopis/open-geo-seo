"""Live SERP rank tracking connectors: SearXNG (HTTP JSON API), Serper.dev, SerpAPI, and SerpBear."""

from __future__ import annotations

import json
import uuid
from datetime import date
from typing import Any

import httpx

from app.analysis.metrics import extract_domain
from app.config import get_env
from app.db import Database
from app.models_runner import run_models


def _domain_matches(url: str, target_domain: str) -> bool:
    dom = extract_domain(url)
    target = target_domain.lower().removeprefix("www.").strip()
    return dom == target or dom.endswith(f".{target}")


async def fetch_searxng_serp(keyword: str, target_domain: str) -> dict[str, Any]:
    """Query a self-hosted SearXNG instance over HTTP JSON API (AGPL-3.0 service kept strictly external)."""
    base_url = get_env("SEARXNG_URL").rstrip("/")
    if not base_url:
        raise RuntimeError("SEARXNG_URL is not configured")

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(
            f"{base_url}/search",
            params={"q": keyword, "format": "json", "categories": "general"},
            headers={"Accept": "application/json"},
        )
        resp.raise_for_status()
        data = resp.json()

    results = data.get("results") or []
    position: int | None = None
    ranking_url = ""
    top_domains: list[str] = []

    for idx, item in enumerate(results[:30], start=1):
        url = str(item.get("url") or "")
        dom = extract_domain(url)
        if dom and dom not in top_domains and len(top_domains) < 5:
            top_domains.append(dom)
        if position is None and _domain_matches(url, target_domain):
            position = idx
            ranking_url = url

    features: list[str] = []
    if data.get("infoboxes"):
        features.append("Knowledge Panel")
    if data.get("answers"):
        features.append("Featured Snippet")

    return {
        "position": position,
        "ranking_url": ranking_url,
        "serp_features": features,
        "top_competitors": top_domains,
        "source": "searxng",
    }


async def fetch_serper_serp(keyword: str, target_domain: str) -> dict[str, Any]:
    """Query Serper.dev Google SERP API."""
    api_key = get_env("SERPER_API_KEY")
    if not api_key:
        raise RuntimeError("SERPER_API_KEY is not configured")

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            "https://google.serper.dev/search",
            headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
            json={"q": keyword, "num": 30},
        )
        resp.raise_for_status()
        data = resp.json()

    organic = data.get("organic") or []
    position: int | None = None
    ranking_url = ""
    top_domains: list[str] = []

    for idx, item in enumerate(organic, start=1):
        url = str(item.get("link") or "")
        dom = extract_domain(url)
        if dom and dom not in top_domains and len(top_domains) < 5:
            top_domains.append(dom)
        if position is None and _domain_matches(url, target_domain):
            position = int(item.get("position") or idx)
            ranking_url = url

    features: list[str] = []
    if data.get("aiOverview") or data.get("ai_overview"):
        features.append("AI Overview")
    if data.get("answerBox"):
        features.append("Featured Snippet")
    if data.get("peopleAlsoAsk"):
        features.append("People Also Ask")
    if data.get("shopping"):
        features.append("Shopping Pack")
    if data.get("videos"):
        features.append("Video Pack")
    if data.get("images"):
        features.append("Image Pack")

    return {
        "position": position,
        "ranking_url": ranking_url,
        "serp_features": features,
        "top_competitors": top_domains,
        "source": "serper",
    }


async def fetch_serpapi_serp(keyword: str, target_domain: str) -> dict[str, Any]:
    """Query SerpAPI Google Search endpoint."""
    api_key = get_env("SERPAPI_KEY")
    if not api_key:
        raise RuntimeError("SERPAPI_KEY is not configured")

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(
            "https://serpapi.com/search.json",
            params={"engine": "google", "q": keyword, "num": 30, "api_key": api_key},
        )
        resp.raise_for_status()
        data = resp.json()

    organic = data.get("organic_results") or []
    position: int | None = None
    ranking_url = ""
    top_domains: list[str] = []

    for idx, item in enumerate(organic, start=1):
        url = str(item.get("link") or "")
        dom = extract_domain(url)
        if dom and dom not in top_domains and len(top_domains) < 5:
            top_domains.append(dom)
        if position is None and _domain_matches(url, target_domain):
            position = int(item.get("position") or idx)
            ranking_url = url

    features: list[str] = []
    if data.get("ai_overview"):
        features.append("AI Overview")
    if data.get("answer_box"):
        features.append("Featured Snippet")
    if data.get("related_questions"):
        features.append("People Also Ask")
    if data.get("shopping_results") or data.get("inline_shopping"):
        features.append("Shopping Pack")
    if data.get("inline_videos"):
        features.append("Video Pack")

    return {
        "position": position,
        "ranking_url": ranking_url,
        "serp_features": features,
        "top_competitors": top_domains,
        "source": "serpapi",
    }


async def sync_from_serpbear(domain: str) -> list[dict[str, Any]]:
    """Optional adapter for external self-hosted SerpBear (MIT) REST API."""
    base_url = get_env("SERPBEAR_URL").rstrip("/")
    api_key = get_env("SERPBEAR_API_KEY")
    if not base_url:
        raise RuntimeError("SERPBEAR_URL is not configured")

    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(
            f"{base_url}/api/keywords",
            params={"domain": domain},
            headers=headers,
        )
        resp.raise_for_status()
        data = resp.json()
    return data.get("keywords") or []


def get_active_serp_provider() -> str | None:
    if get_env("SERPER_API_KEY"):
        return "serper"
    if get_env("SERPAPI_KEY"):
        return "serpapi"
    if get_env("SEARXNG_URL"):
        return "searxng"
    return None


async def run_serp_checks(
    db: Database,
    keyword_ids: list[str] | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    """Run live SERP rank checks using whichever SERP provider is configured."""
    provider = get_active_serp_provider()
    if not provider:
        return {
            "status": "skipped",
            "reason": "No SERP provider configured. Add SERPER_API_KEY, SERPAPI_KEY, or SEARXNG_URL in Settings.",
            "checked": 0,
            "errors": [],
        }

    fetcher = {
        "serper": fetch_serper_serp,
        "serpapi": fetch_serpapi_serp,
        "searxng": fetch_searxng_serp,
    }[provider]

    if keyword_ids:
        placeholders = ",".join("?" for _ in keyword_ids)
        rows = db.fetchall(
            f"SELECT id, keyword, target_domain FROM keywords WHERE active = TRUE AND id IN ({placeholders})",
            keyword_ids,
        )
    else:
        rows = db.fetchall(
            "SELECT id, keyword, target_domain FROM keywords WHERE active = TRUE LIMIT ?",
            [limit],
        )

    today = date.today()
    checked = 0
    errors: list[dict[str, str]] = []

    for row in rows:
        try:
            res = await fetcher(row["keyword"], row["target_domain"])
            db.execute(
                """
                INSERT INTO serp_ranks
                (id, keyword_id, keyword, domain, rank_date, position, ranking_url,
                 serp_features_json, source, top_competitors_json, is_demo)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    f"sr-{uuid.uuid4().hex[:12]}",
                    row["id"],
                    row["keyword"],
                    row["target_domain"],
                    today,
                    res["position"],
                    res["ranking_url"],
                    json.dumps(res["serp_features"]),
                    res["source"],
                    json.dumps(res["top_competitors"]),
                    False,
                ],
            )
            checked += 1
        except Exception as exc:
            errors.append({"keyword": row["keyword"], "error": str(exc)})

    if checked > 0:
        db.set_meta("data_mode", "live")
        run_models(db)

    return {
        "status": "ok",
        "provider": provider,
        "checked": checked,
        "errors": errors,
    }

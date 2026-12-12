"""User-triggered URL crawler & Markdown/heading/entity extractor.

Supports:
1. Optional self-hosted Crawl4AI service (CRAWL4AI_URL, Apache-2.0)
2. Jina Reader (r.jina.ai, optional JINA_API_KEY, Apache-2.0)
3. Direct HTTP HTML -> clean Markdown + heading extraction (BeautifulSoup4, MIT)
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from app.analysis.metrics import (
    classify_page_type,
    extract_domain,
    extract_entities_and_keywords,
)
from app.config import get_env
from app.db import Database


def _validate_http_url(url: str) -> str:
    cleaned = url.strip()
    if not cleaned or any(ch.isspace() for ch in cleaned):
        raise ValueError(f"Invalid URL: {url}")
    if not cleaned.startswith(("http://", "https://")):
        cleaned = f"https://{cleaned}"
    parsed = urlparse(cleaned)
    host = (parsed.hostname or "").strip().lower()
    if parsed.scheme not in ("http", "https") or not host or ("." not in host and host != "localhost"):
        raise ValueError(f"Invalid URL: {url}")
    return cleaned


def parse_markdown_structure(markdown: str, fallback_title: str = "") -> dict[str, Any]:
    """Extract title, H1-H3 headings, word count, and entities from Markdown text."""
    lines = markdown.splitlines()
    title = fallback_title
    headings: list[str] = []

    for line in lines:
        s = line.strip()
        if s.startswith("Title: ") and not title:
            title = s[7:].strip()
        m = re.match(r"^(#{1,3})\s+(.+)$", s)
        if m:
            heading_text = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", m.group(2)).strip(" #*_")
            if heading_text and len(heading_text) <= 140:
                headings.append(heading_text)
                if m.group(1) == "#" and not title:
                    title = heading_text

    plain = re.sub(r"```.*?```", " ", markdown, flags=re.S)
    plain = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", plain)
    plain = re.sub(r"[#*_`>|]", " ", plain)
    words = re.findall(r"\b[a-zA-Z0-9'-]+\b", plain)
    entities = extract_entities_and_keywords(plain, top_n=30)

    return {
        "title": title or (headings[0] if headings else ""),
        "headings": list(dict.fromkeys(headings))[:30],
        "word_count": len(words),
        "entities": entities,
        "markdown_excerpt": markdown[:4000],
        "markdown": markdown,
    }


def html_to_structured_markdown(html: str) -> dict[str, Any]:
    """Convert raw HTML into clean Markdown, headings, word count, and entities (MIT-safe)."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "footer", "nav", "aside", "form"]):
        tag.decompose()

    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    headings: list[str] = []
    md_parts: list[str] = []

    main_root = soup.find("main") or soup.find("article") or soup.body or soup
    for el in main_root.find_all(["h1", "h2", "h3", "p", "li"]):
        text = el.get_text(" ", strip=True)
        if not text:
            continue
        if el.name == "h1":
            headings.append(text)
            md_parts.append(f"# {text}")
        elif el.name == "h2":
            headings.append(text)
            md_parts.append(f"## {text}")
        elif el.name == "h3":
            headings.append(text)
            md_parts.append(f"### {text}")
        elif el.name == "li":
            md_parts.append(f"- {text}")
        else:
            md_parts.append(text)

    markdown = "\n\n".join(md_parts)
    parsed = parse_markdown_structure(markdown, fallback_title=title)
    if headings and not parsed["headings"]:
        parsed["headings"] = list(dict.fromkeys(headings))[:30]
    return parsed


async def fetch_url_content(
    url: str,
    own_domains: set[str] | None = None,
    competitor_domains: set[str] | None = None,
) -> dict[str, Any]:
    """Fetch a single user-requested URL via Crawl4AI -> Jina Reader -> Direct HTML fallback."""
    target_url = _validate_http_url(url)
    domain = extract_domain(target_url)

    # 1. Optional self-hosted Crawl4AI
    crawl4ai_url = get_env("CRAWL4AI_URL").rstrip("/")
    if crawl4ai_url:
        try:
            headers = {"Content-Type": "application/json"}
            token = get_env("CRAWL4AI_API_TOKEN")
            if token:
                headers["Authorization"] = f"Bearer {token}"
            async with httpx.AsyncClient(timeout=35.0) as client:
                resp = await client.post(
                    f"{crawl4ai_url}/crawl",
                    headers=headers,
                    json={"urls": [target_url]},
                )
                resp.raise_for_status()
                data = resp.json()
            results = data.get("results") or [data]
            md = ""
            if results:
                first = results[0]
                md = first.get("markdown") or (first.get("markdown_v2") or {}).get("raw_markdown") or ""
            if md and len(md) > 100:
                parsed = parse_markdown_structure(md)
                return {
                    "url": target_url,
                    "domain": domain,
                    "page_type": classify_page_type(target_url, own_domains, competitor_domains, parsed["title"]),
                    "fetch_method": "crawl4ai",
                    **parsed,
                }
        except Exception:
            pass

    # 2. Jina Reader (r.jina.ai) — works free or with optional JINA_API_KEY
    try:
        headers = {
            "Accept": "text/markdown",
            "User-Agent": "Open-GEO-SEO/1.0 (+https://github.com/utopis/open-geo-seo)",
        }
        jina_key = get_env("JINA_API_KEY")
        if jina_key:
            headers["Authorization"] = f"Bearer {jina_key}"
        async with httpx.AsyncClient(timeout=25.0, follow_redirects=True) as client:
            resp = await client.get(f"https://r.jina.ai/{target_url}", headers=headers)
            if resp.status_code == 200 and len(resp.text.strip()) > 120:
                parsed = parse_markdown_structure(resp.text)
                return {
                    "url": target_url,
                    "domain": domain,
                    "page_type": classify_page_type(target_url, own_domains, competitor_domains, parsed["title"]),
                    "fetch_method": "jina_reader",
                    **parsed,
                }
    except Exception:
        pass

    # 3. Direct HTML -> Markdown fallback
    async with httpx.AsyncClient(
        timeout=25.0,
        follow_redirects=True,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; Open-GEO-SEO/1.0)",
            "Accept": "text/html,application/xhtml+xml",
        },
    ) as client:
        resp = await client.get(target_url)
        resp.raise_for_status()
        parsed = html_to_structured_markdown(resp.text)

    return {
        "url": target_url,
        "domain": domain,
        "page_type": classify_page_type(target_url, own_domains, competitor_domains, parsed["title"]),
        "fetch_method": "direct_html",
        **parsed,
    }


def upsert_crawled_page(db: Database, page: dict[str, Any]) -> dict[str, Any]:
    """Persist fetched page metadata into crawled_pages table."""
    existing = db.fetchone("SELECT id FROM crawled_pages WHERE url = ?", [page["url"]])
    page_id = existing["id"] if existing else f"page-{uuid.uuid4().hex[:10]}"
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    db.execute(
        """
        INSERT OR REPLACE INTO crawled_pages
        (id, url, domain, title, page_type, word_count, headings_json, entities_json,
         markdown_excerpt, fetch_method, fetched_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            page_id,
            page["url"],
            page["domain"],
            page.get("title", ""),
            page.get("page_type", "other"),
            int(page.get("word_count", 0)),
            json.dumps(page.get("headings") or []),
            json.dumps(page.get("entities") or []),
            page.get("markdown_excerpt", ""),
            page.get("fetch_method", "direct_html"),
            now,
        ],
    )
    return {"id": page_id, **page}

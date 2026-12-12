"""Real AI search engine connectors: OpenAI Responses, Perplexity Sonar, Gemini Grounding, Anthropic Web Search.

None of these functions run unless the corresponding environment variable is set.
"""

from __future__ import annotations

import json
import re
import time
import uuid
from datetime import date, datetime, timezone
from typing import Any

import httpx

from app.analysis.metrics import (
    analyze_sentiment,
    classify_page_type,
    extract_brand_mentions,
    extract_domain,
)
from app.config import get_env
from app.db import Database
from app.models_runner import run_models

URL_REGEX = re.compile(r"https?://[^\s\)\]>\"']+")


def _extract_urls_from_text(text: str) -> list[dict[str, str]]:
    seen: set[str] = set()
    out: list[dict[str, str]] = []
    for raw in URL_REGEX.findall(text or ""):
        url = raw.rstrip(".,;:!?")
        if url not in seen:
            seen.add(url)
            out.append({"url": url, "title": ""})
    return out


async def query_openai_web_search(prompt: str, model: str | None = None) -> dict[str, Any]:
    """Query OpenAI Responses API with built-in web_search_preview tool."""
    api_key = get_env("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured")
    model_name = model or get_env("OPENAI_MODEL", "gpt-4.1-mini")

    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            "https://api.openai.com/v1/responses",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model_name,
                "tools": [{"type": "web_search_preview"}],
                "input": prompt,
            },
        )
        resp.raise_for_status()
        data = resp.json()
    latency_ms = int((time.perf_counter() - t0) * 1000)

    answer_parts: list[str] = []
    citations: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    if data.get("output_text"):
        answer_parts.append(str(data["output_text"]))

    for item in data.get("output", []):
        if item.get("type") == "message":
            for content in item.get("content", []):
                if content.get("type") in ("output_text", "text") and content.get("text"):
                    if not answer_parts:
                        answer_parts.append(str(content["text"]))
                    for ann in content.get("annotations", []):
                        url = ann.get("url") or (ann.get("url_citation") or {}).get("url")
                        title = ann.get("title") or (ann.get("url_citation") or {}).get("title") or ""
                        if url and url not in seen_urls:
                            seen_urls.add(url)
                            citations.append({"url": url, "title": title})

    answer_text = "\n".join(answer_parts).strip()
    if not citations:
        citations = _extract_urls_from_text(answer_text)

    return {
        "engine": "chatgpt",
        "model": model_name,
        "source_label": "openai_responses_api",
        "answer_text": answer_text,
        "citations": citations,
        "latency_ms": latency_ms,
    }


async def query_perplexity_sonar(prompt: str, model: str | None = None) -> dict[str, Any]:
    """Query Perplexity Sonar Chat Completions API with web citations."""
    api_key = get_env("PERPLEXITY_API_KEY")
    if not api_key:
        raise RuntimeError("PERPLEXITY_API_KEY is not configured")
    model_name = model or get_env("PERPLEXITY_MODEL", "sonar")

    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            "https://api.perplexity.ai/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model_name,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are a helpful shopping research assistant. Recommend specific brands clearly and cite reliable sources.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.2,
            },
        )
        resp.raise_for_status()
        data = resp.json()
    latency_ms = int((time.perf_counter() - t0) * 1000)

    choices = data.get("choices") or []
    answer_text = ""
    if choices:
        answer_text = str((choices[0].get("message") or {}).get("content") or "").strip()

    citations: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    for sr in data.get("search_results", []) or []:
        url = sr.get("url")
        if url and url not in seen_urls:
            seen_urls.add(url)
            citations.append({"url": url, "title": sr.get("title") or ""})
    for raw_url in data.get("citations", []) or []:
        if isinstance(raw_url, str) and raw_url not in seen_urls:
            seen_urls.add(raw_url)
            citations.append({"url": raw_url, "title": ""})

    return {
        "engine": "perplexity",
        "model": model_name,
        "source_label": "perplexity_sonar_api",
        "answer_text": answer_text,
        "citations": citations,
        "latency_ms": latency_ms,
    }


async def query_gemini_grounded(prompt: str, model: str | None = None) -> dict[str, Any]:
    """Query Google Gemini API with Google Search Grounding enabled."""
    api_key = get_env("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")
    model_name = model or get_env("GEMINI_MODEL", "gemini-2.5-flash")

    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            endpoint,
            params={"key": api_key},
            headers={"Content-Type": "application/json"},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "tools": [{"google_search": {}}],
            },
        )
        resp.raise_for_status()
        data = resp.json()
    latency_ms = int((time.perf_counter() - t0) * 1000)

    candidates = data.get("candidates") or []
    answer_parts: list[str] = []
    citations: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    if candidates:
        cand = candidates[0]
        for part in (cand.get("content") or {}).get("parts", []):
            if part.get("text"):
                answer_parts.append(str(part["text"]))
        grounding = cand.get("groundingMetadata") or {}
        for chunk in grounding.get("groundingChunks", []) or []:
            web = chunk.get("web") or {}
            url = web.get("uri")
            title = web.get("title") or ""
            if url and url not in seen_urls:
                seen_urls.add(url)
                citations.append({"url": url, "title": title})

    answer_text = "\n".join(answer_parts).strip()
    if not citations:
        citations = _extract_urls_from_text(answer_text)

    return {
        "engine": "gemini",
        "model": model_name,
        "source_label": "gemini_google_search_api",
        "answer_text": answer_text,
        "citations": citations,
        "latency_ms": latency_ms,
    }


async def query_anthropic_web_search(prompt: str, model: str | None = None) -> dict[str, Any]:
    """Query Anthropic Messages API with built-in web_search tool."""
    api_key = get_env("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not configured")
    model_name = model or get_env("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")

    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            json={
                "model": model_name,
                "max_tokens": 1200,
                "tools": [
                    {
                        "type": "web_search_20250305",
                        "name": "web_search",
                        "max_uses": 3,
                    }
                ],
                "messages": [{"role": "user", "content": prompt}],
            },
        )
        resp.raise_for_status()
        data = resp.json()
    latency_ms = int((time.perf_counter() - t0) * 1000)

    answer_parts: list[str] = []
    citations: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    for block in data.get("content", []) or []:
        btype = block.get("type")
        if btype == "text" and block.get("text"):
            answer_parts.append(str(block["text"]))
            for cite in block.get("citations", []) or []:
                url = cite.get("url")
                if url and url not in seen_urls:
                    seen_urls.add(url)
                    citations.append({"url": url, "title": cite.get("title") or ""})
        elif btype == "web_search_tool_result":
            for item in block.get("content", []) or []:
                url = item.get("url")
                if url and url not in seen_urls:
                    seen_urls.add(url)
                    citations.append({"url": url, "title": item.get("title") or ""})

    answer_text = "\n".join(answer_parts).strip()
    if not citations:
        citations = _extract_urls_from_text(answer_text)

    return {
        "engine": "claude",
        "model": model_name,
        "source_label": "anthropic_web_search_api",
        "answer_text": answer_text,
        "citations": citations,
        "latency_ms": latency_ms,
    }


ENGINE_RUNNERS = {
    "chatgpt": ("OPENAI_API_KEY", query_openai_web_search),
    "perplexity": ("PERPLEXITY_API_KEY", query_perplexity_sonar),
    "gemini": ("GEMINI_API_KEY", query_gemini_grounded),
    "claude": ("ANTHROPIC_API_KEY", query_anthropic_web_search),
}


def get_configured_ai_engines() -> list[str]:
    return [eng for eng, (env_key, _) in ENGINE_RUNNERS.items() if get_env(env_key)]


def persist_ai_run(
    db: Database,
    prompt_id: str,
    result: dict[str, Any],
    brands: list[dict[str, Any]],
    is_demo: bool = False,
) -> dict[str, Any]:
    """Store a single AI engine answer, parsed brand mentions, and citations in DuckDB."""
    run_id = f"run-{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    run_day = date.today()
    answer_text = result.get("answer_text") or ""
    sent_score, sent_label = analyze_sentiment(answer_text)

    db.execute(
        """
        INSERT INTO ai_runs
        (id, prompt_id, engine, model, source_label, run_date, run_timestamp,
         answer_text, sentiment_score, sentiment_label, latency_ms, is_demo)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            run_id,
            prompt_id,
            result["engine"],
            result["model"],
            result.get("source_label", "api"),
            run_day,
            now,
            answer_text,
            sent_score,
            sent_label,
            int(result.get("latency_ms", 0)),
            is_demo,
        ],
    )

    parsed_mentions = extract_brand_mentions(answer_text, brands)
    mention_rows = [
        (
            f"m-{uuid.uuid4().hex[:12]}",
            run_id,
            prompt_id,
            result["engine"],
            run_day,
            pm["brand_name"],
            pm["is_primary_brand"],
            pm["mentioned"],
            pm["position"],
            pm["mention_count"],
            pm["sentiment_score"],
            pm["snippet"],
        )
        for pm in parsed_mentions
    ]
    db.executemany(
        """
        INSERT INTO brand_mentions
        (id, run_id, prompt_id, engine, run_date, brand_name, is_primary_brand,
         mentioned, position, mention_count, sentiment_score, snippet)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        mention_rows,
    )

    own_domains = {d for b in brands if b["is_primary"] for d in b["domains"]}
    comp_domains = {d for b in brands if not b["is_primary"] for d in b["domains"]}

    cite_rows = []
    for pos, c in enumerate(result.get("citations") or [], start=1):
        url = (c.get("url") or "").strip()
        if not url:
            continue
        dom = extract_domain(url)
        title = (c.get("title") or "").strip()
        ptype = classify_page_type(url, own_domains, comp_domains, title)
        cite_rows.append(
            (
                f"c-{uuid.uuid4().hex[:12]}",
                run_id,
                prompt_id,
                result["engine"],
                run_day,
                url,
                dom,
                title,
                ptype,
                pos,
                dom in own_domains,
                dom in comp_domains,
            )
        )
    db.executemany(
        """
        INSERT INTO citations
        (id, run_id, prompt_id, engine, run_date, url, domain, title, page_type,
         position, is_own_domain, is_competitor_domain)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        cite_rows,
    )

    if not is_demo:
        db.set_meta("data_mode", "live")
    run_models(db)

    return {
        "run_id": run_id,
        "engine": result["engine"],
        "model": result["model"],
        "mentions": parsed_mentions,
        "citations_count": len(cite_rows),
        "sentiment_score": sent_score,
        "sentiment_label": sent_label,
    }


async def run_geo_prompts(
    db: Database,
    prompt_ids: list[str] | None = None,
    engines: list[str] | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    """Run active prompts against all configured AI engines (skips unconfigured engines)."""
    configured = get_configured_ai_engines()
    target_engines = [e for e in (engines or configured) if e in configured]
    if not target_engines:
        return {
            "status": "skipped",
            "reason": "No AI engine API keys configured. Add OPENAI_API_KEY, PERPLEXITY_API_KEY, GEMINI_API_KEY, or ANTHROPIC_API_KEY in Settings.",
            "runs_completed": 0,
            "errors": [],
        }

    brand_rows = db.fetchall("SELECT id, name, domains_json, is_primary, color FROM brands")
    brands = [
        {
            "id": b["id"],
            "name": b["name"],
            "domains": json.loads(b["domains_json"] or "[]"),
            "is_primary": bool(b["is_primary"]),
            "color": b["color"],
        }
        for b in brand_rows
    ]

    if prompt_ids:
        placeholders = ",".join("?" for _ in prompt_ids)
        prompts = db.fetchall(
            f"SELECT id, text FROM prompts WHERE active = TRUE AND id IN ({placeholders})",
            prompt_ids,
        )
    else:
        prompts = db.fetchall("SELECT id, text FROM prompts WHERE active = TRUE LIMIT ?", [limit])

    completed: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []

    for p in prompts:
        for eng in target_engines:
            _, runner = ENGINE_RUNNERS[eng]
            try:
                res = await runner(p["text"])
                saved = persist_ai_run(db, p["id"], res, brands, is_demo=False)
                completed.append({"prompt_id": p["id"], **saved})
            except Exception as exc:
                errors.append({"prompt_id": p["id"], "engine": eng, "error": str(exc)})

    return {
        "status": "ok",
        "engines_used": target_engines,
        "runs_completed": len(completed),
        "results": completed,
        "errors": errors,
    }

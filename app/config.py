"""Configuration and environment management for Open GEO/SEO."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import dotenv_values, load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_ROOT / ".env"
ENV_EXAMPLE_FILE = PROJECT_ROOT / ".env.example"

# Load .env if present (never overrides explicit environment variables)
if ENV_FILE.exists():
    load_dotenv(ENV_FILE, override=False)

INTEGRATION_DEFINITIONS: list[dict[str, Any]] = [
    {
        "id": "openai",
        "name": "OpenAI Responses API",
        "category": "ai_engine",
        "env_keys": ["OPENAI_API_KEY", "OPENAI_MODEL"],
        "required_key": "OPENAI_API_KEY",
        "default_model": "gpt-4.1-mini",
        "docs_url": "https://platform.openai.com/api-keys",
        "description": "Runs buyer prompts via OpenAI Responses API with built-in web search grounding (ChatGPT-equivalent citations).",
    },
    {
        "id": "perplexity",
        "name": "Perplexity Sonar API",
        "category": "ai_engine",
        "env_keys": ["PERPLEXITY_API_KEY", "PERPLEXITY_MODEL"],
        "required_key": "PERPLEXITY_API_KEY",
        "default_model": "sonar",
        "docs_url": "https://www.perplexity.ai/settings/api",
        "description": "Queries Perplexity Sonar models and returns inline answers plus structured citation URLs.",
    },
    {
        "id": "gemini",
        "name": "Google Gemini (Search Grounding)",
        "category": "ai_engine",
        "env_keys": ["GEMINI_API_KEY", "GEMINI_MODEL"],
        "required_key": "GEMINI_API_KEY",
        "default_model": "gemini-2.5-flash",
        "docs_url": "https://aistudio.google.com/apikey",
        "description": "Queries Gemini with Google Search grounding to capture AI Overview-style answers and grounding chunks.",
    },
    {
        "id": "anthropic",
        "name": "Anthropic Claude (Web Search)",
        "category": "ai_engine",
        "env_keys": ["ANTHROPIC_API_KEY", "ANTHROPIC_MODEL"],
        "required_key": "ANTHROPIC_API_KEY",
        "default_model": "claude-sonnet-4-20250514",
        "docs_url": "https://console.anthropic.com/settings/keys",
        "description": "Runs Claude Messages API with the Anthropic web_search tool to monitor Claude brand citations.",
    },
    {
        "id": "searxng",
        "name": "SearXNG (Self-Hosted Metasearch)",
        "category": "serp",
        "env_keys": ["SEARXNG_URL"],
        "required_key": "SEARXNG_URL",
        "docs_url": "https://docs.searxng.org/",
        "description": "Self-hosted AGPL-3.0 metasearch server called over HTTP JSON API for $0/mo SERP discovery.",
    },
    {
        "id": "serper",
        "name": "Serper.dev Google SERP API",
        "category": "serp",
        "env_keys": ["SERPER_API_KEY"],
        "required_key": "SERPER_API_KEY",
        "docs_url": "https://serper.dev",
        "description": "Fast, low-cost Google SERP JSON API with organic ranks, AI Overviews, and PAA features.",
    },
    {
        "id": "serpapi",
        "name": "SerpAPI",
        "category": "serp",
        "env_keys": ["SERPAPI_KEY"],
        "required_key": "SERPAPI_KEY",
        "docs_url": "https://serpapi.com",
        "description": "Real-time Google Search API supporting geo-targeted rankings and SERP feature detection.",
    },
    {
        "id": "serpbear",
        "name": "SerpBear (Self-Hosted Rank Tracker)",
        "category": "serp",
        "env_keys": ["SERPBEAR_URL", "SERPBEAR_API_KEY"],
        "required_key": "SERPBEAR_URL",
        "docs_url": "https://github.com/towfiqi/serpbear",
        "description": "Optional external MIT-licensed SerpBear instance to sync existing tracked keywords & positions.",
    },
    {
        "id": "jina",
        "name": "Jina Reader API",
        "category": "content",
        "env_keys": ["JINA_API_KEY"],
        "required_key": "JINA_API_KEY",
        "docs_url": "https://jina.ai/reader/",
        "description": "Converts any URL to clean LLM-ready Markdown via r.jina.ai (works free without key; key raises rate limits).",
    },
    {
        "id": "crawl4ai",
        "name": "Crawl4AI Service",
        "category": "content",
        "env_keys": ["CRAWL4AI_URL", "CRAWL4AI_API_TOKEN"],
        "required_key": "CRAWL4AI_URL",
        "docs_url": "https://github.com/unclecode/crawl4ai",
        "description": "Optional self-hosted Apache-2.0 Crawl4AI server for JavaScript-rendered competitor pages.",
    },
]

SECRET_KEYS = {
    "OPENAI_API_KEY",
    "PERPLEXITY_API_KEY",
    "GEMINI_API_KEY",
    "ANTHROPIC_API_KEY",
    "SERPER_API_KEY",
    "SERPAPI_KEY",
    "SERPBEAR_API_KEY",
    "JINA_API_KEY",
    "CRAWL4AI_API_TOKEN",
    "DATABASE_URL",
}

ALLOWED_ENV_KEYS = {
    "PORT",
    "HOST",
    "DUCKDB_PATH",
    "DATABASE_URL",
    "BRAND_NAME",
    "BRAND_DOMAINS",
    "OPENAI_API_KEY",
    "OPENAI_MODEL",
    "PERPLEXITY_API_KEY",
    "PERPLEXITY_MODEL",
    "GEMINI_API_KEY",
    "GEMINI_MODEL",
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_MODEL",
    "SEARXNG_URL",
    "SERPER_API_KEY",
    "SERPAPI_KEY",
    "SERPBEAR_URL",
    "SERPBEAR_API_KEY",
    "JINA_API_KEY",
    "CRAWL4AI_URL",
    "CRAWL4AI_API_TOKEN",
}


def get_env(key: str, default: str = "") -> str:
    """Get an environment variable, trimmed."""
    return (os.environ.get(key) or default).strip()


def get_port() -> int:
    try:
        return int(get_env("PORT", "8104"))
    except ValueError:
        return 8104


def get_duckdb_path() -> Path:
    raw = get_env("DUCKDB_PATH", "./data/app.duckdb")
    p = Path(raw)
    if not p.is_absolute():
        p = PROJECT_ROOT / p
    return p


def mask_value(key: str, value: str) -> str:
    """Mask sensitive API keys for safe display in the UI."""
    if not value:
        return ""
    if key not in SECRET_KEYS:
        return value
    if len(value) <= 8:
        return "•" * len(value)
    return f"{value[:4]}{'•' * min(16, len(value) - 8)}{value[-4:]}"


def has_any_ai_key() -> bool:
    return any(
        bool(get_env(k))
        for k in ("OPENAI_API_KEY", "PERPLEXITY_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY")
    )


def has_any_serp_key() -> bool:
    return any(
        bool(get_env(k))
        for k in ("SEARXNG_URL", "SERPER_API_KEY", "SERPAPI_KEY", "SERPBEAR_URL")
    )


def has_any_live_key() -> bool:
    return has_any_ai_key() or has_any_serp_key()


def get_integrations_status() -> list[dict[str, Any]]:
    statuses = []
    for item in INTEGRATION_DEFINITIONS:
        req_key = item["required_key"]
        configured = bool(get_env(req_key))
        keys_info = {}
        for k in item["env_keys"]:
            val = get_env(k)
            keys_info[k] = {
                "configured": bool(val),
                "masked": mask_value(k, val),
                "is_secret": k in SECRET_KEYS,
                "default": item.get("default_model", "") if k.endswith("_MODEL") else "",
            }
        statuses.append(
            {
                **item,
                "configured": configured,
                "keys": keys_info,
            }
        )
    return statuses


def save_env_updates(updates: dict[str, str], env_path: Path | None = None) -> dict[str, bool]:
    """Persist allowed configuration keys into the local .env file and update os.environ."""
    target = env_path or ENV_FILE
    existing: dict[str, str] = {}
    if target.exists():
        raw = dotenv_values(target)
        existing = {k: (v or "") for k, v in raw.items() if k}

    saved: dict[str, bool] = {}
    for key, val in updates.items():
        if key not in ALLOWED_ENV_KEYS:
            continue
        cleaned = (val or "").strip()
        # Ignore masked placeholders accidentally resubmitted
        if "•" in cleaned:
            continue
        existing[key] = cleaned
        if cleaned:
            os.environ[key] = cleaned
        else:
            os.environ.pop(key, None)
        saved[key] = bool(cleaned)

    lines = [
        "# Local configuration managed by Open GEO/SEO Settings UI",
        "# Never commit this file to git.",
    ]
    for k in sorted(existing.keys()):
        v = existing[k]
        if any(c in v for c in (" ", "#", '"', "'")):
            escaped = v.replace('"', '\\"')
            lines.append(f'{k}="{escaped}"')
        else:
            lines.append(f"{k}={v}")

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return saved

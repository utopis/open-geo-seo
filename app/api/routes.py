"""REST API routes for GEO visibility, prompts, citations, SERP ranks, content gaps, settings, and CSV export."""

from __future__ import annotations

import csv
import io
import json
import uuid
from datetime import date, datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from app.analysis.metrics import (
    compute_content_gap,
    compute_visibility_score,
    extract_domain,
    generate_rule_based_brief,
)
from app.config import (
    ALLOWED_ENV_KEYS,
    get_duckdb_path,
    get_integrations_status,
    has_any_live_key,
    save_env_updates,
)
from app.connectors.ai_engines import get_configured_ai_engines, run_geo_prompts
from app.connectors.content_fetcher import _validate_http_url, fetch_url_content, upsert_crawled_page
from app.connectors.serp import get_active_serp_provider, run_serp_checks
from app.db import Database, get_db
from app.models_runner import run_models
from app.seed import seed_demo_data

router = APIRouter(prefix="/api")


# ---------------------------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------------------------

class PromptCreate(BaseModel):
    text: str = Field(..., min_length=3, max_length=300)
    intent: str = Field(default="commercial")
    product_line: str = Field(default="General")
    tags: list[str] = Field(default_factory=list)

    @field_validator("text")
    @classmethod
    def validate_text(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("Prompt text must be at least 3 non-whitespace characters.")
        return cleaned

    @field_validator("intent", "product_line")
    @classmethod
    def strip_labels(cls, v: str) -> str:
        cleaned = v.strip()
        return cleaned or "General"


class PromptImportRequest(BaseModel):
    csv_text: str = Field(..., min_length=3)

    @field_validator("csv_text")
    @classmethod
    def validate_csv(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("CSV text cannot be empty.")
        return cleaned


class KeywordCreate(BaseModel):
    keyword: str = Field(..., min_length=2, max_length=200)
    target_domain: str = Field(default="")
    intent: str = Field(default="commercial")
    product_line: str = Field(default="General")
    search_volume: int = Field(default=0, ge=0)
    cpc: float = Field(default=0.0, ge=0.0)

    @field_validator("keyword")
    @classmethod
    def validate_keyword(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Keyword must be at least 2 non-whitespace characters.")
        return cleaned


class BriefRequest(BaseModel):
    prompt_id: str = Field(..., min_length=1)


class ContentAnalyzeRequest(BaseModel):
    own_url: str = Field(..., min_length=4)
    competitor_url: str = Field(..., min_length=4)
    force_refresh: bool = False

    @field_validator("own_url", "competitor_url")
    @classmethod
    def validate_urls(cls, v: str) -> str:
        return _validate_http_url(v)


class EnvUpdateRequest(BaseModel):
    updates: dict[str, str]


class BrandInput(BaseModel):
    id: str | None = None
    name: str = Field(..., min_length=1, max_length=120)
    domains: list[str] = Field(default_factory=list)
    is_primary: bool = False
    color: str = Field(default="#6366f1")

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Brand name cannot be blank.")
        return cleaned


class BrandsUpdateRequest(BaseModel):
    brands: list[BrandInput]


class RunGeoRequest(BaseModel):
    prompt_ids: list[str] | None = None
    engines: list[str] | None = None
    limit: int = Field(default=5, ge=1, le=50)


class RunSerpRequest(BaseModel):
    keyword_ids: list[str] | None = None
    limit: int = Field(default=10, ge=1, le=100)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_mode(db: Database) -> str:
    """Return 'live' if live keys exist and non-demo data is present, else 'demo'."""
    meta_mode = db.get_meta("data_mode", "demo")
    if meta_mode == "live":
        return "live"
    live_runs = db.scalar("SELECT COUNT(*) FROM ai_runs WHERE is_demo = FALSE") or 0
    live_serps = db.scalar("SELECT COUNT(*) FROM serp_ranks WHERE is_demo = FALSE") or 0
    if (live_runs > 0 or live_serps > 0) and has_any_live_key():
        return "live"
    return "demo"


def _get_primary_brand(db: Database) -> dict[str, Any]:
    row = db.fetchone("SELECT id, name, domains_json, is_primary, color FROM brands WHERE is_primary = TRUE LIMIT 1")
    if not row:
        row = db.fetchone("SELECT id, name, domains_json, is_primary, color FROM brands LIMIT 1")
    if not row:
        return {"id": "brand-default", "name": "Solis & Cove", "domains": ["solisandcove.com"], "is_primary": True, "color": "#6366f1"}
    return {
        "id": row["id"],
        "name": row["name"],
        "domains": json.loads(row["domains_json"] or "[]"),
        "is_primary": bool(row["is_primary"]),
        "color": row["color"],
    }


def _csv_response(filename: str, columns: list[str], rows: list[dict[str, Any]]) -> StreamingResponse:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for r in rows:
        flat = {}
        for c in columns:
            val = r.get(c, "")
            if isinstance(val, (list, dict)):
                flat[c] = json.dumps(val)
            elif val is None:
                flat[c] = ""
            else:
                flat[c] = str(val)
        writer.writerow(flat)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _iso(v: Any) -> str | None:
    if v is None:
        return None
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return str(v)


def _parse_iso_date(value: str | None, field_name: str) -> str | None:
    if value is None or value == "":
        return None
    cleaned = value.strip()
    try:
        parsed = date.fromisoformat(cleaned)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid {field_name} '{value}'. Expected ISO date YYYY-MM-DD.",
        ) from exc
    return parsed.isoformat()


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@router.get("/health")
def health() -> dict[str, Any]:
    db = get_db()
    mode = _get_mode(db)
    return {
        "status": "ok",
        "mode": mode,
        "has_live_keys": has_any_live_key(),
        "configured_ai_engines": get_configured_ai_engines(),
        "serp_provider": get_active_serp_provider(),
        "version": "1.0.0",
        "counts": {
            "prompts": int(db.scalar("SELECT COUNT(*) FROM prompts WHERE active = TRUE") or 0),
            "ai_runs": int(db.scalar("SELECT COUNT(*) FROM ai_runs") or 0),
            "citations": int(db.scalar("SELECT COUNT(*) FROM citations") or 0),
            "keywords": int(db.scalar("SELECT COUNT(*) FROM keywords WHERE active = TRUE") or 0),
            "serp_ranks": int(db.scalar("SELECT COUNT(*) FROM serp_ranks") or 0),
        },
    }


# ---------------------------------------------------------------------------
# GEO Overview Dashboard
# ---------------------------------------------------------------------------

@router.get("/overview")
def get_overview(
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    engine: str | None = Query(default=None),
    brand: str | None = Query(default=None),
) -> dict[str, Any]:
    db = get_db()
    mode = _get_mode(db)
    primary = _get_primary_brand(db)
    target_brand = brand or primary["name"]

    brand_rows = db.fetchall("SELECT id, name, domains_json, is_primary, color FROM brands ORDER BY is_primary DESC, name ASC")
    brand_colors = {b["name"]: b["color"] for b in brand_rows}
    brands_list = [
        {
            "id": b["id"],
            "name": b["name"],
            "domains": json.loads(b["domains_json"] or "[]"),
            "is_primary": bool(b["is_primary"]),
            "color": b["color"],
        }
        for b in brand_rows
    ]

    # Build date/engine filters
    parsed_start = _parse_iso_date(start_date, "start_date")
    parsed_end = _parse_iso_date(end_date, "end_date")
    if parsed_start and parsed_end and parsed_start > parsed_end:
        raise HTTPException(status_code=400, detail="start_date cannot be after end_date.")

    where_clauses = ["1=1"]
    params: list[Any] = []
    if parsed_start:
        where_clauses.append("run_date >= ?")
        params.append(parsed_start)
    if parsed_end:
        where_clauses.append("run_date <= ?")
        params.append(parsed_end)
    if engine and engine != "all":
        where_clauses.append("engine = ?")
        params.append(engine)
    where_sql = " AND ".join(where_clauses)

    # Overall KPI metrics for target brand
    brand_agg = db.fetchone(
        f"""
        SELECT
            COUNT(*) AS total_runs,
            SUM(CASE WHEN mentioned THEN 1 ELSE 0 END) AS mentioned_runs,
            AVG(CASE WHEN mentioned AND position IS NOT NULL THEN position END) AS avg_position,
            AVG(CASE WHEN mentioned THEN sentiment_score END) AS avg_sentiment
        FROM brand_mentions
        WHERE brand_name = ? AND {where_sql}
        """,
        [target_brand, *params],
    ) or {}

    all_brand_mentions = int(
        db.scalar(
            f"SELECT SUM(CASE WHEN mentioned THEN 1 ELSE 0 END) FROM brand_mentions WHERE {where_sql}",
            params,
        )
        or 0
    )

    total_runs = int(brand_agg.get("total_runs") or 0)
    mentioned_runs = int(brand_agg.get("mentioned_runs") or 0)
    mention_rate = round(100.0 * mentioned_runs / total_runs, 1) if total_runs else 0.0
    sov_pct = round(100.0 * mentioned_runs / all_brand_mentions, 1) if all_brand_mentions else 0.0
    avg_pos = round(float(brand_agg.get("avg_position") or 0.0), 2) if brand_agg.get("avg_position") else None
    avg_sent = round(float(brand_agg.get("avg_sentiment") or 0.0), 3) if brand_agg.get("avg_sentiment") is not None else 0.0

    # Citations totals
    cite_agg = db.fetchone(
        f"""
        SELECT
            COUNT(*) AS total_citations,
            SUM(CASE WHEN is_own_domain THEN 1 ELSE 0 END) AS own_citations,
            COUNT(DISTINCT domain) AS unique_domains
        FROM citations
        WHERE {where_sql}
        """,
        params,
    ) or {}
    total_citations = int(cite_agg.get("total_citations") or 0)
    own_citations = int(cite_agg.get("own_citations") or 0)
    own_citation_share = round(100.0 * own_citations / total_citations, 1) if total_citations else 0.0

    visibility_score = compute_visibility_score(mention_rate, avg_pos, avg_sent, own_citation_share)

    # Share of Voice by engine (grouped chart)
    sov_engine_rows = db.fetchall(
        f"""
        WITH counts AS (
            SELECT
                engine,
                brand_name,
                COUNT(*) AS total_runs,
                SUM(CASE WHEN mentioned THEN 1 ELSE 0 END) AS mentioned_runs,
                AVG(CASE WHEN mentioned AND position IS NOT NULL THEN position END) AS avg_position
            FROM brand_mentions
            WHERE {where_sql}
            GROUP BY 1, 2
        ),
        totals AS (
            SELECT engine, SUM(mentioned_runs) AS eng_mentions FROM counts GROUP BY 1
        )
        SELECT
            c.engine,
            c.brand_name,
            ROUND(100.0 * c.mentioned_runs / NULLIF(c.total_runs, 0), 1) AS mention_rate_pct,
            ROUND(100.0 * c.mentioned_runs / NULLIF(t.eng_mentions, 0), 1) AS share_of_voice_pct,
            ROUND(COALESCE(c.avg_position, 0.0), 2) AS avg_position
        FROM counts c
        JOIN totals t ON c.engine = t.engine
        ORDER BY c.engine, share_of_voice_pct DESC
        """,
        params,
    )

    # Pivot sov_by_engine for Recharts grouped bar chart
    engines_order = ["chatgpt", "perplexity", "gemini", "claude"]
    sov_by_engine: list[dict[str, Any]] = []
    for eng in engines_order:
        eng_rows = [r for r in sov_engine_rows if r["engine"] == eng]
        if not eng_rows:
            continue
        entry: dict[str, Any] = {"engine": eng}
        for r in eng_rows:
            entry[r["brand_name"]] = float(r["share_of_voice_pct"] or 0.0)
            if r["brand_name"] == target_brand:
                entry["target_mention_rate"] = float(r["mention_rate_pct"] or 0.0)
                entry["target_avg_position"] = float(r["avg_position"] or 0.0)
        sov_by_engine.append(entry)

    # Trend over time (by run_date)
    trend_rows = db.fetchall(
        f"""
        WITH counts AS (
            SELECT
                run_date,
                brand_name,
                COUNT(*) AS total_runs,
                SUM(CASE WHEN mentioned THEN 1 ELSE 0 END) AS mentioned_runs,
                AVG(CASE WHEN mentioned AND position IS NOT NULL THEN position END) AS avg_position,
                AVG(CASE WHEN mentioned THEN sentiment_score END) AS avg_sentiment
            FROM brand_mentions
            WHERE {where_sql}
            GROUP BY 1, 2
        ),
        totals AS (
            SELECT run_date, SUM(mentioned_runs) AS day_mentions FROM counts GROUP BY 1
        )
        SELECT
            c.run_date,
            c.brand_name,
            ROUND(100.0 * c.mentioned_runs / NULLIF(c.total_runs, 0), 1) AS mention_rate_pct,
            ROUND(100.0 * c.mentioned_runs / NULLIF(t.day_mentions, 0), 1) AS share_of_voice_pct,
            c.avg_position,
            c.avg_sentiment
        FROM counts c
        JOIN totals t ON c.run_date = t.run_date
        ORDER BY c.run_date ASC
        """,
        params,
    )

    dates_seen = sorted({str(r["run_date"]) for r in trend_rows})
    visibility_trend: list[dict[str, Any]] = []
    for d in dates_seen:
        point: dict[str, Any] = {"date": d}
        for r in trend_rows:
            if str(r["run_date"]) == d:
                point[r["brand_name"]] = float(r["mention_rate_pct"] or 0.0)
                if r["brand_name"] == target_brand:
                    point["visibility_score"] = compute_visibility_score(
                        float(r["mention_rate_pct"] or 0.0),
                        float(r["avg_position"]) if r["avg_position"] else None,
                        float(r["avg_sentiment"] or 0.0),
                        own_citation_share,
                    )
                    point["share_of_voice_pct"] = float(r["share_of_voice_pct"] or 0.0)
        visibility_trend.append(point)

    # Brand leaderboard
    leaderboard_rows = db.fetchall(
        f"""
        WITH agg AS (
            SELECT
                brand_name,
                BOOL_OR(is_primary_brand) AS is_primary_brand,
                COUNT(*) AS total_runs,
                SUM(CASE WHEN mentioned THEN 1 ELSE 0 END) AS mentioned_runs,
                AVG(CASE WHEN mentioned AND position IS NOT NULL THEN position END) AS avg_position,
                AVG(CASE WHEN mentioned THEN sentiment_score END) AS avg_sentiment
            FROM brand_mentions
            WHERE {where_sql}
            GROUP BY brand_name
        ),
        tot AS (SELECT SUM(mentioned_runs) AS total_m FROM agg)
        SELECT
            a.brand_name,
            a.is_primary_brand,
            a.mentioned_runs,
            ROUND(100.0 * a.mentioned_runs / NULLIF(a.total_runs, 0), 1) AS mention_rate_pct,
            ROUND(100.0 * a.mentioned_runs / NULLIF(t.total_m, 0), 1) AS share_of_voice_pct,
            ROUND(COALESCE(a.avg_position, 0.0), 2) AS avg_position,
            ROUND(COALESCE(a.avg_sentiment, 0.0), 3) AS avg_sentiment
        FROM agg a
        CROSS JOIN tot t
        ORDER BY share_of_voice_pct DESC
        """,
        params,
    )
    for row in leaderboard_rows:
        row["color"] = brand_colors.get(row["brand_name"], "#6366f1")
        row["visibility_score"] = compute_visibility_score(
            float(row["mention_rate_pct"] or 0.0),
            float(row["avg_position"]) if row["avg_position"] else None,
            float(row["avg_sentiment"] or 0.0),
            own_citation_share if row["brand_name"] == target_brand else 5.0,
        )

    # Prompt gap summary from SQL view
    gap_summary = db.fetchone(
        """
        SELECT
            COUNT(*) AS prompts_total,
            SUM(CASE WHEN gap_status = 'won' THEN 1 ELSE 0 END) AS prompts_won,
            SUM(CASE WHEN gap_status = 'partial' THEN 1 ELSE 0 END) AS prompts_partial,
            SUM(CASE WHEN gap_status = 'competitor_gap' THEN 1 ELSE 0 END) AS competitor_gaps
        FROM v_prompt_gaps
        """
    ) or {}

    # SERP summary from SQL view
    rank_summary = db.fetchone(
        """
        SELECT
            COUNT(*) AS keywords_total,
            ROUND(AVG(current_position), 1) AS avg_serp_rank,
            SUM(CASE WHEN current_position <= 3 THEN 1 ELSE 0 END) AS top3_keywords,
            SUM(CASE WHEN current_position <= 10 THEN 1 ELSE 0 END) AS top10_keywords,
            SUM(CASE WHEN delta_30d > 0 THEN 1 ELSE 0 END) AS rank_winners_30d,
            SUM(CASE WHEN delta_30d < 0 THEN 1 ELSE 0 END) AS rank_losers_30d
        FROM v_rank_summary
        """
    ) or {}

    # Weekly digest delta (latest date vs previous date in visibility_trend)
    vis_delta = 0.0
    if len(visibility_trend) >= 2:
        vis_delta = round(
            float(visibility_trend[-1].get("visibility_score", 0.0))
            - float(visibility_trend[-2].get("visibility_score", 0.0)),
            1,
        )

    top_rank_movers = db.fetchall(
        """
        SELECT keyword_id, keyword, current_position, delta_7d, delta_30d, search_volume
        FROM v_rank_summary
        ORDER BY ABS(delta_30d) DESC
        LIMIT 6
        """
    )

    date_bounds = db.fetchone("SELECT MIN(run_date) AS min_date, MAX(run_date) AS max_date FROM ai_runs") or {}

    return {
        "mode": mode,
        "target_brand": target_brand,
        "kpis": {
            "ai_visibility_score": visibility_score,
            "visibility_delta_wow": vis_delta,
            "mention_rate_pct": mention_rate,
            "share_of_voice_pct": sov_pct,
            "avg_position": avg_pos,
            "avg_sentiment": avg_sent,
            "total_citations": total_citations,
            "own_citation_share_pct": own_citation_share,
            "unique_cited_domains": int(cite_agg.get("unique_domains") or 0),
            "prompts_total": int(gap_summary.get("prompts_total") or 0),
            "prompts_won": int(gap_summary.get("prompts_won") or 0),
            "prompts_partial": int(gap_summary.get("prompts_partial") or 0),
            "competitor_gaps": int(gap_summary.get("competitor_gaps") or 0),
            "keywords_total": int(rank_summary.get("keywords_total") or 0),
            "avg_serp_rank": float(rank_summary.get("avg_serp_rank") or 0.0),
            "top3_keywords": int(rank_summary.get("top3_keywords") or 0),
            "top10_keywords": int(rank_summary.get("top10_keywords") or 0),
            "rank_winners_30d": int(rank_summary.get("rank_winners_30d") or 0),
            "rank_losers_30d": int(rank_summary.get("rank_losers_30d") or 0),
        },
        "sov_by_engine": sov_by_engine,
        "visibility_trend": visibility_trend,
        "brand_leaderboard": leaderboard_rows,
        "weekly_digest": {
            "visibility_delta_wow": vis_delta,
            "top_rank_movers": top_rank_movers,
        },
        "meta": {
            "min_date": _iso(date_bounds.get("min_date")),
            "max_date": _iso(date_bounds.get("max_date")),
            "brands": brands_list,
            "engines": engines_order,
        },
    }


# ---------------------------------------------------------------------------
# Prompt Explorer & CRUD & CSV Import
# ---------------------------------------------------------------------------

@router.get("/prompts")
def list_prompts(
    intent: str | None = Query(default=None),
    product_line: str | None = Query(default=None),
    gap_status: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> dict[str, Any]:
    db = get_db()
    base_where = ["1=1"]
    base_params: list[Any] = []
    if intent and intent != "all":
        base_where.append("intent = ?")
        base_params.append(intent)
    if product_line and product_line != "all":
        base_where.append("product_line = ?")
        base_params.append(product_line)
    if search:
        base_where.append("LOWER(prompt_text) LIKE ?")
        base_params.append(f"%{search.lower()}%")

    count_rows = db.fetchall(
        f"""
        SELECT gap_status, COUNT(*) AS cnt
        FROM v_prompt_gaps
        WHERE {' AND '.join(base_where)}
        GROUP BY gap_status
        """,
        base_params,
    )
    status_counts = {"all": 0, "won": 0, "partial": 0, "competitor_gap": 0, "unclaimed": 0}
    for cr in count_rows:
        st = str(cr["gap_status"] or "unclaimed")
        cnt = int(cr["cnt"] or 0)
        status_counts["all"] += cnt
        if st in status_counts:
            status_counts[st] = cnt

    where = list(base_where)
    params = list(base_params)
    if gap_status and gap_status != "all":
        where.append("gap_status = ?")
        params.append(gap_status)

    rows = db.fetchall(
        f"""
        SELECT *
        FROM v_prompt_gaps
        WHERE {' AND '.join(where)}
        ORDER BY
            CASE gap_status
                WHEN 'competitor_gap' THEN 1
                WHEN 'partial' THEN 2
                WHEN 'won' THEN 3
                ELSE 4
            END,
            brand_visibility_pct ASC,
            prompt_text ASC
        """,
        params,
    )

    # Latest run cell status per prompt x engine
    matrix_rows = db.fetchall(
        """
        WITH latest AS (
            SELECT
                r.id AS run_id,
                r.prompt_id,
                r.engine,
                r.model,
                r.run_date,
                r.sentiment_score,
                r.sentiment_label,
                ROW_NUMBER() OVER (PARTITION BY r.prompt_id, r.engine ORDER BY r.run_date DESC, r.run_timestamp DESC) AS rn
            FROM ai_runs r
        )
        SELECT
            l.prompt_id,
            l.engine,
            l.run_id,
            l.model,
            l.run_date,
            l.sentiment_score,
            l.sentiment_label,
            MAX(CASE WHEN bm.is_primary_brand AND bm.mentioned THEN 1 ELSE 0 END) AS mentioned,
            MIN(CASE WHEN bm.is_primary_brand AND bm.mentioned THEN bm.position END) AS position,
            SUM(CASE WHEN NOT bm.is_primary_brand AND bm.mentioned THEN 1 ELSE 0 END) AS competitor_count
        FROM latest l
        LEFT JOIN brand_mentions bm ON bm.run_id = l.run_id
        WHERE l.rn = 1
        GROUP BY 1, 2, 3, 4, 5, 6, 7
        """
    )

    matrix_by_prompt: dict[str, dict[str, Any]] = {}
    for m in matrix_rows:
        matrix_by_prompt.setdefault(m["prompt_id"], {})[m["engine"]] = {
            "run_id": m["run_id"],
            "model": m["model"],
            "run_date": _iso(m["run_date"]),
            "mentioned": bool(m["mentioned"]),
            "position": m["position"],
            "competitor_count": int(m["competitor_count"] or 0),
            "sentiment_score": float(m["sentiment_score"] or 0.0),
            "sentiment_label": m["sentiment_label"],
        }

    items = []
    for r in rows:
        items.append(
            {
                "prompt_id": r["prompt_id"],
                "prompt_text": r["prompt_text"],
                "intent": r["intent"],
                "product_line": r["product_line"],
                "tags": json.loads(r["tags_json"] or "[]"),
                "engines_tested": int(r["engines_tested"] or 0),
                "engines_mentioned": int(r["engines_mentioned"] or 0),
                "brand_visibility_pct": float(r["brand_visibility_pct"] or 0.0),
                "avg_brand_position": float(r["avg_brand_position"]) if r["avg_brand_position"] is not None else None,
                "total_competitor_mentions": int(r["total_competitor_mentions"] or 0),
                "cited_url_count": int(r["cited_url_count"] or 0),
                "own_cited_urls": int(r["own_cited_urls"] or 0),
                "last_run_date": _iso(r["last_run_date"]),
                "gap_status": r["gap_status"],
                "engines": matrix_by_prompt.get(r["prompt_id"], {}),
            }
        )

    filters = {
        "intents": [r["intent"] for r in db.fetchall("SELECT DISTINCT intent FROM prompts WHERE active = TRUE ORDER BY intent")],
        "product_lines": [r["product_line"] for r in db.fetchall("SELECT DISTINCT product_line FROM prompts WHERE active = TRUE ORDER BY product_line")],
    }
    return {"items": items, "total": len(items), "status_counts": status_counts, "filters": filters}


@router.post("/prompts")
def create_prompt(payload: PromptCreate) -> dict[str, Any]:
    db = get_db()
    pid = f"prompt-{uuid.uuid4().hex[:8]}"
    db.execute(
        "INSERT INTO prompts (id, text, intent, product_line, tags_json, active) VALUES (?, ?, ?, ?, ?, TRUE)",
        [pid, payload.text.strip(), payload.intent.strip(), payload.product_line.strip(), json.dumps(payload.tags)],
    )
    run_models(db)
    return {"id": pid, "text": payload.text.strip(), "intent": payload.intent, "product_line": payload.product_line}


@router.delete("/prompts/{prompt_id}")
def delete_prompt(prompt_id: str) -> dict[str, Any]:
    db = get_db()
    existing = db.fetchone("SELECT id FROM prompts WHERE id = ? AND active = TRUE", [prompt_id])
    if not existing:
        raise HTTPException(status_code=404, detail="Prompt not found")
    db.execute("UPDATE prompts SET active = FALSE WHERE id = ?", [prompt_id])
    run_models(db)
    return {"status": "deleted", "prompt_id": prompt_id}


@router.post("/prompts/import")
def import_prompts_csv(payload: PromptImportRequest) -> dict[str, Any]:
    """Import prompts from CSV text (columns: text/prompt, intent, product_line, tags)."""
    db = get_db()
    reader = csv.DictReader(io.StringIO(payload.csv_text.strip()))
    rows_to_insert = []
    for row in reader:
        norm = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        text = norm.get("text") or norm.get("prompt") or norm.get("question") or ""
        if len(text) < 3:
            continue
        intent = norm.get("intent") or "commercial"
        pline = norm.get("product_line") or norm.get("category") or "General"
        raw_tags = norm.get("tags") or ""
        tags = [t.strip() for t in raw_tags.split("|") if t.strip()] if raw_tags else []
        rows_to_insert.append((f"prompt-{uuid.uuid4().hex[:8]}", text, intent, pline, json.dumps(tags), True))

    if not rows_to_insert:
        raise HTTPException(status_code=400, detail="No valid prompts found in CSV. Include a 'text' or 'prompt' header.")

    db.executemany(
        "INSERT INTO prompts (id, text, intent, product_line, tags_json, active) VALUES (?, ?, ?, ?, ?, ?)",
        rows_to_insert,
    )
    run_models(db)
    return {"status": "ok", "imported": len(rows_to_insert)}


@router.get("/prompts/{prompt_id}/runs")
def get_prompt_runs(prompt_id: str, engine: str | None = Query(default=None)) -> dict[str, Any]:
    db = get_db()
    prompt = db.fetchone("SELECT id, text, intent, product_line, tags_json FROM prompts WHERE id = ?", [prompt_id])
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt not found")

    where = ["prompt_id = ?"]
    params: list[Any] = [prompt_id]
    if engine and engine != "all":
        where.append("engine = ?")
        params.append(engine)

    runs = db.fetchall(
        f"""
        SELECT id, prompt_id, engine, model, source_label, run_date, run_timestamp,
               answer_text, sentiment_score, sentiment_label, latency_ms, is_demo
        FROM ai_runs
        WHERE {' AND '.join(where)}
        ORDER BY run_date DESC, run_timestamp DESC
        LIMIT 32
        """,
        params,
    )

    run_ids = [r["id"] for r in runs]
    mentions_by_run: dict[str, list[dict[str, Any]]] = {}
    citations_by_run: dict[str, list[dict[str, Any]]] = {}

    if run_ids:
        ph = ",".join("?" for _ in run_ids)
        for m in db.fetchall(
            f"""
            SELECT run_id, brand_name, is_primary_brand, mentioned, position, mention_count, sentiment_score, snippet
            FROM brand_mentions
            WHERE run_id IN ({ph})
            ORDER BY COALESCE(position, 999) ASC, brand_name ASC
            """,
            run_ids,
        ):
            mentions_by_run.setdefault(m["run_id"], []).append(m)

        for c in db.fetchall(
            f"""
            SELECT run_id, url, domain, title, page_type, position, is_own_domain, is_competitor_domain
            FROM citations
            WHERE run_id IN ({ph})
            ORDER BY position ASC
            """,
            run_ids,
        ):
            citations_by_run.setdefault(c["run_id"], []).append(c)

    enriched = []
    for r in runs:
        enriched.append(
            {
                **r,
                "run_date": _iso(r["run_date"]),
                "run_timestamp": _iso(r["run_timestamp"]),
                "mentions": mentions_by_run.get(r["id"], []),
                "citations": citations_by_run.get(r["id"], []),
            }
        )

    return {
        "prompt": {
            "id": prompt["id"],
            "text": prompt["text"],
            "intent": prompt["intent"],
            "product_line": prompt["product_line"],
            "tags": json.loads(prompt["tags_json"] or "[]"),
        },
        "runs": enriched,
    }


# ---------------------------------------------------------------------------
# Blueprint Endpoints: GET /api/gaps?brand=  &  POST /api/brief
# ---------------------------------------------------------------------------

@router.get("/gaps")
def get_gaps(
    brand: str | None = Query(default=None),
    product_line: str | None = Query(default=None),
) -> dict[str, Any]:
    """Prompts where competitors are mentioned/cited and the target brand is missing, plus cited pages."""
    db = get_db()
    primary = _get_primary_brand(db)
    target_brand = brand or primary["name"]

    where = ["p.active = TRUE"]
    params: list[Any] = [target_brand, target_brand, target_brand]
    if product_line and product_line != "all":
        where.append("p.product_line = ?")
        params.append(product_line)

    rows = db.fetchall(
        f"""
        WITH latest AS (
            SELECT
                r.id AS run_id,
                r.prompt_id,
                r.engine,
                r.run_date,
                ROW_NUMBER() OVER (PARTITION BY r.prompt_id, r.engine ORDER BY r.run_date DESC, r.run_timestamp DESC) AS rn
            FROM ai_runs r
        ),
        cur AS (SELECT * FROM latest WHERE rn = 1),
        agg AS (
            SELECT
                c.prompt_id,
                COUNT(DISTINCT c.engine) AS engines_tested,
                SUM(CASE WHEN bm.brand_name = ? AND bm.mentioned THEN 1 ELSE 0 END) AS brand_mentions,
                SUM(CASE WHEN bm.brand_name != ? AND bm.mentioned THEN 1 ELSE 0 END) AS competitor_mentions,
                LIST(DISTINCT CASE WHEN bm.brand_name != ? AND bm.mentioned THEN bm.brand_name END) AS winning_competitors
            FROM cur c
            LEFT JOIN brand_mentions bm ON bm.run_id = c.run_id
            GROUP BY c.prompt_id
        )
        SELECT
            p.id AS prompt_id,
            p.text AS prompt_text,
            p.intent,
            p.product_line,
            a.engines_tested,
            a.brand_mentions,
            a.competitor_mentions,
            a.winning_competitors
        FROM prompts p
        JOIN agg a ON p.id = a.prompt_id
        WHERE {' AND '.join(where)}
          AND a.brand_mentions < a.engines_tested
          AND a.competitor_mentions > 0
        ORDER BY a.brand_mentions ASC, a.competitor_mentions DESC
        """,
        params,
    )

    items = []
    for r in rows:
        cited = db.fetchall(
            """
            SELECT url, domain, ANY_VALUE(title) AS title, ANY_VALUE(page_type) AS page_type,
                   COUNT(*) AS cite_count, BOOL_OR(is_own_domain) AS is_own_domain,
                   BOOL_OR(is_competitor_domain) AS is_competitor_domain
            FROM citations
            WHERE prompt_id = ?
            GROUP BY url, domain
            ORDER BY cite_count DESC
            LIMIT 6
            """,
            [r["prompt_id"]],
        )
        comps = [c for c in (r["winning_competitors"] or []) if c]
        items.append(
            {
                "prompt_id": r["prompt_id"],
                "prompt_text": r["prompt_text"],
                "intent": r["intent"],
                "product_line": r["product_line"],
                "engines_tested": int(r["engines_tested"] or 0),
                "brand_mentions": int(r["brand_mentions"] or 0),
                "competitor_mentions": int(r["competitor_mentions"] or 0),
                "winning_competitors": comps,
                "cited_pages": cited,
            }
        )

    return {"brand": target_brand, "total": len(items), "gaps": items}


@router.post("/brief")
def create_content_brief(payload: BriefRequest) -> dict[str, Any]:
    """Generate a structured GEO content brief from the top cited pages for a prompt."""
    db = get_db()
    prompt = db.fetchone("SELECT id, text, intent, product_line FROM prompts WHERE id = ?", [payload.prompt_id])
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt not found")

    primary = _get_primary_brand(db)
    comp_rows = db.fetchall(
        """
        SELECT brand_name, COUNT(*) AS cnt
        FROM brand_mentions
        WHERE prompt_id = ? AND mentioned = TRUE AND is_primary_brand = FALSE
        GROUP BY brand_name
        ORDER BY cnt DESC
        LIMIT 5
        """,
        [payload.prompt_id],
    )
    winning_comps = [r["brand_name"] for r in comp_rows]

    cited = db.fetchall(
        """
        SELECT url, domain, ANY_VALUE(title) AS title, ANY_VALUE(page_type) AS page_type,
               BOOL_OR(is_own_domain) AS is_own_domain, BOOL_OR(is_competitor_domain) AS is_competitor_domain,
               COUNT(*) AS cite_count
        FROM citations
        WHERE prompt_id = ?
        GROUP BY url, domain
        ORDER BY cite_count DESC
        LIMIT 10
        """,
        [payload.prompt_id],
    )

    cited_urls = [c["url"] for c in cited]
    crawled_entities: list[str] = []
    if cited_urls:
        ph = ",".join("?" for _ in cited_urls)
        for cp in db.fetchall(f"SELECT entities_json FROM crawled_pages WHERE url IN ({ph})", cited_urls):
            crawled_entities.extend(json.loads(cp["entities_json"] or "[]"))

    brief = generate_rule_based_brief(
        prompt_text=prompt["text"],
        product_line=prompt["product_line"],
        primary_brand=primary["name"],
        competitors_winning=winning_comps,
        cited_urls=cited,
        crawled_entities=crawled_entities,
    )

    brief_id = f"brief-{uuid.uuid4().hex[:10]}"
    db.execute(
        """
        INSERT INTO content_briefs (id, prompt_id, prompt_text, generator, brief_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        [
            brief_id,
            prompt["id"],
            prompt["text"],
            "rule_based",
            json.dumps(brief),
            datetime.now(timezone.utc).replace(tzinfo=None),
        ],
    )
    return {"id": brief_id, "generator": "rule_based", "brief": brief}


# ---------------------------------------------------------------------------
# Citation Sources Leaderboard
# ---------------------------------------------------------------------------

@router.get("/citations")
def get_citations(
    engine: str | None = Query(default=None),
    page_type: str | None = Query(default=None),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    search: str | None = Query(default=None),
    exclude_own: bool = Query(default=False),
) -> dict[str, Any]:
    db = get_db()
    parsed_start = _parse_iso_date(start_date, "start_date")
    parsed_end = _parse_iso_date(end_date, "end_date")
    if parsed_start and parsed_end and parsed_start > parsed_end:
        raise HTTPException(status_code=400, detail="start_date cannot be after end_date.")

    where = ["1=1"]
    params: list[Any] = []
    if engine and engine != "all":
        where.append("engine = ?")
        params.append(engine)
    if page_type and page_type != "all":
        where.append("page_type = ?")
        params.append(page_type)
    if parsed_start:
        where.append("run_date >= ?")
        params.append(parsed_start)
    if parsed_end:
        where.append("run_date <= ?")
        params.append(parsed_end)
    if search:
        where.append("LOWER(domain) LIKE ?")
        params.append(f"%{search.lower()}%")
    if exclude_own:
        where.append("is_own_domain = FALSE")

    where_sql = " AND ".join(where)

    domains = db.fetchall(
        f"""
        WITH filtered AS (
            SELECT * FROM citations WHERE {where_sql}
        ),
        tot AS (SELECT COUNT(*) AS grand_total FROM filtered)
        SELECT
            f.domain,
            ANY_VALUE(f.page_type) AS page_type,
            BOOL_OR(f.is_own_domain) AS is_own_domain,
            BOOL_OR(f.is_competitor_domain) AS is_competitor_domain,
            COUNT(*) AS citation_count,
            ROUND(100.0 * COUNT(*) / NULLIF(MAX(t.grand_total), 0), 2) AS citation_share_pct,
            COUNT(DISTINCT f.url) AS unique_urls,
            COUNT(DISTINCT f.prompt_id) AS unique_prompts,
            COUNT(DISTINCT f.engine) AS engines_count,
            SUM(CASE WHEN f.engine = 'chatgpt' THEN 1 ELSE 0 END) AS chatgpt_citations,
            SUM(CASE WHEN f.engine = 'perplexity' THEN 1 ELSE 0 END) AS perplexity_citations,
            SUM(CASE WHEN f.engine = 'gemini' THEN 1 ELSE 0 END) AS gemini_citations,
            SUM(CASE WHEN f.engine = 'claude' THEN 1 ELSE 0 END) AS claude_citations,
            ROUND(AVG(f.position), 2) AS avg_citation_rank,
            MAX(f.run_date) AS last_cited_date
        FROM filtered f
        CROSS JOIN tot t
        GROUP BY f.domain
        ORDER BY citation_count DESC
        """,
        params,
    )

    # Top URLs per domain
    top_urls_rows = db.fetchall(
        f"""
        SELECT domain, url, ANY_VALUE(title) AS title, COUNT(*) AS cite_count, COUNT(DISTINCT prompt_id) AS prompt_count
        FROM citations
        WHERE {where_sql}
        GROUP BY domain, url
        ORDER BY cite_count DESC
        """,
        params,
    )
    urls_by_domain: dict[str, list[dict[str, Any]]] = {}
    for u in top_urls_rows:
        bucket = urls_by_domain.setdefault(u["domain"], [])
        if len(bucket) < 5:
            bucket.append(
                {
                    "url": u["url"],
                    "title": u["title"],
                    "cite_count": int(u["cite_count"]),
                    "prompt_count": int(u["prompt_count"]),
                }
            )

    for d in domains:
        d["last_cited_date"] = _iso(d["last_cited_date"])
        ptype = d["page_type"]
        if d["is_own_domain"]:
            priority = 0.0
        elif d["is_competitor_domain"]:
            priority = round(float(d["unique_prompts"]) * 1.5, 1)
        elif ptype in ("listicle", "editorial", "review_site"):
            priority = round(float(d["citation_count"]) * 1.4 + float(d["engines_count"]) * 8.0, 1)
        elif ptype in ("reddit", "youtube"):
            priority = round(float(d["citation_count"]) * 1.2 + float(d["engines_count"]) * 6.0, 1)
        else:
            priority = round(float(d["citation_count"]), 1)
        d["outreach_priority"] = priority
        d["top_urls"] = urls_by_domain.get(d["domain"], [])

    # Breakdown by page_type
    by_type = db.fetchall(
        f"""
        SELECT page_type, COUNT(*) AS citation_count, COUNT(DISTINCT domain) AS domain_count
        FROM citations
        WHERE {where_sql}
        GROUP BY page_type
        ORDER BY citation_count DESC
        """,
        params,
    )

    return {
        "items": domains,
        "total_domains": len(domains),
        "by_page_type": by_type,
    }


# ---------------------------------------------------------------------------
# SERP Rank Tracker
# ---------------------------------------------------------------------------

@router.get("/ranks")
def get_ranks(
    intent: str | None = Query(default=None),
    product_line: str | None = Query(default=None),
    filter_mode: str | None = Query(default="all", alias="filter"),
    search: str | None = Query(default=None),
) -> dict[str, Any]:
    db = get_db()
    where = ["1=1"]
    params: list[Any] = []
    if intent and intent != "all":
        where.append("intent = ?")
        params.append(intent)
    if product_line and product_line != "all":
        where.append("product_line = ?")
        params.append(product_line)
    if search:
        where.append("LOWER(keyword) LIKE ?")
        params.append(f"%{search.lower()}%")
    if filter_mode == "winners":
        where.append("delta_30d > 0")
    elif filter_mode == "losers":
        where.append("delta_30d < 0")
    elif filter_mode == "top3":
        where.append("current_position <= 3")
    elif filter_mode == "top10":
        where.append("current_position <= 10")
    elif filter_mode == "ai_overview":
        where.append("serp_features_json LIKE '%AI Overview%'")

    rows = db.fetchall(
        f"""
        SELECT *
        FROM v_rank_summary
        WHERE {' AND '.join(where)}
        ORDER BY COALESCE(current_position, 999) ASC, search_volume DESC
        """,
        params,
    )

    # Fetch sparkline series (sample every 3rd day over last 90d -> ~30 points)
    hist_rows = db.fetchall(
        """
        WITH ranked AS (
            SELECT
                keyword_id,
                rank_date,
                position,
                ROW_NUMBER() OVER (PARTITION BY keyword_id ORDER BY rank_date ASC) AS rn,
                COUNT(*) OVER (PARTITION BY keyword_id) AS cnt
            FROM serp_ranks
        )
        SELECT keyword_id, rank_date, position
        FROM ranked
        WHERE rn = 1 OR rn = cnt OR (rn % 4 = 0)
        ORDER BY keyword_id, rank_date ASC
        """
    )
    spark_map: dict[str, list[dict[str, Any]]] = {}
    for h in hist_rows:
        spark_map.setdefault(h["keyword_id"], []).append(
            {"date": _iso(h["rank_date"]), "position": h["position"]}
        )

    items = []
    for r in rows:
        items.append(
            {
                "keyword_id": r["keyword_id"],
                "keyword": r["keyword"],
                "target_domain": r["target_domain"],
                "intent": r["intent"],
                "product_line": r["product_line"],
                "search_volume": int(r["search_volume"] or 0),
                "cpc": float(r["cpc"] or 0.0),
                "latest_date": _iso(r["latest_date"]),
                "current_position": r["current_position"],
                "position_7d_ago": r["position_7d_ago"],
                "position_30d_ago": r["position_30d_ago"],
                "delta_7d": int(r["delta_7d"] or 0),
                "delta_30d": int(r["delta_30d"] or 0),
                "best_position": r["best_position"],
                "worst_position": r["worst_position"],
                "avg_position_90d": float(r["avg_position_90d"]) if r["avg_position_90d"] is not None else None,
                "ranking_url": r["ranking_url"],
                "serp_features": json.loads(r["serp_features_json"] or "[]"),
                "source": r["source"],
                "sparkline": spark_map.get(r["keyword_id"], []),
            }
        )

    raw_summary = db.fetchone(
        """
        SELECT
            COUNT(*) AS total_keywords,
            ROUND(AVG(current_position), 1) AS avg_position,
            COALESCE(SUM(CASE WHEN current_position <= 3 THEN 1 ELSE 0 END), 0) AS top3,
            COALESCE(SUM(CASE WHEN current_position <= 10 THEN 1 ELSE 0 END), 0) AS top10,
            COALESCE(SUM(CASE WHEN delta_30d > 0 THEN 1 ELSE 0 END), 0) AS winners_30d,
            COALESCE(SUM(CASE WHEN delta_30d < 0 THEN 1 ELSE 0 END), 0) AS losers_30d,
            COALESCE(SUM(CASE WHEN serp_features_json LIKE '%AI Overview%' THEN 1 ELSE 0 END), 0) AS ai_overview_count
        FROM v_rank_summary
        """
    ) or {}
    summary = {
        "total_keywords": int(raw_summary.get("total_keywords") or 0),
        "avg_position": float(raw_summary["avg_position"]) if raw_summary.get("avg_position") is not None else 0.0,
        "top3": int(raw_summary.get("top3") or 0),
        "top10": int(raw_summary.get("top10") or 0),
        "winners_30d": int(raw_summary.get("winners_30d") or 0),
        "losers_30d": int(raw_summary.get("losers_30d") or 0),
        "ai_overview_count": int(raw_summary.get("ai_overview_count") or 0),
    }

    filters = {
        "intents": [r["intent"] for r in db.fetchall("SELECT DISTINCT intent FROM keywords WHERE active = TRUE ORDER BY intent")],
        "product_lines": [r["product_line"] for r in db.fetchall("SELECT DISTINCT product_line FROM keywords WHERE active = TRUE ORDER BY product_line")],
    }
    return {"items": items, "total": len(items), "summary": summary, "filters": filters}


@router.get("/ranks/{keyword_id}/history")
def get_rank_history(
    keyword_id: str,
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> dict[str, Any]:
    db = get_db()
    kw = db.fetchone("SELECT * FROM v_rank_summary WHERE keyword_id = ?", [keyword_id])
    if not kw:
        raise HTTPException(status_code=404, detail="Keyword not found")

    parsed_start = _parse_iso_date(start_date, "start_date")
    parsed_end = _parse_iso_date(end_date, "end_date")
    if parsed_start and parsed_end and parsed_start > parsed_end:
        raise HTTPException(status_code=400, detail="start_date cannot be after end_date.")

    where = ["keyword_id = ?"]
    params: list[Any] = [keyword_id]
    if parsed_start:
        where.append("rank_date >= ?")
        params.append(parsed_start)
    if parsed_end:
        where.append("rank_date <= ?")
        params.append(parsed_end)

    rows = db.fetchall(
        f"""
        SELECT rank_date, position, ranking_url, serp_features_json, top_competitors_json, source
        FROM serp_ranks
        WHERE {' AND '.join(where)}
        ORDER BY rank_date ASC
        """,
        params,
    )
    history = [
        {
            "date": _iso(r["rank_date"]),
            "position": r["position"],
            "ranking_url": r["ranking_url"],
            "serp_features": json.loads(r["serp_features_json"] or "[]"),
            "top_competitors": json.loads(r["top_competitors_json"] or "[]"),
            "source": r["source"],
        }
        for r in rows
    ]
    return {
        "keyword": {
            "keyword_id": kw["keyword_id"],
            "keyword": kw["keyword"],
            "target_domain": kw["target_domain"],
            "current_position": kw["current_position"],
            "delta_7d": int(kw["delta_7d"] or 0),
            "delta_30d": int(kw["delta_30d"] or 0),
            "search_volume": int(kw["search_volume"] or 0),
            "ranking_url": kw["ranking_url"],
            "serp_features": json.loads(kw["serp_features_json"] or "[]"),
        },
        "history": history,
    }


@router.post("/ranks/keywords")
def create_keyword(payload: KeywordCreate) -> dict[str, Any]:
    db = get_db()
    primary = _get_primary_brand(db)
    domain = payload.target_domain.strip() or (primary["domains"][0] if primary["domains"] else "solisandcove.com")
    kid = f"kw-{uuid.uuid4().hex[:8]}"
    db.execute(
        """
        INSERT INTO keywords (id, keyword, target_domain, intent, product_line, search_volume, cpc, active)
        VALUES (?, ?, ?, ?, ?, ?, ?, TRUE)
        """,
        [kid, payload.keyword.strip(), extract_domain(domain) or domain, payload.intent, payload.product_line, payload.search_volume, payload.cpc],
    )
    run_models(db)
    return {"id": kid, "keyword": payload.keyword.strip(), "target_domain": domain}


@router.delete("/ranks/keywords/{keyword_id}")
def delete_keyword(keyword_id: str) -> dict[str, Any]:
    db = get_db()
    existing = db.fetchone("SELECT id FROM keywords WHERE id = ? AND active = TRUE", [keyword_id])
    if not existing:
        raise HTTPException(status_code=404, detail="Keyword not found")
    db.execute("UPDATE keywords SET active = FALSE WHERE id = ?", [keyword_id])
    run_models(db)
    return {"status": "deleted", "keyword_id": keyword_id}


# ---------------------------------------------------------------------------
# Competitor Content Intel & Gap Analyzer
# ---------------------------------------------------------------------------

@router.get("/content/gaps")
def list_content_gaps() -> dict[str, Any]:
    db = get_db()
    rows = db.fetchall("SELECT * FROM content_gaps ORDER BY created_at DESC")
    gaps = [
        {
            "id": r["id"],
            "own_url": r["own_url"],
            "competitor_url": r["competitor_url"],
            "competitor_domain": r["competitor_domain"],
            "own_word_count": int(r["own_word_count"] or 0),
            "competitor_word_count": int(r["competitor_word_count"] or 0),
            "own_heading_count": int(r["own_heading_count"] or 0),
            "competitor_heading_count": int(r["competitor_heading_count"] or 0),
            "coverage_score": float(r["coverage_score"] or 0.0),
            "missing_headings": json.loads(r["missing_headings_json"] or "[]"),
            "missing_keywords": json.loads(r["missing_keywords_json"] or "[]"),
            "shared_keywords": json.loads(r["shared_keywords_json"] or "[]"),
            "recommendations": json.loads(r["recommendations_json"] or "[]"),
            "created_at": _iso(r["created_at"]),
        }
        for r in rows
    ]

    pages = db.fetchall(
        "SELECT id, url, domain, title, page_type, word_count, headings_json, entities_json, fetch_method, fetched_at FROM crawled_pages ORDER BY fetched_at DESC"
    )
    crawled = [
        {
            "id": p["id"],
            "url": p["url"],
            "domain": p["domain"],
            "title": p["title"],
            "page_type": p["page_type"],
            "word_count": int(p["word_count"] or 0),
            "headings": json.loads(p["headings_json"] or "[]"),
            "entities": json.loads(p["entities_json"] or "[]"),
            "fetch_method": p["fetch_method"],
            "fetched_at": _iso(p["fetched_at"]),
        }
        for p in pages
    ]

    suggested_targets = db.fetchall(
        """
        SELECT url, domain, ANY_VALUE(title) AS title, ANY_VALUE(page_type) AS page_type, COUNT(*) AS cite_count
        FROM citations
        WHERE is_own_domain = FALSE
        GROUP BY url, domain
        ORDER BY cite_count DESC
        LIMIT 12
        """
    )

    return {"gaps": gaps, "crawled_pages": crawled, "suggested_targets": suggested_targets}


@router.post("/content/analyze")
async def analyze_content_gap(payload: ContentAnalyzeRequest) -> dict[str, Any]:
    """User-triggered URL comparison: uses cached crawled_pages or fetches live via Jina/Crawl4AI/HTML."""
    db = get_db()
    brands = db.fetchall("SELECT domains_json, is_primary FROM brands")
    own_domains = {d for b in brands if b["is_primary"] for d in json.loads(b["domains_json"] or "[]")}
    comp_domains = {d for b in brands if not b["is_primary"] for d in json.loads(b["domains_json"] or "[]")}

    async def load_or_fetch(url: str) -> dict[str, Any]:
        cleaned = url.strip()
        if not cleaned.startswith(("http://", "https://")):
            cleaned = f"https://{cleaned}"
        if not payload.force_refresh:
            cached = db.fetchone("SELECT * FROM crawled_pages WHERE url = ?", [cleaned])
            if cached:
                return {
                    "url": cached["url"],
                    "domain": cached["domain"],
                    "title": cached["title"],
                    "page_type": cached["page_type"],
                    "word_count": int(cached["word_count"] or 0),
                    "headings": json.loads(cached["headings_json"] or "[]"),
                    "entities": json.loads(cached["entities_json"] or "[]"),
                    "markdown": cached["markdown_excerpt"] or "",
                    "markdown_excerpt": cached["markdown_excerpt"] or "",
                    "fetch_method": f"cached ({cached['fetch_method']})",
                }
        try:
            fetched = await fetch_url_content(cleaned, own_domains, comp_domains)
            upsert_crawled_page(db, fetched)
            return fetched
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Failed to fetch {cleaned}: {exc}") from exc

    own_page = await load_or_fetch(payload.own_url)
    comp_page = await load_or_fetch(payload.competitor_url)
    gap = compute_content_gap(own_page, comp_page)

    gap_id = f"gap-{uuid.uuid4().hex[:10]}"
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    db.execute(
        """
        INSERT INTO content_gaps
        (id, own_url, competitor_url, competitor_domain, own_word_count, competitor_word_count,
         own_heading_count, competitor_heading_count, coverage_score, missing_headings_json,
         missing_keywords_json, shared_keywords_json, recommendations_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            gap_id,
            gap["own_url"],
            gap["competitor_url"],
            gap["competitor_domain"],
            gap["own_word_count"],
            gap["competitor_word_count"],
            gap["own_heading_count"],
            gap["competitor_heading_count"],
            gap["coverage_score"],
            json.dumps(gap["missing_headings"]),
            json.dumps(gap["missing_keywords"]),
            json.dumps(gap["shared_keywords"]),
            json.dumps(gap["recommendations"]),
            now,
        ],
    )

    return {
        "id": gap_id,
        **gap,
        "own_fetch_method": own_page.get("fetch_method"),
        "competitor_fetch_method": comp_page.get("fetch_method"),
        "created_at": now.isoformat(),
    }


# ---------------------------------------------------------------------------
# Settings, Env Management & Live Triggers
# ---------------------------------------------------------------------------

@router.get("/settings")
def get_settings() -> dict[str, Any]:
    db = get_db()
    brands = [
        {
            "id": b["id"],
            "name": b["name"],
            "domains": json.loads(b["domains_json"] or "[]"),
            "is_primary": bool(b["is_primary"]),
            "color": b["color"],
        }
        for b in db.fetchall("SELECT id, name, domains_json, is_primary, color FROM brands ORDER BY is_primary DESC, name ASC")
    ]
    return {
        "mode": _get_mode(db),
        "has_live_keys": has_any_live_key(),
        "configured_ai_engines": get_configured_ai_engines(),
        "serp_provider": get_active_serp_provider(),
        "duckdb_path": str(get_duckdb_path()),
        "seeded_at": db.get_meta("seeded_at", ""),
        "integrations": get_integrations_status(),
        "brands": brands,
    }


@router.post("/settings/env")
def update_env_settings(payload: EnvUpdateRequest) -> dict[str, Any]:
    if not payload.updates:
        raise HTTPException(status_code=400, detail="No configuration keys provided.")
    invalid_keys = [k for k in payload.updates if k not in ALLOWED_ENV_KEYS]
    if invalid_keys:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported configuration key(s): {', '.join(sorted(invalid_keys))}",
        )
    saved = save_env_updates(payload.updates)
    return {
        "status": "ok",
        "saved_keys": saved,
        "has_live_keys": has_any_live_key(),
        "configured_ai_engines": get_configured_ai_engines(),
        "serp_provider": get_active_serp_provider(),
        "integrations": get_integrations_status(),
    }


@router.put("/settings/brands")
def update_brands(payload: BrandsUpdateRequest) -> dict[str, Any]:
    if not payload.brands:
        raise HTTPException(status_code=400, detail="At least one brand is required")
    db = get_db()
    rows = []
    seen_ids: set[str] = set()
    has_primary = any(b.is_primary for b in payload.brands)
    for idx, b in enumerate(payload.brands):
        bid = (b.id or "").strip() or f"brand-{uuid.uuid4().hex[:8]}"
        if bid in seen_ids:
            raise HTTPException(status_code=400, detail=f"Duplicate brand id '{bid}'")
        seen_ids.add(bid)
        is_prim = b.is_primary if has_primary else (idx == 0)
        clean_domains = [extract_domain(d) or d.strip().lower() for d in b.domains if d.strip()]
        color = (b.color or "").strip() or "#6366f1"
        rows.append((bid, b.name.strip(), json.dumps(clean_domains), is_prim, color))
    db.replace_brands(rows)
    return {"status": "ok", "count": len(rows)}


@router.post("/actions/run-geo")
async def trigger_live_geo_run(payload: RunGeoRequest) -> dict[str, Any]:
    db = get_db()
    return await run_geo_prompts(db, prompt_ids=payload.prompt_ids, engines=payload.engines, limit=payload.limit)


@router.post("/actions/run-serp")
async def trigger_live_serp_run(payload: RunSerpRequest) -> dict[str, Any]:
    db = get_db()
    return await run_serp_checks(db, keyword_ids=payload.keyword_ids, limit=payload.limit)


@router.post("/actions/reset-demo")
def reset_demo() -> dict[str, Any]:
    db = get_db()
    counts = seed_demo_data(db, reset=True)
    return {"status": "ok", "mode": "demo", "counts": counts}


# ---------------------------------------------------------------------------
# CSV Export for Every Table
# ---------------------------------------------------------------------------

@router.get("/export/{dataset}")
def export_csv(dataset: str) -> StreamingResponse:
    db = get_db()
    if dataset == "prompts":
        rows = db.fetchall("SELECT * FROM v_prompt_gaps ORDER BY brand_visibility_pct ASC")
        cols = [
            "prompt_id", "prompt_text", "intent", "product_line", "engines_tested",
            "engines_mentioned", "brand_visibility_pct", "avg_brand_position",
            "total_competitor_mentions", "cited_url_count", "own_cited_urls", "gap_status", "last_run_date",
        ]
        return _csv_response("open-geo-seo-prompts.csv", cols, rows)

    if dataset == "gaps":
        data = get_gaps(brand=None, product_line=None)
        rows = [
            {
                "prompt_id": g["prompt_id"],
                "prompt_text": g["prompt_text"],
                "intent": g["intent"],
                "product_line": g["product_line"],
                "brand_mentions": g["brand_mentions"],
                "engines_tested": g["engines_tested"],
                "competitor_mentions": g["competitor_mentions"],
                "winning_competitors": ", ".join(g["winning_competitors"]),
                "top_cited_urls": " | ".join(c["url"] for c in g["cited_pages"]),
            }
            for g in data["gaps"]
        ]
        cols = [
            "prompt_id", "prompt_text", "intent", "product_line", "brand_mentions",
            "engines_tested", "competitor_mentions", "winning_competitors", "top_cited_urls",
        ]
        return _csv_response("open-geo-seo-gaps.csv", cols, rows)

    if dataset == "citations":
        rows = db.fetchall("SELECT * FROM v_citation_sources ORDER BY citation_count DESC")
        cols = [
            "domain", "page_type", "is_own_domain", "is_competitor_domain", "citation_count",
            "citation_share_pct", "unique_urls", "unique_prompts", "engines_count",
            "chatgpt_citations", "perplexity_citations", "gemini_citations", "claude_citations",
            "avg_citation_rank", "outreach_priority", "last_cited_date",
        ]
        return _csv_response("open-geo-seo-citations.csv", cols, rows)

    if dataset == "ranks":
        rows = db.fetchall("SELECT * FROM v_rank_summary ORDER BY COALESCE(current_position, 999) ASC")
        cols = [
            "keyword_id", "keyword", "target_domain", "intent", "product_line", "search_volume",
            "cpc", "current_position", "position_7d_ago", "position_30d_ago", "delta_7d", "delta_30d",
            "best_position", "worst_position", "avg_position_90d", "ranking_url", "serp_features_json", "latest_date",
        ]
        return _csv_response("open-geo-seo-ranks.csv", cols, rows)

    if dataset == "content_gaps":
        rows = db.fetchall("SELECT * FROM content_gaps ORDER BY created_at DESC")
        cols = [
            "id", "own_url", "competitor_url", "competitor_domain", "own_word_count",
            "competitor_word_count", "own_heading_count", "competitor_heading_count",
            "coverage_score", "missing_headings_json", "missing_keywords_json", "created_at",
        ]
        return _csv_response("open-geo-seo-content-gaps.csv", cols, rows)

    if dataset == "sov":
        rows = db.fetchall("SELECT * FROM v_share_of_voice ORDER BY run_date DESC, engine, share_of_voice_pct DESC")
        cols = [
            "week_start", "run_date", "engine", "brand_name", "is_primary_brand",
            "total_runs", "mentioned_runs", "mention_rate_pct", "share_of_voice_pct",
            "avg_position", "avg_sentiment",
        ]
        return _csv_response("open-geo-seo-share-of-voice.csv", cols, rows)

    raise HTTPException(status_code=404, detail=f"Unknown export dataset: {dataset}")

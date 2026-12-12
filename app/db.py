"""Thin DuckDB data-access layer designed for easy Postgres portability."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Sequence

import duckdb

from app.config import get_duckdb_path

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS app_meta (
    key VARCHAR PRIMARY KEY,
    value VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS brands (
    id VARCHAR PRIMARY KEY,
    name VARCHAR NOT NULL,
    domains_json VARCHAR NOT NULL,
    is_primary BOOLEAN DEFAULT FALSE,
    color VARCHAR DEFAULT '#6366f1',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS prompts (
    id VARCHAR PRIMARY KEY,
    text VARCHAR NOT NULL,
    intent VARCHAR NOT NULL,
    product_line VARCHAR NOT NULL,
    tags_json VARCHAR DEFAULT '[]',
    active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ai_runs (
    id VARCHAR PRIMARY KEY,
    prompt_id VARCHAR NOT NULL,
    engine VARCHAR NOT NULL,
    model VARCHAR NOT NULL,
    source_label VARCHAR DEFAULT 'api',
    run_date DATE NOT NULL,
    run_timestamp TIMESTAMP NOT NULL,
    answer_text VARCHAR NOT NULL,
    sentiment_score DOUBLE DEFAULT 0.0,
    sentiment_label VARCHAR DEFAULT 'neutral',
    latency_ms INTEGER DEFAULT 0,
    is_demo BOOLEAN DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS brand_mentions (
    id VARCHAR PRIMARY KEY,
    run_id VARCHAR NOT NULL,
    prompt_id VARCHAR NOT NULL,
    engine VARCHAR NOT NULL,
    run_date DATE NOT NULL,
    brand_name VARCHAR NOT NULL,
    is_primary_brand BOOLEAN DEFAULT FALSE,
    mentioned BOOLEAN NOT NULL,
    position INTEGER,
    mention_count INTEGER DEFAULT 0,
    sentiment_score DOUBLE DEFAULT 0.0,
    snippet VARCHAR DEFAULT ''
);

CREATE TABLE IF NOT EXISTS citations (
    id VARCHAR PRIMARY KEY,
    run_id VARCHAR NOT NULL,
    prompt_id VARCHAR NOT NULL,
    engine VARCHAR NOT NULL,
    run_date DATE NOT NULL,
    url VARCHAR NOT NULL,
    domain VARCHAR NOT NULL,
    title VARCHAR DEFAULT '',
    page_type VARCHAR DEFAULT 'other',
    position INTEGER DEFAULT 1,
    is_own_domain BOOLEAN DEFAULT FALSE,
    is_competitor_domain BOOLEAN DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS keywords (
    id VARCHAR PRIMARY KEY,
    keyword VARCHAR NOT NULL,
    target_domain VARCHAR NOT NULL,
    intent VARCHAR DEFAULT 'commercial',
    product_line VARCHAR DEFAULT 'General',
    search_volume INTEGER DEFAULT 0,
    cpc DOUBLE DEFAULT 0.0,
    active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS serp_ranks (
    id VARCHAR PRIMARY KEY,
    keyword_id VARCHAR NOT NULL,
    keyword VARCHAR NOT NULL,
    domain VARCHAR NOT NULL,
    rank_date DATE NOT NULL,
    position INTEGER,
    ranking_url VARCHAR DEFAULT '',
    serp_features_json VARCHAR DEFAULT '[]',
    source VARCHAR DEFAULT 'demo',
    top_competitors_json VARCHAR DEFAULT '[]',
    is_demo BOOLEAN DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS crawled_pages (
    id VARCHAR PRIMARY KEY,
    url VARCHAR UNIQUE NOT NULL,
    domain VARCHAR NOT NULL,
    title VARCHAR DEFAULT '',
    page_type VARCHAR DEFAULT 'other',
    word_count INTEGER DEFAULT 0,
    headings_json VARCHAR DEFAULT '[]',
    entities_json VARCHAR DEFAULT '[]',
    markdown_excerpt VARCHAR DEFAULT '',
    fetch_method VARCHAR DEFAULT 'direct',
    fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS content_gaps (
    id VARCHAR PRIMARY KEY,
    own_url VARCHAR NOT NULL,
    competitor_url VARCHAR NOT NULL,
    competitor_domain VARCHAR NOT NULL,
    own_word_count INTEGER DEFAULT 0,
    competitor_word_count INTEGER DEFAULT 0,
    own_heading_count INTEGER DEFAULT 0,
    competitor_heading_count INTEGER DEFAULT 0,
    coverage_score DOUBLE DEFAULT 0.0,
    missing_headings_json VARCHAR DEFAULT '[]',
    missing_keywords_json VARCHAR DEFAULT '[]',
    shared_keywords_json VARCHAR DEFAULT '[]',
    recommendations_json VARCHAR DEFAULT '[]',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS content_briefs (
    id VARCHAR PRIMARY KEY,
    prompt_id VARCHAR NOT NULL,
    prompt_text VARCHAR NOT NULL,
    generator VARCHAR DEFAULT 'rule_based',
    brief_json VARCHAR NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


class Database:
    """Thread-safe DuckDB wrapper with a clean relational query interface."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        if db_path == ":memory:":
            self.db_path = ":memory:"
            self._conn = duckdb.connect(":memory:")
        else:
            path = Path(db_path) if db_path is not None else get_duckdb_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            self.db_path = str(path)
            self._conn = duckdb.connect(self.db_path)
        self._lock = threading.RLock()
        self.init_schema()

    def init_schema(self) -> None:
        with self._lock:
            self._conn.execute(SCHEMA_SQL)

    def execute(self, sql: str, params: Sequence[Any] | None = None) -> None:
        with self._lock:
            if params is not None:
                self._conn.execute(sql, list(params))
            else:
                self._conn.execute(sql)

    def executemany(self, sql: str, rows: Sequence[Sequence[Any]]) -> None:
        if not rows:
            return
        with self._lock:
            self._conn.execute("BEGIN TRANSACTION")
            try:
                self._conn.executemany(sql, [list(r) for r in rows])
                self._conn.execute("COMMIT")
            except Exception:
                self._conn.execute("ROLLBACK")
                raise

    def fetchall(self, sql: str, params: Sequence[Any] | None = None) -> list[dict[str, Any]]:
        with self._lock:
            cur = self._conn.execute(sql, list(params)) if params is not None else self._conn.execute(sql)
            cols = [desc[0] for desc in cur.description] if cur.description else []
            return [dict(zip(cols, row)) for row in cur.fetchall()]

    def fetchone(self, sql: str, params: Sequence[Any] | None = None) -> dict[str, Any] | None:
        rows = self.fetchall(sql, params)
        return rows[0] if rows else None

    def scalar(self, sql: str, params: Sequence[Any] | None = None) -> Any:
        with self._lock:
            cur = self._conn.execute(sql, list(params)) if params is not None else self._conn.execute(sql)
            row = cur.fetchone()
            return row[0] if row else None

    def get_meta(self, key: str, default: str = "") -> str:
        val = self.scalar("SELECT value FROM app_meta WHERE key = ?", [key])
        return str(val) if val is not None else default

    def set_meta(self, key: str, value: str) -> None:
        self.execute(
            "INSERT OR REPLACE INTO app_meta (key, value) VALUES (?, ?)",
            [key, value],
        )

    def clear_all_data(self) -> None:
        tables = [
            "content_briefs",
            "content_gaps",
            "crawled_pages",
            "serp_ranks",
            "keywords",
            "citations",
            "brand_mentions",
            "ai_runs",
            "prompts",
            "brands",
            "app_meta",
        ]
        with self._lock:
            for t in tables:
                self._conn.execute(f"DELETE FROM {t}")

    def replace_brands(self, rows: Sequence[Sequence[Any]]) -> None:
        """Atomically replace all rows in the brands table inside a single transaction."""
        with self._lock:
            self._conn.execute("BEGIN TRANSACTION")
            try:
                self._conn.execute("DELETE FROM brands")
                if rows:
                    self._conn.executemany(
                        "INSERT INTO brands (id, name, domains_json, is_primary, color) VALUES (?, ?, ?, ?, ?)",
                        [list(r) for r in rows],
                    )
                self._conn.execute("COMMIT")
            except Exception:
                self._conn.execute("ROLLBACK")
                raise

    def close(self) -> None:
        with self._lock:
            self._conn.close()


_db_instance: Database | None = None
_db_lock = threading.Lock()


def get_db() -> Database:
    global _db_instance
    if _db_instance is None:
        with _db_lock:
            if _db_instance is None:
                _db_instance = Database()
    return _db_instance


def reset_db_instance(db: Database | None = None) -> None:
    """Replace the global DB instance (primarily for testing)."""
    global _db_instance
    with _db_lock:
        if _db_instance is not None and _db_instance is not db:
            try:
                _db_instance.close()
            except Exception:
                pass
        _db_instance = db

-- Model 01: Share of Voice & AI Visibility by Brand, Engine, and Week
-- Calculates mention rate, share of voice across all brand mentions, average list rank, and sentiment.

CREATE OR REPLACE VIEW v_share_of_voice AS
WITH base AS (
    SELECT
        DATE_TRUNC('week', bm.run_date)::DATE AS week_start,
        bm.run_date,
        bm.engine,
        bm.brand_name,
        bm.is_primary_brand,
        COUNT(*) AS total_runs,
        SUM(CASE WHEN bm.mentioned THEN 1 ELSE 0 END) AS mentioned_runs,
        AVG(CASE WHEN bm.mentioned AND bm.position IS NOT NULL THEN bm.position END) AS avg_position,
        AVG(CASE WHEN bm.mentioned THEN bm.sentiment_score END) AS avg_sentiment
    FROM brand_mentions bm
    GROUP BY 1, 2, 3, 4, 5
),
engine_totals AS (
    SELECT
        run_date,
        engine,
        SUM(mentioned_runs) AS all_brand_mentions
    FROM base
    GROUP BY 1, 2
)
SELECT
    b.week_start,
    b.run_date,
    b.engine,
    b.brand_name,
    b.is_primary_brand,
    b.total_runs,
    b.mentioned_runs,
    ROUND(100.0 * b.mentioned_runs / NULLIF(b.total_runs, 0), 2) AS mention_rate_pct,
    ROUND(100.0 * b.mentioned_runs / NULLIF(et.all_brand_mentions, 0), 2) AS share_of_voice_pct,
    ROUND(COALESCE(b.avg_position, 0.0), 2) AS avg_position,
    ROUND(COALESCE(b.avg_sentiment, 0.0), 3) AS avg_sentiment
FROM base b
JOIN engine_totals et
  ON b.run_date = et.run_date
 AND b.engine = et.engine;

CREATE OR REPLACE VIEW v_brand_sov_overall AS
WITH brand_agg AS (
    SELECT
        bm.brand_name,
        bm.is_primary_brand,
        bm.engine,
        COUNT(*) AS total_runs,
        SUM(CASE WHEN bm.mentioned THEN 1 ELSE 0 END) AS mentioned_runs,
        AVG(CASE WHEN bm.mentioned AND bm.position IS NOT NULL THEN bm.position END) AS avg_position,
        AVG(CASE WHEN bm.mentioned THEN bm.sentiment_score END) AS avg_sentiment
    FROM brand_mentions bm
    GROUP BY 1, 2, 3
),
engine_sum AS (
    SELECT
        engine,
        SUM(mentioned_runs) AS total_engine_mentions
    FROM brand_agg
    GROUP BY 1
)
SELECT
    ba.brand_name,
    ba.is_primary_brand,
    ba.engine,
    ba.total_runs,
    ba.mentioned_runs,
    ROUND(100.0 * ba.mentioned_runs / NULLIF(ba.total_runs, 0), 2) AS mention_rate_pct,
    ROUND(100.0 * ba.mentioned_runs / NULLIF(es.total_engine_mentions, 0), 2) AS share_of_voice_pct,
    ROUND(COALESCE(ba.avg_position, 0.0), 2) AS avg_position,
    ROUND(COALESCE(ba.avg_sentiment, 0.0), 3) AS avg_sentiment
FROM brand_agg ba
JOIN engine_sum es ON ba.engine = es.engine;

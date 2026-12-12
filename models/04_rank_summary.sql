-- Model 04: SERP Rank Summary with 7-day and 30-day Position Deltas
-- Positive delta means rank improved (e.g., moved from #12 to #5 -> delta = +7).

CREATE OR REPLACE VIEW v_rank_summary AS
WITH date_bounds AS (
    SELECT MAX(rank_date) AS max_date FROM serp_ranks
),
latest AS (
    SELECT
        sr.*,
        ROW_NUMBER() OVER (PARTITION BY sr.keyword_id ORDER BY sr.rank_date DESC) AS rn
    FROM serp_ranks sr
),
current_rank AS (
    SELECT * FROM latest WHERE rn = 1
),
rank_7d AS (
    SELECT
        sr.keyword_id,
        sr.position AS pos_7d,
        ROW_NUMBER() OVER (PARTITION BY sr.keyword_id ORDER BY ABS(DATEDIFF('day', sr.rank_date, db.max_date - INTERVAL 7 DAY))) AS rn
    FROM serp_ranks sr
    CROSS JOIN date_bounds db
    WHERE sr.rank_date <= db.max_date - INTERVAL 6 DAY
),
rank_30d AS (
    SELECT
        sr.keyword_id,
        sr.position AS pos_30d,
        ROW_NUMBER() OVER (PARTITION BY sr.keyword_id ORDER BY ABS(DATEDIFF('day', sr.rank_date, db.max_date - INTERVAL 30 DAY))) AS rn
    FROM serp_ranks sr
    CROSS JOIN date_bounds db
    WHERE sr.rank_date <= db.max_date - INTERVAL 28 DAY
),
hist_stats AS (
    SELECT
        keyword_id,
        MIN(position) AS best_position,
        MAX(position) AS worst_position,
        ROUND(AVG(position), 1) AS avg_position_90d,
        COUNT(*) AS days_tracked
    FROM serp_ranks
    WHERE position IS NOT NULL
    GROUP BY keyword_id
)
SELECT
    k.id AS keyword_id,
    k.keyword,
    k.target_domain,
    k.intent,
    k.product_line,
    k.search_volume,
    k.cpc,
    cr.rank_date AS latest_date,
    cr.position AS current_position,
    r7.pos_7d AS position_7d_ago,
    r30.pos_30d AS position_30d_ago,
    CASE
        WHEN cr.position IS NOT NULL AND r7.pos_7d IS NOT NULL THEN r7.pos_7d - cr.position
        ELSE 0
    END AS delta_7d,
    CASE
        WHEN cr.position IS NOT NULL AND r30.pos_30d IS NOT NULL THEN r30.pos_30d - cr.position
        ELSE 0
    END AS delta_30d,
    hs.best_position,
    hs.worst_position,
    hs.avg_position_90d,
    COALESCE(hs.days_tracked, 0) AS days_tracked,
    COALESCE(cr.ranking_url, '') AS ranking_url,
    COALESCE(cr.serp_features_json, '[]') AS serp_features_json,
    COALESCE(cr.source, 'demo') AS source
FROM keywords k
LEFT JOIN current_rank cr ON k.id = cr.keyword_id
LEFT JOIN (SELECT keyword_id, pos_7d FROM rank_7d WHERE rn = 1) r7 ON k.id = r7.keyword_id
LEFT JOIN (SELECT keyword_id, pos_30d FROM rank_30d WHERE rn = 1) r30 ON k.id = r30.keyword_id
LEFT JOIN hist_stats hs ON k.id = hs.keyword_id
WHERE k.active = TRUE;

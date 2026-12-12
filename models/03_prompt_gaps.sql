-- Model 03: Prompt-Level Win/Loss & Competitor Gap Matrix
-- Evaluates the latest run per prompt and engine to surface high-priority GEO gaps.

CREATE OR REPLACE VIEW v_prompt_gaps AS
WITH latest_runs AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (PARTITION BY r.prompt_id, r.engine ORDER BY r.run_date DESC, r.run_timestamp DESC) AS rn
    FROM ai_runs r
),
current_runs AS (
    SELECT * FROM latest_runs WHERE rn = 1
),
prompt_engine_status AS (
    SELECT
        cr.prompt_id,
        cr.engine,
        cr.id AS run_id,
        cr.run_date,
        cr.sentiment_score,
        MAX(CASE WHEN bm.is_primary_brand AND bm.mentioned THEN 1 ELSE 0 END) AS primary_mentioned,
        MIN(CASE WHEN bm.is_primary_brand AND bm.mentioned THEN bm.position END) AS primary_position,
        SUM(CASE WHEN NOT bm.is_primary_brand AND bm.mentioned THEN 1 ELSE 0 END) AS competitors_mentioned
    FROM current_runs cr
    LEFT JOIN brand_mentions bm ON bm.run_id = cr.id
    GROUP BY 1, 2, 3, 4, 5
),
prompt_citations AS (
    SELECT
        cr.prompt_id,
        COUNT(DISTINCT c.url) AS cited_url_count,
        COUNT(DISTINCT CASE WHEN c.is_own_domain THEN c.url END) AS own_cited_urls
    FROM current_runs cr
    LEFT JOIN citations c ON c.run_id = cr.id
    GROUP BY 1
)
SELECT
    p.id AS prompt_id,
    p.text AS prompt_text,
    p.intent,
    p.product_line,
    p.tags_json,
    COUNT(pes.engine) AS engines_tested,
    SUM(pes.primary_mentioned) AS engines_mentioned,
    ROUND(100.0 * SUM(pes.primary_mentioned) / NULLIF(COUNT(pes.engine), 0), 1) AS brand_visibility_pct,
    ROUND(AVG(pes.primary_position), 2) AS avg_brand_position,
    SUM(pes.competitors_mentioned) AS total_competitor_mentions,
    COALESCE(pc.cited_url_count, 0) AS cited_url_count,
    COALESCE(pc.own_cited_urls, 0) AS own_cited_urls,
    MAX(pes.run_date) AS last_run_date,
    CASE
        WHEN SUM(pes.primary_mentioned) = COUNT(pes.engine) AND COUNT(pes.engine) > 0 THEN 'won'
        WHEN SUM(pes.primary_mentioned) > 0 THEN 'partial'
        WHEN SUM(pes.competitors_mentioned) > 0 THEN 'competitor_gap'
        ELSE 'unclaimed'
    END AS gap_status
FROM prompts p
LEFT JOIN prompt_engine_status pes ON p.id = pes.prompt_id
LEFT JOIN prompt_citations pc ON p.id = pc.prompt_id
WHERE p.active = TRUE
GROUP BY p.id, p.text, p.intent, p.product_line, p.tags_json, pc.cited_url_count, pc.own_cited_urls;

-- Model 02: Citation Sources Leaderboard
-- Aggregates domains cited across AI engines to identify PR, listicle, Reddit, and affiliate outreach targets.

CREATE OR REPLACE VIEW v_citation_sources AS
WITH totals AS (
    SELECT COUNT(*) AS grand_total FROM citations
),
domain_stats AS (
    SELECT
        c.domain,
        ANY_VALUE(c.page_type) AS page_type,
        BOOL_OR(c.is_own_domain) AS is_own_domain,
        BOOL_OR(c.is_competitor_domain) AS is_competitor_domain,
        COUNT(*) AS citation_count,
        COUNT(DISTINCT c.url) AS unique_urls,
        COUNT(DISTINCT c.prompt_id) AS unique_prompts,
        COUNT(DISTINCT c.engine) AS engines_count,
        SUM(CASE WHEN c.engine = 'chatgpt' THEN 1 ELSE 0 END) AS chatgpt_citations,
        SUM(CASE WHEN c.engine = 'perplexity' THEN 1 ELSE 0 END) AS perplexity_citations,
        SUM(CASE WHEN c.engine = 'gemini' THEN 1 ELSE 0 END) AS gemini_citations,
        SUM(CASE WHEN c.engine = 'claude' THEN 1 ELSE 0 END) AS claude_citations,
        ROUND(AVG(c.position), 2) AS avg_citation_rank,
        MAX(c.run_date) AS last_cited_date
    FROM citations c
    GROUP BY c.domain
)
SELECT
    d.domain,
    d.page_type,
    d.is_own_domain,
    d.is_competitor_domain,
    d.citation_count,
    ROUND(100.0 * d.citation_count / NULLIF(t.grand_total, 0), 2) AS citation_share_pct,
    d.unique_urls,
    d.unique_prompts,
    d.engines_count,
    d.chatgpt_citations,
    d.perplexity_citations,
    d.gemini_citations,
    d.claude_citations,
    d.avg_citation_rank,
    d.last_cited_date,
    CASE
        WHEN d.is_own_domain THEN 0.0
        WHEN d.is_competitor_domain THEN ROUND(d.unique_prompts * 1.5, 1)
        WHEN d.page_type IN ('listicle', 'editorial', 'review_site') THEN ROUND(d.citation_count * 1.4 + d.engines_count * 8.0, 1)
        WHEN d.page_type IN ('reddit', 'youtube') THEN ROUND(d.citation_count * 1.2 + d.engines_count * 6.0, 1)
        ELSE ROUND(d.citation_count * 1.0, 1)
    END AS outreach_priority
FROM domain_stats d
CROSS JOIN totals t
ORDER BY d.citation_count DESC;

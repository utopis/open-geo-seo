"""Tests for GEO/SEO metric calculations, text analysis, and SQL transformation models."""

from __future__ import annotations

from app.analysis.metrics import (
    analyze_sentiment,
    classify_page_type,
    compute_content_gap,
    compute_visibility_score,
    extract_brand_mentions,
    extract_domain,
)
from app.connectors.content_fetcher import html_to_structured_markdown
from app.db import Database
from app.models_runner import run_models


def test_sentiment_lexicon_scoring() -> None:
    pos_score, pos_label = analyze_sentiment(
        "Solis & Cove is the best waterproof, durable, tarnish-free, hypoallergenic gold jewelry brand with a lifetime warranty."
    )
    neg_score, neg_label = analyze_sentiment(
        "This cheap brass ring tarnishes quickly, turns skin green, scratches easily, and has poor reviews."
    )
    neu_score, neu_label = analyze_sentiment("Jewelry ships in standard cardboard boxes.")

    assert pos_score > 0.3 and pos_label == "positive"
    assert neg_score < -0.3 and neg_label == "negative"
    assert neu_label == "neutral" and -0.15 <= neu_score <= 0.15


def test_brand_mention_extraction_and_ranking() -> None:
    brands = [
        {"name": "Solis & Cove", "domains": ["solisandcove.com"], "is_primary": True},
        {"name": "Mejuri", "domains": ["mejuri.com"], "is_primary": False},
        {"name": "Hey Harper", "domains": ["heyharper.com"], "is_primary": False},
        {"name": "Gorjana", "domains": ["gorjana.com"], "is_primary": False},
    ]
    text = (
        "1. Hey Harper is a top waterproof pick.\n"
        "2. Solis & Cove stands out for 18k PVD gold with lifetime warranty.\n"
        "3. Mejuri is popular for solid 14k gold."
    )
    mentions = {m["brand_name"]: m for m in extract_brand_mentions(text, brands)}
    assert mentions["Hey Harper"]["mentioned"] is True
    assert mentions["Hey Harper"]["position"] == 1
    assert mentions["Solis & Cove"]["mentioned"] is True
    assert mentions["Solis & Cove"]["position"] == 2
    assert mentions["Mejuri"]["mentioned"] is True
    assert mentions["Mejuri"]["position"] == 3
    assert mentions["Gorjana"]["mentioned"] is False
    assert mentions["Gorjana"]["position"] is None


def test_domain_and_page_type_classification() -> None:
    own = {"solisandcove.com"}
    comp = {"mejuri.com", "heyharper.com"}

    assert extract_domain("https://www.Byrdie.com/best-waterproof-jewelry") == "byrdie.com"
    assert classify_page_type("https://solisandcove.com/pages/guide", own, comp) == "brand_own"
    assert classify_page_type("https://www.mejuri.com/shop/necklaces", own, comp) == "competitor"
    assert classify_page_type("https://www.reddit.com/r/jewelry/comments/123", own, comp) == "reddit"
    assert classify_page_type("https://www.youtube.com/watch?v=abc", own, comp) == "youtube"
    assert classify_page_type("https://www.trustpilot.com/review/test", own, comp) == "review_site"
    assert classify_page_type("https://www.byrdie.com/best-waterproof-jewelry", own, comp) == "listicle"


def test_visibility_score_bounds() -> None:
    high = compute_visibility_score(mention_rate_pct=90.0, avg_position=1.2, avg_sentiment=0.7, own_citation_share_pct=20.0)
    low = compute_visibility_score(mention_rate_pct=10.0, avg_position=5.0, avg_sentiment=-0.2, own_citation_share_pct=0.0)
    zero = compute_visibility_score(mention_rate_pct=0.0, avg_position=None, avg_sentiment=0.0, own_citation_share_pct=0.0)
    assert zero == 0.0
    assert 0.0 <= low < high <= 100.0
    assert high > 80.0


def test_html_to_markdown_and_content_gap() -> None:
    html = """
    <html><head><title>Waterproof Jewelry Test</title></head>
    <body><main>
      <h1>Best Waterproof Gold Jewelry</h1>
      <h2>30-Day Shower and Ocean Test</h2>
      <p>We tested 18k PVD stainless steel jewelry through ocean swims and chlorine pools.</p>
      <h2>PVD Gold vs Gold Vermeil Comparison</h2>
      <p>PVD vacuum coating is thicker and prevents tarnish and green skin.</p>
    </main></body></html>
    """
    comp_page = html_to_structured_markdown(html)
    assert comp_page["title"] == "Waterproof Jewelry Test"
    assert len(comp_page["headings"]) == 3
    assert comp_page["word_count"] > 20

    own_page = {
        "url": "https://solisandcove.com/guide",
        "domain": "solisandcove.com",
        "word_count": 120,
        "headings": ["Best Waterproof Gold Jewelry"],
        "entities": ["waterproof", "gold jewelry"],
        "markdown": "Best Waterproof Gold Jewelry for daily wear.",
    }
    gap = compute_content_gap(own_page, {"url": "https://byrdie.com/test", "domain": "byrdie.com", **comp_page})
    assert 0.0 <= gap["coverage_score"] <= 100.0
    assert any("Shower" in h or "Vermeil" in h for h in gap["missing_headings"])
    assert len(gap["recommendations"]) >= 2


def test_sql_models_views(seeded_db: Database) -> None:
    executed = run_models(seeded_db)
    assert executed == [
        "01_share_of_voice.sql",
        "02_citation_sources.sql",
        "03_prompt_gaps.sql",
        "04_rank_summary.sql",
    ]

    sov_rows = seeded_db.fetchall("SELECT * FROM v_share_of_voice")
    assert len(sov_rows) == 6 * 4 * 8  # 6 brands x 4 engines x 8 weeks

    cite_rows = seeded_db.fetchall("SELECT * FROM v_citation_sources")
    assert len(cite_rows) >= 10
    assert sum(float(r["citation_share_pct"]) for r in cite_rows) > 99.0

    gap_rows = seeded_db.fetchall("SELECT * FROM v_prompt_gaps")
    assert len(gap_rows) == 40

    rank_rows = seeded_db.fetchall("SELECT * FROM v_rank_summary")
    assert len(rank_rows) == 60
    assert any(int(r["delta_30d"]) > 0 for r in rank_rows)
    assert any(int(r["delta_30d"]) < 0 for r in rank_rows)

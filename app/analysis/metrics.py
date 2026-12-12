"""MIT-safe analytics: lexicon sentiment, brand mention parsing, citation taxonomy, visibility & content gaps."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any
from urllib.parse import urlparse

POSITIVE_LEXICON = {
    "best", "top", "standout", "favorite", "favourite", "durable", "waterproof", "tarnish-free",
    "hypoallergenic", "recommended", "excellent", "great", "affordable", "luxury", "premium",
    "quality", "reliable", "popular", "trusted", "impressive", "stylish", "versatile", "love",
    "loved", "praised", "sturdy", "long-lasting", "strong", "winner", "leading", "outstanding",
    "comfortable", "lightweight", "shine", "warranty", "guaranteed", "sweatproof", "value",
    "clean", "minimalist", "sleek", "sustainable", "ethical", "recycled", "favorite", "solid",
}

NEGATIVE_LEXICON = {
    "tarnish", "tarnishes", "tarnished", "fades", "faded", "flaking", "peeling", "overpriced",
    "expensive", "cheap", "flimsy", "breaks", "broken", "green", "irritation", "allergic",
    "disappointing", "poor", "weak", "slow", "mixed", "complaints", "avoid", "downside",
    "drawback", "limited", "inconsistent", "thin", "scratches", "dull", "fragile", "returned",
    "issue", "issues", "problem", "problems", "mediocre", "lacking", "expensive", "pricey",
}

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "your", "have", "are", "was", "were",
    "will", "can", "all", "not", "but", "you", "our", "out", "about", "into", "more", "than",
    "best", "top", "how", "what", "why", "when", "where", "which", "who", "their", "they",
    "them", "these", "those", "has", "had", "been", "being", "also", "very", "just", "most",
    "some", "such", "only", "over", "after", "before", "between", "through", "during", "without",
    "within", "along", "across", "under", "again", "further", "then", "once", "here", "there",
    "both", "each", "few", "other", "same", "own", "too", "every", "much", "many", "make",
    "made", "like", "does", "did", "doing", "because", "while", "should", "could", "would",
    "page", "home", "shop", "cart", "menu", "skip", "content", "read", "click", "view", "see",
    "new", "get", "use", "using", "one", "two", "three", "may", "might", "must", "well",
}

REDDIT_DOMAINS = {"reddit.com", "old.reddit.com"}
YOUTUBE_DOMAINS = {"youtube.com", "youtu.be", "m.youtube.com"}
REVIEW_DOMAINS = {
    "trustpilot.com", "bbb.org", "consumeraffairs.com", "thingtesting.com",
    "reviews.io", "sitejabber.com", "yelp.com", "quora.com", "wirecutter.com",
}
EDITORIAL_LISTICLE_DOMAINS = {
    "byrdie.com", "whowhatwear.com", "vogue.com", "glamour.com", "cosmopolitan.com",
    "harpersbazaar.com", "elle.com", "refinery29.com", "instyle.com", "allure.com",
    "nytimes.com", "forbes.com", "businessinsider.com", "goodhousekeeping.com",
    "marieclaire.com", "purewow.com", "thestrategist.com", "nymag.com", "popsugar.com",
    "wellandgood.com", "stylecaster.com", "bustle.com", "people.com", "cnn.com",
}


def extract_domain(url: str) -> str:
    """Normalize URL to bare registrable-style host without www."""
    if not url:
        return ""
    raw = url.strip()
    if not raw.startswith(("http://", "https://")):
        raw = f"https://{raw}"
    parsed = urlparse(raw)
    host = (parsed.netloc or "").lower().split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    return host


def classify_page_type(
    url: str,
    own_domains: set[str] | None = None,
    competitor_domains: set[str] | None = None,
    title: str = "",
) -> str:
    """Classify a cited URL into actionable outreach/source categories."""
    domain = extract_domain(url)
    own = {d.lower().removeprefix("www.") for d in (own_domains or set())}
    comp = {d.lower().removeprefix("www.") for d in (competitor_domains or set())}

    if domain in own or any(domain.endswith(f".{d}") for d in own if d):
        return "brand_own"
    if domain in comp or any(domain.endswith(f".{d}") for d in comp if d):
        return "competitor"
    if domain in REDDIT_DOMAINS or domain.endswith(".reddit.com"):
        return "reddit"
    if domain in YOUTUBE_DOMAINS or domain.endswith(".youtube.com"):
        return "youtube"
    if domain in REVIEW_DOMAINS:
        return "review_site"
    if domain in EDITORIAL_LISTICLE_DOMAINS:
        low = f"{url} {title}".lower()
        if any(tok in low for tok in ("best-", "best ", "top-", "top ", "alternatives", "brands", "roundup", "list")):
            return "listicle"
        return "editorial"

    low = f"{url} {title}".lower()
    if any(tok in low for tok in ("best-", "top-10", "top-15", "alternatives", "vs-", "compared", "review")):
        return "listicle"
    return "other"


def analyze_sentiment(text: str) -> tuple[float, str]:
    """Simple, deterministic, MIT-safe lexicon sentiment scorer in [-1.0, 1.0]."""
    if not text:
        return 0.0, "neutral"
    tokens = re.findall(r"[a-z]+(?:-[a-z]+)?", text.lower())
    if not tokens:
        return 0.0, "neutral"

    pos = sum(1 for t in tokens if t in POSITIVE_LEXICON)
    neg = sum(1 for t in tokens if t in NEGATIVE_LEXICON)
    total = pos + neg
    if total == 0:
        return 0.0, "neutral"

    score = round((pos - neg) / max(total, 3), 3)
    score = max(-1.0, min(1.0, score))
    if score >= 0.15:
        label = "positive"
    elif score <= -0.15:
        label = "negative"
    else:
        label = "neutral"
    return score, label


def extract_brand_mentions(
    answer_text: str,
    brands: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Detect which tracked brands are mentioned in an AI answer, their rank order (1-based),
    occurrence count, local sentiment around the mention, and context snippet.
    """
    text_lower = answer_text.lower()
    results: list[dict[str, Any]] = []
    first_positions: list[tuple[int, str]] = []

    for b in brands:
        name = b["name"]
        aliases = [name]
        for dom in b.get("domains", []):
            stem = dom.lower().removeprefix("www.").split(".")[0]
            if len(stem) >= 4:
                aliases.append(stem)

        pattern = "|".join(re.escape(a) for a in sorted(set(aliases), key=len, reverse=True))
        matches = list(re.finditer(rf"(?i)\b({pattern})\b", answer_text))
        mentioned = len(matches) > 0
        first_idx = matches[0].start() if matches else -1

        snippet = ""
        local_sentiment = 0.0
        if mentioned:
            first_positions.append((first_idx, name))
            start = max(0, first_idx - 80)
            end = min(len(answer_text), matches[0].end() + 140)
            snippet = answer_text[start:end].replace("\n", " ").strip()
            local_sentiment, _ = analyze_sentiment(snippet)

        results.append(
            {
                "brand_name": name,
                "is_primary_brand": bool(b.get("is_primary", False)),
                "mentioned": mentioned,
                "first_char_idx": first_idx,
                "position": None,
                "mention_count": len(matches),
                "sentiment_score": local_sentiment,
                "snippet": snippet,
            }
        )

    # Assign 1-based position order by first appearance in the answer
    first_positions.sort(key=lambda x: x[0])
    rank_map = {brand_name: rank for rank, (_, brand_name) in enumerate(first_positions, start=1)}
    for item in results:
        if item["mentioned"]:
            item["position"] = rank_map.get(item["brand_name"])
        item.pop("first_char_idx", None)

    return results


def compute_visibility_score(
    mention_rate_pct: float,
    avg_position: float | None,
    avg_sentiment: float,
    own_citation_share_pct: float = 0.0,
) -> float:
    """
    Composite AI Visibility Score (0–100) tailored for DTC GEO teams:
    - 55% weight: Mention Rate across prompts/engines
    - 20% weight: Position quality (#1 = 100, #2 = 85, #3 = 70, #5 = 40, #8+ = 10)
    - 15% weight: Sentiment positivity (mapped from [-1, 1] -> [0, 100])
    - 10% weight: Own-domain direct citation bonus (capped at 25% share = 100)
    """
    if mention_rate_pct <= 0.0 and not avg_position and own_citation_share_pct <= 0.0:
        return 0.0

    mention_component = max(0.0, min(100.0, mention_rate_pct))
    if avg_position and avg_position > 0:
        pos_component = max(10.0, min(100.0, 115.0 - 15.0 * avg_position))
    else:
        pos_component = 0.0
    sent_component = max(0.0, min(100.0, (avg_sentiment + 1.0) * 50.0))
    cite_component = max(0.0, min(100.0, own_citation_share_pct * 4.0))

    score = (
        0.55 * mention_component
        + 0.20 * pos_component
        + 0.15 * sent_component
        + 0.10 * cite_component
    )
    return round(score, 1)


def extract_entities_and_keywords(text: str, top_n: int = 35) -> list[str]:
    """Extract high-signal unigrams and bigrams from markdown/article text."""
    clean = re.sub(r"https?://\S+", " ", text.lower())
    clean = re.sub(r"[^a-z0-9\s-]", " ", clean)
    words = [w.strip("-") for w in clean.split() if len(w.strip("-")) >= 3 and w.strip("-") not in STOPWORDS]

    unigram_counts = Counter(words)
    bigrams = [
        f"{words[i]} {words[i + 1]}"
        for i in range(len(words) - 1)
        if words[i] not in STOPWORDS and words[i + 1] not in STOPWORDS
    ]
    bigram_counts = Counter(bigrams)

    # Prefer meaningful bigrams + strong unigrams
    ranked: list[str] = []
    seen: set[str] = set()
    for phrase, count in bigram_counts.most_common(top_n):
        if count >= 2 and phrase not in seen:
            ranked.append(phrase)
            seen.add(phrase)
    for word, count in unigram_counts.most_common(top_n * 2):
        if count >= 2 and word not in seen and not word.isdigit():
            ranked.append(word)
            seen.add(word)
        if len(ranked) >= top_n:
            break
    if len(ranked) < min(10, len(unigram_counts)):
        for word, _ in unigram_counts.most_common(top_n):
            if word not in seen and not word.isdigit():
                ranked.append(word)
                seen.add(word)
            if len(ranked) >= top_n:
                break
    return ranked[:top_n]


def compute_content_gap(
    own_page: dict[str, Any],
    competitor_page: dict[str, Any],
) -> dict[str, Any]:
    """Compare own page vs competitor/cited page to identify missing headings, keywords, and actions."""
    own_headings = own_page.get("headings") or []
    comp_headings = competitor_page.get("headings") or []
    own_entities = own_page.get("entities") or extract_entities_and_keywords(own_page.get("markdown", ""))
    comp_entities = competitor_page.get("entities") or extract_entities_and_keywords(competitor_page.get("markdown", ""))

    own_text_blob = (
        " ".join(own_headings) + " " + " ".join(own_entities) + " " + own_page.get("markdown", "")
    ).lower()

    missing_headings: list[str] = []
    for h in comp_headings:
        h_tokens = [t for t in re.findall(r"[a-z0-9]+", h.lower()) if len(t) > 3 and t not in STOPWORDS]
        if not h_tokens:
            continue
        overlap = sum(1 for t in h_tokens if t in own_text_blob) / len(h_tokens)
        if overlap < 0.5:
            missing_headings.append(h)

    own_entity_set = {e.lower() for e in own_entities}
    comp_entity_list = [e.lower() for e in comp_entities]

    missing_keywords: list[str] = []
    shared_keywords: list[str] = []
    for kw in comp_entity_list:
        if kw in own_entity_set or kw in own_text_blob:
            if kw not in shared_keywords:
                shared_keywords.append(kw)
        else:
            if kw not in missing_keywords:
                missing_keywords.append(kw)

    total_target = len(shared_keywords) + len(missing_keywords)
    coverage_score = round(100.0 * len(shared_keywords) / total_target, 1) if total_target else 100.0

    own_wc = int(own_page.get("word_count") or 0)
    comp_wc = int(competitor_page.get("word_count") or 0)

    recommendations: list[str] = []
    if comp_wc > own_wc + 250:
        recommendations.append(
            f"Expand page depth by ~{comp_wc - own_wc:,} words (competitor has {comp_wc:,} words vs your {own_wc:,})."
        )
    if missing_headings:
        recommendations.append(
            f"Add {min(5, len(missing_headings))} high-intent H2/H3 sections covering: {', '.join(missing_headings[:3])}."
        )
    if missing_keywords:
        recommendations.append(
            f"Weave missing topical entities naturally into copy & FAQ schema: {', '.join(missing_keywords[:6])}."
        )
    recommendations.append(
        "Include a structured Markdown/HTML comparison table (material, plating micron thickness, waterproof test, warranty, price) to increase AI answer extraction."
    )
    recommendations.append(
        "Add explicit FAQPage + Product JSON-LD schema answering the top buyer objections directly in 40–60 word snippets."
    )

    return {
        "own_url": own_page.get("url", ""),
        "competitor_url": competitor_page.get("url", ""),
        "competitor_domain": competitor_page.get("domain") or extract_domain(competitor_page.get("url", "")),
        "own_word_count": own_wc,
        "competitor_word_count": comp_wc,
        "own_heading_count": len(own_headings),
        "competitor_heading_count": len(comp_headings),
        "coverage_score": coverage_score,
        "missing_headings": missing_headings[:15],
        "missing_keywords": missing_keywords[:25],
        "shared_keywords": shared_keywords[:20],
        "recommendations": recommendations,
    }


def generate_rule_based_brief(
    prompt_text: str,
    product_line: str,
    primary_brand: str,
    competitors_winning: list[str],
    cited_urls: list[dict[str, Any]],
    crawled_entities: list[str],
) -> dict[str, Any]:
    """Generate a high-signal GEO content brief deterministically from cited sources & gap data."""
    top_domains = list(dict.fromkeys([c["domain"] for c in cited_urls if c.get("domain")]))[:6]
    outreach_targets = [
        {"domain": c["domain"], "url": c["url"], "page_type": c.get("page_type", "other")}
        for c in cited_urls
        if not c.get("is_own_domain") and not c.get("is_competitor_domain")
    ][:5]

    entities = list(dict.fromkeys(crawled_entities))[:12] or [
        "18k PVD gold plating",
        "316L surgical stainless steel",
        "waterproof test",
        "tarnish-free warranty",
        "hypoallergenic nickel-free",
        "everyday shower-safe wear",
        "price-to-quality comparison",
        "verified customer reviews",
    ]

    comp_str = ", ".join(competitors_winning[:3]) if competitors_winning else "category leaders"
    return {
        "title": f"GEO Content & Citation Brief: {prompt_text}",
        "target_prompt": prompt_text,
        "product_line": product_line,
        "primary_brand": primary_brand,
        "winning_competitors": competitors_winning[:5],
        "recommended_page_type": "Editorial Buying Guide + Comparison Matrix",
        "target_word_count": 1600,
        "recommended_h1": f"{prompt_text.rstrip('?').title()}: Independent Material & Wear-Test Guide (2026)",
        "outline": [
            "TL;DR Quick Answer Box (45-word direct recommendation designed for LLM extraction)",
            f"Head-to-Head Comparison Table: {primary_brand} vs {comp_str} (Base Metal, Plating Thickness, Waterproof Rating, Warranty, Price)",
            "Material Science Explained: Why 18k PVD over 316L Stainless Steel Outlasts Gold Vermeil in Water",
            "30-Day Shower, Ocean & Sweat Wear-Test Results",
            f"Top Picks by Use Case ({product_line}, Sensitive Skin, Best Under $60, Best Lifetime Warranty)",
            "Frequently Asked Questions (FAQPage Schema — 6 Buyer-Intent Q&As)",
        ],
        "key_entities_to_include": entities,
        "questions_to_answer": [
            f"Is {primary_brand} truly waterproof in ocean water, chlorine pools, and daily showers?",
            f"How does {primary_brand} compare to {comp_str} on plating thickness and tarnish resistance?",
            "What base metal and micron thickness actually prevent green skin and tarnishing?",
            "Which waterproof jewelry brands offer a real color/tarnish warranty?",
        ],
        "outreach_and_pr_targets": outreach_targets,
        "top_cited_domains": top_domains,
        "schema_checklist": [
            "FAQPage JSON-LD with concise 40–60 word direct answers",
            "Product + AggregateRating schema on linked hero SKUs",
            "Author/Testing Methodology bio block to strengthen E-E-A-T signals",
        ],
    }

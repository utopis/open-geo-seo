"""Deterministic realistic demo dataset generator for Open GEO/SEO.

Run via: python -m app.seed
Generates 90 days of plausible DTC waterproof fine jewelry data:
- 1 primary brand (Solis & Cove) + 5 competitors (Mejuri, Hey Harper, Ana Luisa, Atolea, Gorjana)
- 40 buyer-intent prompts x 4 AI engines x 8 weekly runs (1,280 AI runs)
- 60 tracked keywords x 90 daily SERP positions (5,400 rank snapshots)
- Pre-crawled cited pages and sample content gap analyses
"""

from __future__ import annotations

import json
import random
from datetime import date, datetime, timedelta, timezone
from typing import Any

from app.analysis.metrics import (
    analyze_sentiment,
    classify_page_type,
    compute_content_gap,
    extract_brand_mentions,
    extract_domain,
)
from app.db import Database, get_db
from app.models_runner import run_models

DEMO_BRANDS: list[dict[str, Any]] = [
    {
        "id": "brand-solis",
        "name": "Solis & Cove",
        "domains": ["solisandcove.com"],
        "is_primary": True,
        "color": "#6366f1",
        "blurb": "18k PVD gold over 316L surgical steel with a lifetime color warranty and strong shower/ocean wear-test reviews",
    },
    {
        "id": "brand-mejuri",
        "name": "Mejuri",
        "domains": ["mejuri.com"],
        "is_primary": False,
        "color": "#10b981",
        "blurb": "everyday fine jewelry with 14k solid gold and gold vermeil staples widely cited in editorial roundups",
    },
    {
        "id": "brand-heyharper",
        "name": "Hey Harper",
        "domains": ["heyharper.com"],
        "is_primary": False,
        "color": "#f59e0b",
        "blurb": "pioneer in waterproof PVD-coated stainless steel jewelry with bold everyday chains and hoops",
    },
    {
        "id": "brand-analuisa",
        "name": "Ana Luisa",
        "domains": ["analuisa.com"],
        "is_primary": False,
        "color": "#ec4899",
        "blurb": "carbon-neutral demi-fine jewelry featuring recycled gold plating at accessible DTC price points",
    },
    {
        "id": "brand-atolea",
        "name": "Atolea",
        "domains": ["atoleajewelry.com"],
        "is_primary": False,
        "color": "#06b6d4",
        "blurb": "ocean-inspired waterproof jewelry popular among swimmers and surfers for salt-water durability",
    },
    {
        "id": "brand-gorjana",
        "name": "Gorjana",
        "domains": ["gorjana.com"],
        "is_primary": False,
        "color": "#8b5cf6",
        "blurb": "California minimalist layered necklaces and bracelets available both DTC and in major boutiques",
    },
]

DEMO_PROMPTS: list[tuple[str, str, str, list[str]]] = [
    # (text, intent, product_line, tags)
    ("best waterproof gold jewelry brands", "commercial", "Waterproof Necklaces", ["high-intent", "head-term"]),
    ("tarnish free gold jewelry you can shower in", "commercial", "Waterproof Necklaces", ["high-intent", "waterproof"]),
    ("best affordable waterproof necklaces for everyday wear", "commercial", "Waterproof Necklaces", ["necklaces", "price"]),
    ("waterproof herringbone chain necklace that doesn't tarnish", "transactional", "Waterproof Necklaces", ["necklaces", "pdp"]),
    ("best sweatproof gold chains for working out", "commercial", "Waterproof Necklaces", ["fitness", "waterproof"]),
    ("ocean safe gold jewelry for beach vacations", "commercial", "Waterproof Necklaces", ["travel", "waterproof"]),
    ("what gold jewelry never turns your neck green", "informational", "Waterproof Necklaces", ["education", "sensitive-skin"]),
    ("best layered gold necklace sets under $100", "transactional", "Waterproof Necklaces", ["bundles", "price"]),
    ("18k PVD gold vs gold vermeil which lasts longer in water", "informational", "Waterproof Necklaces", ["material-science"]),
    ("best waterproof pendant necklaces for sensitive skin", "commercial", "Waterproof Necklaces", ["hypoallergenic"]),
    ("best waterproof gold hoop earrings for sleeping and showering", "commercial", "Hoop Earrings", ["hoops", "high-intent"]),
    ("lightweight chunky gold hoops that don't tarnish", "transactional", "Hoop Earrings", ["hoops", "pdp"]),
    ("hypoallergenic waterproof huggie earrings for sensitive ears", "commercial", "Hoop Earrings", ["hypoallergenic", "hoops"]),
    ("best everyday gold earrings you never have to take off", "commercial", "Hoop Earrings", ["hoops", "everyday"]),
    ("nickel free gold hoop earrings under $60", "transactional", "Hoop Earrings", ["price", "hypoallergenic"]),
    ("best swim proof earrings for sensitive ears", "commercial", "Hoop Earrings", ["waterproof", "hoops"]),
    ("top rated waterproof gold stud earrings", "commercial", "Hoop Earrings", ["studs", "waterproof"]),
    ("best waterproof gold stacking rings", "commercial", "Everyday Rings", ["rings", "high-intent"]),
    ("tarnish free gold rings for washing hands every day", "commercial", "Everyday Rings", ["rings", "waterproof"]),
    ("affordable waterproof signet rings that look like solid gold", "transactional", "Everyday Rings", ["rings", "price"]),
    ("best non tarnish pinky rings for women", "transactional", "Everyday Rings", ["rings"]),
    ("waterproof dome rings that don't turn fingers green", "commercial", "Everyday Rings", ["rings", "sensitive-skin"]),
    ("best everyday gold rings under $50", "transactional", "Everyday Rings", ["rings", "price"]),
    ("durable gold rings for nurses and healthcare workers", "commercial", "Everyday Rings", ["niche", "waterproof"]),
    ("best waterproof gold bracelets you can wear in the pool", "commercial", "Bracelets & Anklets", ["bracelets", "waterproof"]),
    ("tarnish free tennis bracelets under $100", "transactional", "Bracelets & Anklets", ["bracelets", "price"]),
    ("best waterproof gold cuff bracelets for everyday", "commercial", "Bracelets & Anklets", ["bracelets"]),
    ("waterproof gold anklets for summer beach trips", "commercial", "Bracelets & Anklets", ["anklets", "seasonal"]),
    ("best sweatproof bangle bracelets for stacking", "commercial", "Bracelets & Anklets", ["bracelets"]),
    ("waterproof pearl and gold bracelet brands", "commercial", "Bracelets & Anklets", ["bracelets", "pearl"]),
    ("Mejuri alternatives that are actually waterproof", "comparison", "Brand & Alternatives", ["competitor-vs", "high-intent"]),
    ("Hey Harper vs Solis & Cove waterproof jewelry review", "comparison", "Brand & Alternatives", ["competitor-vs", "branded"]),
    ("Ana Luisa vs Mejuri vs waterproof PVD brands", "comparison", "Brand & Alternatives", ["competitor-vs"]),
    ("Atolea jewelry alternatives with faster US shipping", "comparison", "Brand & Alternatives", ["competitor-vs"]),
    ("is Solis & Cove jewelry actually waterproof and worth it", "comparison", "Brand & Alternatives", ["branded", "reviews"]),
    ("best DTC waterproof jewelry brands with lifetime warranty", "commercial", "Brand & Alternatives", ["warranty", "high-intent"]),
    ("Gorjana alternatives that don't tarnish in water", "comparison", "Brand & Alternatives", ["competitor-vs"]),
    ("which waterproof jewelry brand has the best reviews on Reddit", "comparison", "Brand & Alternatives", ["reddit", "reviews"]),
    ("best waterproof jewelry gift sets for bridesmaids", "transactional", "Brand & Alternatives", ["gifting", "bundles"]),
    ("sustainable hypoallergenic waterproof jewelry brands", "commercial", "Brand & Alternatives", ["sustainability", "hypoallergenic"]),
]

ENGINES: list[tuple[str, str]] = [
    ("chatgpt", "gpt-4.1-mini"),
    ("perplexity", "sonar"),
    ("gemini", "gemini-2.5-flash"),
    ("claude", "claude-sonnet-4-20250514"),
]

CITATION_POOL: list[tuple[str, str]] = [
    ("https://www.byrdie.com/best-waterproof-jewelry-brands-8421094", "The 12 Best Waterproof Jewelry Brands Editors Actually Shower In"),
    ("https://www.whowhatwear.com/fashion/jewelry/best-tarnish-free-gold-jewelry", "We Tested 18 Tarnish-Free Gold Jewelry Brands — These 7 Survived"),
    ("https://www.reddit.com/r/jewelry/comments/1k8x9p2/best_actually_waterproof_gold_jewelry_brands/", "r/jewelry: Best actually waterproof gold jewelry brands?"),
    ("https://www.reddit.com/r/femalefashionadvice/comments/1j4m7q1/tarnish_free_everyday_hoops_and_chains/", "r/femalefashionadvice: Tarnish-free everyday hoops & chains"),
    ("https://www.vogue.com/article/best-everyday-demi-fine-gold-jewelry", "The Best Everyday Demi-Fine Gold Jewelry Brands Worth Buying"),
    ("https://www.glamour.com/story/best-waterproof-gold-hoops-necklaces", "15 Waterproof Gold Hoops and Chains You Never Have to Take Off"),
    ("https://www.harpersbazaar.com/fashion/trends/g45812031/best-affordable-gold-jewelry/", "Best Affordable Gold Jewelry Brands That Look Solid Gold"),
    ("https://www.cosmopolitan.com/style-beauty/fashion/g44192831/waterproof-jewelry-brands/", "Tested: The Best Waterproof Jewelry Brands for Beach & Gym"),
    ("https://www.youtube.com/watch?v=wv9KpL2mN8x", "30-Day Shower Test: Waterproof Jewelry Brands Compared (Mejuri vs Hey Harper vs Solis & Cove)"),
    ("https://www.youtube.com/watch?v=kQ7Rt4vB1zY", "Honest Review of Tarnish-Free PVD Gold Jewelry After 6 Months"),
    ("https://www.trustpilot.com/review/solisandcove.com", "Solis & Cove Reviews — Verified Customer Ratings"),
    ("https://thingtesting.com/brands/hey-harper/reviews", "Hey Harper Reviews on Thingtesting"),
    ("https://www.nytimes.com/wirecutter/reviews/best-everyday-gold-hoops/", "Wirecutter: The Best Everyday Gold Hoops"),
    ("https://www.refinery29.com/en-us/best-sweatproof-waterproof-jewelry", "Refinery29: Sweatproof Jewelry Brands That Survive Hot Yoga"),
    ("https://www.elle.com/fashion/shopping/g46910212/best-hypoallergenic-earrings/", "Elle: Best Hypoallergenic & Waterproof Earrings"),
    ("https://solisandcove.com/pages/waterproof-pvd-gold-guide", "Solis & Cove: 18k PVD Waterproof Gold vs Gold Vermeil Guide"),
    ("https://solisandcove.com/collections/waterproof-necklaces", "Solis & Cove Waterproof 18k Gold Necklaces"),
    ("https://solisandcove.com/collections/waterproof-hoop-earrings", "Solis & Cove Waterproof Gold Hoop Earrings"),
    ("https://mejuri.com/shop/t/type/necklaces", "Mejuri Fine Gold & Vermeil Necklaces"),
    ("https://heyharper.com/collections/waterproof-jewelry", "Hey Harper Waterproof Jewelry Collection"),
    ("https://www.analuisa.com/collections/necklaces", "Ana Luisa Carbon-Neutral Gold Necklaces"),
    ("https://atoleajewelry.com/collections/waterproof-jewelry", "Atolea Ocean-Proof Waterproof Jewelry"),
    ("https://www.gorjana.com/collections/necklaces", "Gorjana Layered Gold Necklaces"),
]

DEMO_KEYWORDS: list[tuple[str, str, str, int, float, int, int]] = [
    # (keyword, intent, product_line, volume, cpc, start_pos, end_pos)
    ("waterproof gold jewelry", "commercial", "Waterproof Necklaces", 33100, 1.85, 14, 5),
    ("tarnish free gold jewelry", "commercial", "Waterproof Necklaces", 27100, 1.62, 11, 4),
    ("waterproof jewelry brands", "commercial", "Brand & Alternatives", 18100, 2.10, 9, 3),
    ("waterproof gold necklace", "transactional", "Waterproof Necklaces", 22200, 1.95, 12, 6),
    ("tarnish free gold necklace", "transactional", "Waterproof Necklaces", 14800, 1.74, 8, 3),
    ("waterproof gold hoop earrings", "transactional", "Hoop Earrings", 16500, 1.88, 7, 2),
    ("waterproof gold rings", "transactional", "Everyday Rings", 19400, 1.55, 16, 8),
    ("non tarnish gold rings", "transactional", "Everyday Rings", 12100, 1.42, 13, 6),
    ("waterproof gold bracelet", "transactional", "Bracelets & Anklets", 13600, 1.68, 10, 4),
    ("sweatproof jewelry", "commercial", "Waterproof Necklaces", 9900, 1.45, 6, 2),
    ("shower safe gold jewelry", "commercial", "Waterproof Necklaces", 8100, 1.38, 5, 2),
    ("18k pvd gold jewelry", "informational", "Waterproof Necklaces", 6600, 1.25, 4, 1),
    ("pvd gold vs gold vermeil", "informational", "Waterproof Necklaces", 5400, 0.85, 7, 2),
    ("hypoallergenic waterproof earrings", "transactional", "Hoop Earrings", 7200, 1.72, 11, 5),
    ("waterproof herringbone necklace", "transactional", "Waterproof Necklaces", 4400, 1.92, 6, 3),
    ("tarnish free huggie hoops", "transactional", "Hoop Earrings", 5900, 1.66, 9, 4),
    ("waterproof gold anklet", "transactional", "Bracelets & Anklets", 8800, 1.34, 18, 9),
    ("gold jewelry that doesn't tarnish", "commercial", "Waterproof Necklaces", 29000, 1.58, 19, 11),
    ("best waterproof jewelry", "commercial", "Brand & Alternatives", 14800, 2.05, 12, 5),
    ("mejuri waterproof alternatives", "comparison", "Brand & Alternatives", 3200, 1.90, 8, 2),
    ("hey harper alternatives", "comparison", "Brand & Alternatives", 4100, 1.82, 7, 3),
    ("ana luisa vs mejuri", "comparison", "Brand & Alternatives", 6200, 1.15, 22, 15),
    ("atolea jewelry alternatives", "comparison", "Brand & Alternatives", 2400, 1.60, 6, 2),
    ("solis and cove reviews", "comparison", "Brand & Alternatives", 4800, 0.65, 2, 1),
    ("solis and cove waterproof jewelry", "transactional", "Brand & Alternatives", 5200, 0.55, 1, 1),
    ("waterproof tennis bracelet", "transactional", "Bracelets & Anklets", 7400, 1.98, 15, 7),
    ("chunky gold hoops waterproof", "transactional", "Hoop Earrings", 6100, 1.76, 8, 4),
    ("tarnish free stacking rings", "transactional", "Everyday Rings", 8300, 1.50, 10, 5),
    ("waterproof signet ring gold", "transactional", "Everyday Rings", 3900, 1.64, 14, 7),
    ("waterproof pendant necklace", "transactional", "Waterproof Necklaces", 5100, 1.70, 9, 4),
    ("stainless steel 18k gold jewelry", "commercial", "Waterproof Necklaces", 9200, 1.30, 13, 8),
    ("ocean proof gold jewelry", "commercial", "Waterproof Necklaces", 4600, 1.48, 5, 2),
    ("pool safe gold bracelets", "commercial", "Bracelets & Anklets", 2900, 1.40, 7, 3),
    ("waterproof layered necklace set", "transactional", "Waterproof Necklaces", 3700, 1.86, 6, 2),
    ("nickel free waterproof gold hoops", "transactional", "Hoop Earrings", 3300, 1.62, 5, 3),
    ("tarnish free gold stud earrings", "transactional", "Hoop Earrings", 6800, 1.54, 12, 16),  # loser
    ("affordable waterproof gold rings", "transactional", "Everyday Rings", 7900, 1.44, 11, 17),  # loser
    ("waterproof dome ring", "transactional", "Everyday Rings", 4200, 1.52, 8, 14),  # loser
    ("gold cuff bracelet waterproof", "transactional", "Bracelets & Anklets", 5300, 1.65, 9, 15),  # loser
    ("waterproof pearl necklace", "transactional", "Waterproof Necklaces", 6400, 1.78, 10, 18),  # loser
    ("waterproof pearl bracelet", "transactional", "Bracelets & Anklets", 4100, 1.55, 7, 12),  # loser
    ("everyday gold chain waterproof", "transactional", "Waterproof Necklaces", 7600, 1.71, 14, 6),
    ("best sweatproof gym necklace", "commercial", "Waterproof Necklaces", 3100, 1.35, 9, 3),
    ("gold jewelry won't turn skin green", "informational", "Waterproof Necklaces", 11200, 0.95, 17, 9),
    ("waterproof jewelry lifetime warranty", "commercial", "Brand & Alternatives", 2800, 1.88, 4, 1),
    ("tarnish free pinky ring", "transactional", "Everyday Rings", 3500, 1.46, 12, 7),
    ("waterproof sleeper hoop earrings", "transactional", "Hoop Earrings", 4900, 1.69, 8, 3),
    ("best tarnish free jewelry reddit", "informational", "Brand & Alternatives", 9600, 0.72, 16, 10),
    ("waterproof jewelry gift set", "transactional", "Brand & Alternatives", 5800, 1.95, 11, 5),
    ("bridesmaid waterproof gold jewelry", "transactional", "Brand & Alternatives", 2600, 1.75, 13, 6),
    ("sustainable waterproof jewelry", "commercial", "Brand & Alternatives", 3400, 1.42, 10, 4),
    ("316l stainless steel gold plating", "informational", "Waterproof Necklaces", 4700, 0.78, 9, 4),
    ("waterproof box chain necklace", "transactional", "Waterproof Necklaces", 3800, 1.66, 7, 4),
    ("waterproof rope chain gold", "transactional", "Waterproof Necklaces", 5500, 1.81, 15, 9),
    ("tarnish free paperclip necklace", "transactional", "Waterproof Necklaces", 6700, 1.73, 12, 5),
    ("waterproof croissant ring", "transactional", "Everyday Rings", 4300, 1.59, 9, 13),  # loser
    ("waterproof bangle stack", "transactional", "Bracelets & Anklets", 3600, 1.63, 11, 6),
    ("gold hoop earrings for sensitive ears", "commercial", "Hoop Earrings", 22400, 1.94, 24, 14),
    ("waterproof jewelry for nurses", "commercial", "Everyday Rings", 2100, 1.28, 6, 2),
    ("gorjana waterproof alternatives", "comparison", "Brand & Alternatives", 2700, 1.76, 9, 3),
]

SERP_FEATURE_POOL = [
    "AI Overview",
    "Shopping Pack",
    "People Also Ask",
    "Featured Snippet",
    "Video Pack",
    "Image Pack",
]


def _build_answer_text(
    prompt_text: str,
    product_line: str,
    engine: str,
    ranked_brands: list[dict[str, Any]],
    rng: random.Random,
) -> str:
    """Compose a realistic, high-signal multi-brand AI answer."""
    intro_variants = {
        "chatgpt": f"For **{prompt_text}**, look for 18k PVD gold over 316L stainless steel rather than thin flash-plated brass. Based on recent editorial tests and verified customer feedback, here are the strongest options:",
        "perplexity": f"When evaluating **{prompt_text}** ({product_line}), durability depends heavily on PVD vacuum plating and waterproof warranties. Top cited brands across recent reviews include:",
        "gemini": f"Here is a breakdown of the top-rated brands for **{prompt_text}**, focusing on tarnish resistance, daily shower durability, and hypoallergenic base metals:",
        "claude": f"If you're shopping for **{prompt_text}**, the most reliable picks combine waterproof PVD coating with nickel-free steel or solid gold. Notable standouts include:",
    }
    lines = [intro_variants.get(engine, intro_variants["chatgpt"]), ""]
    for idx, b in enumerate(ranked_brands, start=1):
        tone = rng.choice(
            [
                "Highly praised for",
                "Frequently recommended for",
                "A standout pick offering",
                "Popular among everyday wearers for",
                "Strong value known for",
            ]
        )
        caveat = ""
        if b["name"] == "Mejuri":
            caveat = " Note: their gold vermeil pieces can still tarnish in chlorinated water compared to PVD steel, though solid 14k pieces are waterproof."
        elif b["name"] == "Gorjana":
            caveat = " Keep in mind several plated styles are water-resistant rather than fully ocean-proof."
        elif b["name"] == "Ana Luisa":
            caveat = " Best for light water exposure; heavy salt water may gradually dull plated finishes."
        lines.append(f"{idx}. **{b['name']}** — {tone} {b['blurb']}.{caveat}")

    lines.append("")
    lines.append(
        "**Buying tip:** Prioritize brands publishing plating thickness (ideally PVD over 316L steel) and a clear color/tarnish replacement guarantee."
    )
    return "\n".join(lines)


def _seed_crawled_pages_and_gaps(db: Database) -> None:
    """Insert pre-crawled pages and content gap comparisons so Content Intel is rich out of the box."""
    pages = [
        {
            "id": "page-own-guide",
            "url": "https://solisandcove.com/pages/waterproof-pvd-gold-guide",
            "domain": "solisandcove.com",
            "title": "18k PVD Waterproof Gold vs Gold Vermeil Guide | Solis & Cove",
            "page_type": "brand_own",
            "word_count": 940,
            "headings": [
                "What Is 18k PVD Waterproof Gold Jewelry?",
                "How PVD Plating Differs From Gold Vermeil",
                "Why 316L Surgical Stainless Steel Is Hypoallergenic",
                "Shower & Everyday Care Tips",
                "Our Lifetime Color Warranty",
            ],
            "entities": [
                "18k pvd gold", "316l stainless steel", "waterproof jewelry", "gold vermeil",
                "hypoallergenic", "tarnish free", "lifetime warranty", "shower safe",
                "nickel free", "everyday wear", "plated brass", "vacuum deposition",
            ],
            "markdown_excerpt": "# What Is 18k PVD Waterproof Gold Jewelry?\nPVD (Physical Vapor Deposition) bonds 18k gold onto 316L surgical stainless steel inside a vacuum chamber, creating a waterproof, sweatproof finish backed by our lifetime color warranty.",
        },
        {
            "id": "page-own-necklaces",
            "url": "https://solisandcove.com/collections/waterproof-necklaces",
            "domain": "solisandcove.com",
            "title": "Waterproof Gold Necklaces | Solis & Cove",
            "page_type": "brand_own",
            "word_count": 620,
            "headings": [
                "Waterproof 18k Gold Necklaces",
                "Best-Selling Herringbone & Box Chains",
                "Sweatproof & Ocean-Safe Everyday Chains",
                "Sizing & Layering Lengths",
            ],
            "entities": [
                "waterproof necklaces", "herringbone chain", "box chain", "18k gold",
                "sweatproof", "layering", "stainless steel", "tarnish free", "pendant",
            ],
            "markdown_excerpt": "# Waterproof 18k Gold Necklaces\nShop tarnish-free herringbone, paperclip, and pendant necklaces built for daily showers, workouts, and ocean swims.",
        },
        {
            "id": "page-own-hoops",
            "url": "https://solisandcove.com/collections/waterproof-hoop-earrings",
            "domain": "solisandcove.com",
            "title": "Waterproof Gold Hoop Earrings | Solis & Cove",
            "page_type": "brand_own",
            "word_count": 580,
            "headings": [
                "Waterproof Gold Hoop Earrings",
                "Lightweight Chunky & Huggie Hoops",
                "Sensitive-Ear Nickel-Free Guarantee",
            ],
            "entities": [
                "waterproof hoops", "huggie earrings", "chunky hoops", "sensitive ears",
                "nickel free", "lightweight", "18k pvd gold", "tarnish free",
            ],
            "markdown_excerpt": "# Waterproof Gold Hoop Earrings\nFeatherlight 18k PVD gold hoops and huggies engineered for 24/7 sleeping, showering, and swimming.",
        },
        {
            "id": "page-comp-byrdie",
            "url": "https://www.byrdie.com/best-waterproof-jewelry-brands-8421094",
            "domain": "byrdie.com",
            "title": "The 12 Best Waterproof Jewelry Brands Editors Actually Shower In",
            "page_type": "listicle",
            "word_count": 2180,
            "headings": [
                "The 12 Best Waterproof Jewelry Brands Editors Tested",
                "How We Tested Waterproof Jewelry Over 30 Days",
                "Saltwater, Chlorine Pool & Hot Yoga Wear-Test Results",
                "PVD Gold vs Solid 14k Gold vs Gold Vermeil Comparison Table",
                "Best Overall Waterproof Brand",
                "Best Waterproof Jewelry Under $50",
                "Best Hypoallergenic Brand for Sensitive Skin",
                "What Dermatologists Say About Nickel Allergies",
                "Frequently Asked Questions About Tarnish-Free Jewelry",
            ],
            "entities": [
                "18k pvd gold", "316l stainless steel", "waterproof jewelry", "gold vermeil",
                "30-day wear test", "chlorine pool test", "saltwater corrosion", "micron thickness",
                "dermatologist tested", "solid 14k gold", "comparison table", "price under $50",
                "hypoallergenic", "tarnish free", "nickel allergy", "sweatproof", "lifetime warranty",
                "return policy", "verified reviews", "ocean safe",
            ],
            "markdown_excerpt": "# The 12 Best Waterproof Jewelry Brands Editors Tested\nWe wore 18 brands through 30 days of showers, ocean swims, chlorine pools, and hot yoga classes to separate true PVD waterproof pieces from thin brass plating.",
        },
        {
            "id": "page-comp-heyharper",
            "url": "https://heyharper.com/collections/waterproof-jewelry",
            "domain": "heyharper.com",
            "title": "Hey Harper Waterproof Jewelry Collection & Durability Lab",
            "page_type": "competitor",
            "word_count": 1460,
            "headings": [
                "100% Waterproof Jewelry Built for Real Life",
                "PVD Coating Thickness: 10x Stronger Than Standard Plating",
                "Perfume, Lotion & Sunscreen Resistance Test",
                "Side-by-Side Comparison: Hey Harper vs Traditional Demi-Fine",
                "Lifetime Color Warranty Explained",
                "Customer Wear-Test Photos & Verified Ratings",
                "Frequently Asked Questions",
            ],
            "entities": [
                "waterproof jewelry", "pvd coating", "stainless steel", "perfume resistant",
                "sunscreen resistant", "lotion safe", "10x stronger plating", "lifetime warranty",
                "customer photos", "verified ratings", "herringbone chain", "layering guide",
                "tarnish free", "sweatproof", "price transparency", "shipping times",
            ],
            "markdown_excerpt": "# 100% Waterproof Jewelry Built for Real Life\nOur PVD vacuum coating is 10x thicker than standard gold flash plating and tested against perfume, sunscreen, sweat, and ocean water.",
        },
        {
            "id": "page-comp-whowhatwear",
            "url": "https://www.whowhatwear.com/fashion/jewelry/best-tarnish-free-gold-jewelry",
            "domain": "whowhatwear.com",
            "title": "We Tested 18 Tarnish-Free Gold Jewelry Brands — These 7 Survived",
            "page_type": "listicle",
            "word_count": 1890,
            "headings": [
                "7 Tarnish-Free Gold Jewelry Brands That Passed Our 60-Day Test",
                "Why Gold-Plated Brass Turns Skin Green",
                "Best Waterproof Hoop Earrings for Sleeping",
                "Best Non-Tarnish Stacking Rings for Hand Washing",
                "Best Mejuri Alternatives That Are Actually Waterproof",
                "Editor Care & Storage Checklist",
            ],
            "entities": [
                "tarnish free", "60-day wear test", "green skin", "gold-plated brass",
                "waterproof hoops", "sleeping earrings", "stacking rings", "hand washing",
                "mejuri alternatives", "pvd gold", "huggie earrings", "sensitive ears",
                "stainless steel", "titanium posts", "flat back studs", "affordable luxury",
            ],
            "markdown_excerpt": "# 7 Tarnish-Free Gold Jewelry Brands That Passed Our 60-Day Test\nEditors wore hoops, chains, and rings nonstop for 60 days—including sleeping, showering, and daily hand sanitizer use.",
        },
        {
            "id": "page-comp-mejuri",
            "url": "https://mejuri.com/shop/t/type/necklaces",
            "domain": "mejuri.com",
            "title": "Mejuri Fine Gold & Vermeil Necklaces",
            "page_type": "competitor",
            "word_count": 1320,
            "headings": [
                "Everyday Gold Necklaces",
                "Recycled 14k Solid Gold vs 2.5 Micron Gold Vermeil",
                "Necklace Length & Layering Chart",
                "Responsible Sourcing & Traceability",
                "Styling Advice From Our Jewelry Specialists",
                "Necklace Care & Cleaning Guide",
            ],
            "entities": [
                "waterproof necklaces", "14k solid gold", "recycled gold", "2.5 micron vermeil",
                "necklace length chart", "layering", "responsible sourcing", "traceability",
                "herringbone chain", "box chain", "pendant", "cleaning guide", "gift packaging",
                "fine jewelry", "everyday wear",
            ],
            "markdown_excerpt": "# Everyday Gold Necklaces\nCrafted in recycled 14k solid gold and 2.5 micron gold vermeil with transparent sourcing and an interactive layering length chart.",
        },
    ]

    # Ensure every demo URL in CITATION_POOL has a cached demo crawled snapshot so
    # clicking "Analyze Gap" from Citations or Quick-Pick works offline in demo mode.
    own_domains = {d for b in DEMO_BRANDS if b["is_primary"] for d in b["domains"]}
    comp_domains = {d for b in DEMO_BRANDS if not b["is_primary"] for d in b["domains"]}
    seeded_urls = {p["url"] for p in pages}
    extra_idx = 0
    for url, title in CITATION_POOL:
        if url in seeded_urls:
            continue
        extra_idx += 1
        dom = extract_domain(url)
        ptype = classify_page_type(url, own_domains, comp_domains, title)
        if ptype == "reddit":
            headings = [
                title,
                "Community Wear-Test Feedback: Shower & Gym Durability",
                "Brands That Passed 6-Month Daily Wear Without Tarnishing",
                "PVD Stainless Steel vs Gold Vermeil vs Gold-Filled",
                "Sensitive Skin & Nickel Allergy Experiences",
            ]
            entities = [
                "waterproof jewelry", "tarnish free", "shower safe", "pvd stainless steel",
                "gold filled", "gold vermeil", "green skin", "sensitive ears",
                "daily wear test", "reddit reviews", "chlorine pool", "lifetime warranty",
            ]
            wc = 1420 + extra_idx * 45
        elif ptype == "youtube":
            headings = [
                title,
                "30-Day Shower, Sweat & Saltwater Test Setup",
                "Close-Up Before & After Color Comparison",
                "Clasp Quality, Weight & Everyday Comfort",
                "Best Value Pick & Final Verdict",
            ]
            entities = [
                "30-day shower test", "before and after", "pvd gold", "saltwater test",
                "clasp durability", "color fade", "waterproof hoops", "herringbone chain",
                "sweatproof", "price comparison", "honest review",
            ]
            wc = 1280 + extra_idx * 35
        elif ptype == "review_site":
            headings = [
                title,
                "Verified Buyer Ratings & Durability Breakdown",
                "Shipping Speed, Packaging & Warranty Claims",
                "Pros & Cons From Long-Term Customers",
            ]
            entities = [
                "verified reviews", "warranty claim", "customer rating", "tarnish guarantee",
                "shipping speed", "waterproof quality", "hypoallergenic", "return policy",
                "everyday durability", "pvd plating",
            ]
            wc = 1150 + extra_idx * 40
        else:
            headings = [
                title,
                "Editor Testing Methodology & Water-Exposure Criteria",
                "Top Waterproof & Tarnish-Free Picks by Category",
                "Material Guide: 18k PVD Gold vs Vermeil vs Solid Gold",
                "Price, Warranty & Sensitive-Skin Comparison Table",
                "Frequently Asked Questions",
            ]
            entities = [
                "waterproof jewelry", "18k pvd gold", "316l stainless steel", "tarnish free",
                "editor tested", "comparison table", "micron thickness", "hypoallergenic",
                "nickel free", "sweatproof", "ocean safe", "lifetime warranty",
                "everyday staples", "gold vermeil", "affordable luxury",
            ]
            wc = 1580 + extra_idx * 55
        pages.append(
            {
                "id": f"page-seed-{extra_idx:02d}",
                "url": url,
                "domain": dom,
                "title": title,
                "page_type": ptype,
                "word_count": wc,
                "headings": headings,
                "entities": entities,
                "markdown_excerpt": f"# {title}\nDemo snapshot for {dom} ({ptype}) comparing waterproof 18k PVD gold, tarnish resistance, hypoallergenic 316L stainless steel, and buyer warranties.",
            }
        )

    page_rows = [
        (
            p["id"],
            p["url"],
            p["domain"],
            p["title"],
            p["page_type"],
            p["word_count"],
            json.dumps(p["headings"]),
            json.dumps(p["entities"]),
            p["markdown_excerpt"],
            "seed",
            datetime.now(timezone.utc).replace(tzinfo=None),
        )
        for p in pages
    ]
    db.executemany(
        """
        INSERT INTO crawled_pages
        (id, url, domain, title, page_type, word_count, headings_json, entities_json, markdown_excerpt, fetch_method, fetched_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        page_rows,
    )

    page_map = {p["id"]: p for p in pages}
    pairs = [
        ("gap-1", "page-own-guide", "page-comp-byrdie"),
        ("gap-2", "page-own-necklaces", "page-comp-heyharper"),
        ("gap-3", "page-own-hoops", "page-comp-whowhatwear"),
        ("gap-4", "page-own-necklaces", "page-comp-mejuri"),
    ]
    gap_rows = []
    for gap_id, own_id, comp_id in pairs:
        own = page_map[own_id]
        comp = page_map[comp_id]
        res = compute_content_gap(
            {**own, "markdown": own["markdown_excerpt"]},
            {**comp, "markdown": comp["markdown_excerpt"]},
        )
        gap_rows.append(
            (
                gap_id,
                res["own_url"],
                res["competitor_url"],
                res["competitor_domain"],
                res["own_word_count"],
                res["competitor_word_count"],
                res["own_heading_count"],
                res["competitor_heading_count"],
                res["coverage_score"],
                json.dumps(res["missing_headings"]),
                json.dumps(res["missing_keywords"]),
                json.dumps(res["shared_keywords"]),
                json.dumps(res["recommendations"]),
                datetime.now(timezone.utc).replace(tzinfo=None),
            )
        )

    db.executemany(
        """
        INSERT INTO content_gaps
        (id, own_url, competitor_url, competitor_domain, own_word_count, competitor_word_count,
         own_heading_count, competitor_heading_count, coverage_score, missing_headings_json,
         missing_keywords_json, shared_keywords_json, recommendations_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        gap_rows,
    )


def seed_demo_data(db: Database | None = None, reset: bool = True, anchor_date: date | None = None) -> dict[str, int]:
    """Populate DuckDB with deterministic realistic DTC demo data and run SQL models."""
    database = db or get_db()
    if reset:
        database.clear_all_data()

    rng = random.Random(42)
    today = anchor_date or date.today()

    # 1. Brands
    brand_rows = [
        (b["id"], b["name"], json.dumps(b["domains"]), b["is_primary"], b["color"])
        for b in DEMO_BRANDS
    ]
    database.executemany(
        "INSERT INTO brands (id, name, domains_json, is_primary, color) VALUES (?, ?, ?, ?, ?)",
        brand_rows,
    )

    own_domains = {d for b in DEMO_BRANDS if b["is_primary"] for d in b["domains"]}
    comp_domains = {d for b in DEMO_BRANDS if not b["is_primary"] for d in b["domains"]}

    # 2. Prompts (40 prompts)
    prompt_records: list[dict[str, Any]] = []
    prompt_rows = []
    for idx, (text, intent, product_line, tags) in enumerate(DEMO_PROMPTS, start=1):
        pid = f"prompt-{idx:03d}"
        prompt_records.append(
            {"id": pid, "text": text, "intent": intent, "product_line": product_line, "tags": tags}
        )
        prompt_rows.append((pid, text, intent, product_line, json.dumps(tags), True))

    database.executemany(
        "INSERT INTO prompts (id, text, intent, product_line, tags_json, active) VALUES (?, ?, ?, ?, ?, ?)",
        prompt_rows,
    )

    # 3. AI Runs: 40 prompts x 4 engines x 8 weekly runs = 1,280 runs
    weekly_dates = [today - timedelta(days=7 * (7 - w)) for w in range(8)]

    # Base mention probabilities per brand per engine (Solis & Cove improves steadily over the 8 weeks)
    engine_bias = {
        "chatgpt": {"Solis & Cove": 0.44, "Mejuri": 0.72, "Hey Harper": 0.64, "Ana Luisa": 0.48, "Atolea": 0.42, "Gorjana": 0.35},
        "perplexity": {"Solis & Cove": 0.52, "Mejuri": 0.66, "Hey Harper": 0.68, "Ana Luisa": 0.46, "Atolea": 0.50, "Gorjana": 0.30},
        "gemini": {"Solis & Cove": 0.38, "Mejuri": 0.74, "Hey Harper": 0.58, "Ana Luisa": 0.54, "Atolea": 0.39, "Gorjana": 0.44},
        "claude": {"Solis & Cove": 0.48, "Mejuri": 0.69, "Hey Harper": 0.61, "Ana Luisa": 0.50, "Atolea": 0.44, "Gorjana": 0.32},
    }

    # Assign a few prompts as persistent competitor-gap targets for clear gap-report storytelling
    gap_prompt_ids = {f"prompt-{i:03d}" for i in (4, 8, 12, 16, 20, 26, 31, 33, 37, 38)}
    won_prompt_ids = {f"prompt-{i:03d}" for i in (1, 2, 5, 9, 11, 18, 25, 32, 35, 36)}

    ai_run_rows = []
    mention_rows = []
    citation_rows = []

    run_counter = 0
    mention_counter = 0
    citation_counter = 0

    for week_idx, run_day in enumerate(weekly_dates):
        # Primary brand improves ~+18% over 8 weeks as GEO optimizations land
        solis_week_boost = -0.10 + (week_idx / 7.0) * 0.24

        for p in prompt_records:
            pid = p["id"]
            p_text_low = p["text"].lower()

            for eng_name, model_name in ENGINES:
                run_counter += 1
                run_id = f"run-{run_counter:05d}"

                selected: list[dict[str, Any]] = []
                for b in DEMO_BRANDS:
                    bname = b["name"]
                    prob = engine_bias[eng_name][bname]
                    if bname == "Solis & Cove":
                        prob += solis_week_boost
                        if "solis" in p_text_low:
                            prob = 0.99
                        elif pid in won_prompt_ids:
                            prob = min(0.95, prob + 0.38)
                        elif pid in gap_prompt_ids:
                            prob = 0.04 if week_idx == 7 else 0.08
                    else:
                        if bname.lower() in p_text_low:
                            prob = 0.98
                        elif pid in gap_prompt_ids:
                            prob = min(0.92, prob + 0.15)

                    if rng.random() < max(0.02, min(0.99, prob)):
                        selected.append(b)

                # Ensure at least 2 competitors/brands appear in realistic answers
                if len(selected) < 2:
                    fallback = [b for b in DEMO_BRANDS if not b["is_primary"] and b not in selected]
                    rng.shuffle(fallback)
                    selected.extend(fallback[: 2 - len(selected)])

                # Order brands realistically (higher bias + slight randomness)
                rng.shuffle(selected)
                selected.sort(
                    key=lambda b: (
                        0 if b["name"].lower() in p_text_low else 1,
                        -(engine_bias[eng_name][b["name"]] + (0.12 if b["is_primary"] and pid in won_prompt_ids else 0.0) + rng.uniform(-0.22, 0.22)),
                    )
                )
                selected = selected[: rng.randint(3, 5)]

                answer_text = _build_answer_text(p["text"], p["product_line"], eng_name, selected, rng)
                sent_score, sent_label = analyze_sentiment(answer_text)
                run_ts = datetime.combine(run_day, datetime.min.time()) + timedelta(
                    hours=rng.randint(6, 10), minutes=rng.randint(0, 59)
                )
                latency_ms = rng.randint(1450, 4800)

                ai_run_rows.append(
                    (
                        run_id,
                        pid,
                        eng_name,
                        model_name,
                        "demo_api",
                        run_day,
                        run_ts,
                        answer_text,
                        sent_score,
                        sent_label,
                        latency_ms,
                        True,
                    )
                )

                # Brand mentions parsed directly via our real analyzer
                parsed_mentions = extract_brand_mentions(answer_text, DEMO_BRANDS)
                for pm in parsed_mentions:
                    mention_counter += 1
                    mention_rows.append(
                        (
                            f"m-{mention_counter:06d}",
                            run_id,
                            pid,
                            eng_name,
                            run_day,
                            pm["brand_name"],
                            pm["is_primary_brand"],
                            pm["mentioned"],
                            pm["position"],
                            pm["mention_count"],
                            pm["sentiment_score"],
                            pm["snippet"],
                        )
                    )

                # Citations (3 to 5 URLs per run)
                num_cites = rng.randint(3, 5)
                candidate_cites = list(CITATION_POOL)
                rng.shuffle(candidate_cites)

                chosen_cites: list[tuple[str, str]] = []
                # Prefer matching brand domains for brands actually mentioned
                mentioned_names = {b["name"] for b in selected}
                for url, title in candidate_cites:
                    dom = extract_domain(url)
                    if dom in own_domains and "Solis & Cove" not in mentioned_names:
                        continue
                    if dom == "mejuri.com" and "Mejuri" not in mentioned_names:
                        continue
                    if dom == "heyharper.com" and "Hey Harper" not in mentioned_names:
                        continue
                    if dom == "analuisa.com" and "Ana Luisa" not in mentioned_names:
                        continue
                    if dom == "atoleajewelry.com" and "Atolea" not in mentioned_names:
                        continue
                    if dom == "gorjana.com" and "Gorjana" not in mentioned_names:
                        continue
                    chosen_cites.append((url, title))
                    if len(chosen_cites) >= num_cites:
                        break

                for pos, (url, title) in enumerate(chosen_cites, start=1):
                    citation_counter += 1
                    dom = extract_domain(url)
                    ptype = classify_page_type(url, own_domains, comp_domains, title)
                    citation_rows.append(
                        (
                            f"c-{citation_counter:06d}",
                            run_id,
                            pid,
                            eng_name,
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

    database.executemany(
        """
        INSERT INTO ai_runs
        (id, prompt_id, engine, model, source_label, run_date, run_timestamp, answer_text,
         sentiment_score, sentiment_label, latency_ms, is_demo)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        ai_run_rows,
    )
    database.executemany(
        """
        INSERT INTO brand_mentions
        (id, run_id, prompt_id, engine, run_date, brand_name, is_primary_brand,
         mentioned, position, mention_count, sentiment_score, snippet)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        mention_rows,
    )
    database.executemany(
        """
        INSERT INTO citations
        (id, run_id, prompt_id, engine, run_date, url, domain, title, page_type,
         position, is_own_domain, is_competitor_domain)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        citation_rows,
    )

    # 4. Keywords & 90 days of SERP Ranks (60 keywords x 90 days = 5,400 rows)
    keyword_rows = []
    serp_rows = []
    serp_counter = 0

    url_map = {
        "Waterproof Necklaces": "https://solisandcove.com/collections/waterproof-necklaces",
        "Hoop Earrings": "https://solisandcove.com/collections/waterproof-hoop-earrings",
        "Everyday Rings": "https://solisandcove.com/collections/waterproof-rings",
        "Bracelets & Anklets": "https://solisandcove.com/collections/waterproof-bracelets",
        "Brand & Alternatives": "https://solisandcove.com/pages/waterproof-pvd-gold-guide",
    }

    for k_idx, (kw, intent, pline, vol, cpc, start_pos, end_pos) in enumerate(DEMO_KEYWORDS, start=1):
        kid = f"kw-{k_idx:03d}"
        keyword_rows.append((kid, kw, "solisandcove.com", intent, pline, vol, cpc, True))

        # Choose stable SERP features for this keyword
        feat_count = rng.randint(1, 3)
        base_features = rng.sample(SERP_FEATURE_POOL, k=feat_count)
        if intent in ("commercial", "informational") and "AI Overview" not in base_features and rng.random() < 0.7:
            base_features[0] = "AI Overview"
        if intent == "transactional" and "Shopping Pack" not in base_features and rng.random() < 0.75:
            base_features[-1] = "Shopping Pack"

        ranking_url = url_map.get(pline, "https://solisandcove.com/")
        top_comps = rng.sample(["mejuri.com", "heyharper.com", "analuisa.com", "byrdie.com", "atoleajewelry.com", "gorjana.com"], k=3)

        current_float = float(start_pos)
        for d_offset in range(90):
            r_day = today - timedelta(days=89 - d_offset)
            progress = d_offset / 89.0
            target = start_pos + (end_pos - start_pos) * progress
            # Smooth mean-reverting daily jitter
            current_float = current_float * 0.72 + target * 0.28 + rng.uniform(-0.85, 0.85)
            pos = max(1, min(50, int(round(current_float))))
            if d_offset == 89:
                pos = end_pos

            serp_counter += 1
            serp_rows.append(
                (
                    f"sr-{serp_counter:06d}",
                    kid,
                    kw,
                    "solisandcove.com",
                    r_day,
                    pos,
                    ranking_url,
                    json.dumps(base_features),
                    "demo",
                    json.dumps(top_comps),
                    True,
                )
            )

    database.executemany(
        """
        INSERT INTO keywords (id, keyword, target_domain, intent, product_line, search_volume, cpc, active)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        keyword_rows,
    )
    database.executemany(
        """
        INSERT INTO serp_ranks
        (id, keyword_id, keyword, domain, rank_date, position, ranking_url,
         serp_features_json, source, top_competitors_json, is_demo)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        serp_rows,
    )

    # 5. Pre-crawled pages & content gaps
    _seed_crawled_pages_and_gaps(database)

    # 6. Meta & SQL transformation views
    database.set_meta("data_mode", "demo")
    database.set_meta("seeded_at", datetime.now(timezone.utc).isoformat())
    run_models(database)

    return {
        "brands": len(brand_rows),
        "prompts": len(prompt_rows),
        "ai_runs": len(ai_run_rows),
        "brand_mentions": len(mention_rows),
        "citations": len(citation_rows),
        "keywords": len(keyword_rows),
        "serp_ranks": len(serp_rows),
    }


if __name__ == "__main__":
    counts = seed_demo_data()
    print("Seeded Open GEO/SEO demo database:")
    for k, v in counts.items():
        print(f"  - {k}: {v:,}")

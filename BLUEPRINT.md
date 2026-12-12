## Open GEO/SEO — AI Citation Tracker + Rank Tracker + Competitor Content Intel

**Replaces:** Profound, Peec AI, AthenaHQ, Semrush/Ahrefs (rank-tracking slice) · **Savings:** $300–$1,500/mo · **Difficulty:** 1 Week · **Hosting:** $10–30/mo

### What it replaces & why it's worth building
Jay works on GEO: getting brands cited by ChatGPT, Perplexity, Gemini and Google AI answers. The tools charge to run a list of prompts daily, record which brands/URLs are cited, and track classic rankings. Open-source pieces already do each step.

### Verified repos to wire together
| Repo | Stars | Last push | License | Role in this tool |
|---|---|---|---|---|
| [oneglanse/oneglanse](https://github.com/oneglanse/oneglanse) | ★276 | 2026-11-13 | Free for business (`MIT`) | Open-source AI visibility / GEO tracker: runs prompts against AI engines and records brand mentions. |
| [towfiqi/serpbear](https://github.com/towfiqi/serpbear) | ★2,210 | 2026-10-30 | Free for business (`MIT`) | Self-hosted Google keyword rank tracker with history and alerts. |
| [searxng/searxng](https://github.com/searxng/searxng) | ★40,459 | 2026-12-12 | Has conditions (if you modify it and run it as a service, you must share your changes) (`AGPL-3.0`) | Self-hosted metasearch to pull SERP result lists for competitor discovery. |
| [unclecode/crawl4ai](https://github.com/unclecode/crawl4ai) | ★88,890 | 2026-11-30 | Free for business (`Apache-2.0`) | Crawls cited URLs and competitor pages into clean Markdown for LLM analysis. |
| [jina-ai/reader](https://github.com/jina-ai/reader) | ★12,330 | 2026-12-09 | Free for business (`Apache-2.0`) | Turns any URL into LLM-ready text (simple fallback for single pages). |

### Architecture & data flow
1. Prompt set: 50–200 buyer questions per brand ("best waterproof gold jewelry", "Mejuri alternatives"), stored in OneGlanse.
2. Daily: OneGlanse runs prompts across engines → mentions table (engine, prompt, brands mentioned, position, cited URLs).
3. Cited URLs → Crawl4AI → Markdown + metadata → `cited_pages` (domain, page type: listicle, Reddit, review site, brand page).
4. SerpBear tracks the same head terms on Google; SearXNG pulls top-20 results to find which domains dominate.
5. Gap report: prompts where competitors are cited and you are not, plus the exact pages that get cited (targets for PR, listicle outreach, Reddit, or new on-site content).
6. Content brief generator: LLM reads top cited pages and writes a brief (entities, questions, comparison tables) for the brand's own page.

### Glue code the build agent needs to write
- Prompt library CRUD + import from CSV; tag prompts by intent and product line.
- `cron/geo-run` (OneGlanse) and `cron/cited-crawl` (Crawl4AI with polite delays).
- `share_of_voice` SQL view: mentions per brand / total prompts per engine per week.
- `GET /api/gaps?brand=` — prompts where competitors win; links to cited pages.
- `POST /api/brief {prompt_id}` — content brief from cited pages.
- Weekly digest: share of voice trend, new citations won/lost, rank changes from SerpBear API.

### Hosting & ongoing cost
- Railway services + Postgres ≈ $10–20/mo.
- AI engine API calls: the main variable cost (a few dollars per 1,000 prompts depending on model).
- SerpBear needs a SERP data source (its supported scraper APIs have free tiers; heavy use is paid).

### Honest gotchas & hard limits
- AI answers vary run to run and by location — run each prompt several times and report averages, not single snapshots.
- API answers can differ from what the consumer apps show; label results by source.
- Scraping Google directly breaks often; SearXNG results are an approximation of real SERPs.
- Paid GEO tools win on prebuilt prompt panels, multi-region runs and nicer reporting.

---


# Open GEO/SEO — Free Self-Hosted Profound / Peec AI & Rank Tracker Alternative

Stop paying **$99–$499/mo** (or **$1,500/mo** with Semrush/Ahrefs add-ons) just to track how AI search engines cite your brand and monitor daily Google rankings.

**Open GEO/SEO** is a free, open-source, obsidian dark-mode AI search visibility (GEO) tracker, SERP keyword rank tracker, and competitor content gap analyzer built by the **[AI Commerce Community](https://ai-commerce-community.up.railway.app)**. Run it locally on your own Mac/PC or server for **$0/mo** — no SaaS lock-in, full DuckDB data ownership, and instant demo data mode until you bring your own API keys.

---

## What It Does

- **Multi-Engine AI Visibility & Share of Voice (GEO):** Track buyer-intent prompts across **ChatGPT (OpenAI Responses + Web Search)**, **Perplexity Sonar**, **Google Gemini (Search Grounding)**, and **Claude (Web Search)** — measuring mention rate, list rank position, sentiment, and Share of Voice vs. competitors over time.
- **Prompt Explorer & Win/Loss Matrix:** Inspect every prompt × engine combination in one filterable grid, click any run to read the full AI answer and cited URLs, import prompts via CSV, isolate competitor gaps, and generate structured GEO content briefs (`POST /api/brief`).
- **Citation Sources Leaderboard:** Discover the exact third-party domains (editorial listicles, Reddit threads, YouTube reviews, review sites) AI engines cite most, ranked by outreach priority.
- **SERP Keyword Rank Tracker:** Track daily Google rankings, 7-day / 30-day rank deltas, winners/losers, SERP features (AI Overview, Featured Snippet, Shopping Pack, People Also Ask), and 90-day sparklines via **SearXNG**, **Serper.dev**, **SerpAPI**, or **SerpBear**.
- **Competitor Content Intel & Gap Analyzer:** Fetch any cited competitor URL via **Crawl4AI**, **Jina Reader**, or direct HTML-to-Markdown extraction, compare word count, headings, and topical entities against your own page, and get an actionable optimization checklist.
- **Instant Demo Mode + CSV Exports Everywhere:** Ships with a realistic 90-day seeded DTC waterproof jewelry dataset (clearly labeled `DEMO DATA`) so you can explore every view immediately, plus one-click CSV exports on every table.

---

## Option 1 · 1-Prompt Setup (Claude Code / Antigravity / Cursor) — Fastest

This repo includes built-in **[`SKILL.md`](./SKILL.md)** and **[`CLAUDE.md`](./CLAUDE.md)** files so AI coding agents can boot the server, configure your brand & API keys, import prompts, and run GEO/SEO audits directly against the local REST API.

Paste this single sentence into Claude Code, Antigravity, or Cursor:

> *"Clone `https://github.com/utopis/open-geo-seo`, run `./start.sh`, verify `http://localhost:8104/api/health` returns `ok`, and give me the local URL so I can open the Open GEO/SEO dashboard."*

---

## Option 2 · 1-Command Terminal Setup (Mac / Linux)

Requires **[uv](https://docs.astral.sh/uv/)** (Python 3.11+) and **Node.js 20+**.

```bash
git clone https://github.com/utopis/open-geo-seo.git
cd open-geo-seo
./start.sh
```

Then open **`http://localhost:8104`** in your browser. To run on a different port, pass `PORT=8105 ./start.sh`.

---

## Option 3 · Docker

```bash
git clone https://github.com/utopis/open-geo-seo.git
cd open-geo-seo
docker compose up -d --build
```

Then open **`http://localhost:8104`** in your browser. Data persists locally in `./data/app.duckdb`. Copy `.env.example` to `.env` whenever you are ready to add live API keys.

---

## Connecting Live Data

By default, **Open GEO/SEO** starts in **DEMO DATA** mode with seeded DTC brand data so you can explore every chart and workflow immediately. To run live checks for your own brand, add one or more keys in the **Settings & Connect** tab (saved strictly to your local `.env` and masked on read) or edit `.env` directly:

| Environment Variable | Service | Required For | Where to Get It |
|---|---|---|---|
| `OPENAI_API_KEY` | OpenAI Responses API (Web Search) | Live ChatGPT / OpenAI GEO runs | [platform.openai.com/api-keys](https://platform.openai.com/api-keys) |
| `PERPLEXITY_API_KEY` | Perplexity Sonar API | Live Perplexity GEO runs | [perplexity.ai/settings/api](https://www.perplexity.ai/settings/api) |
| `GEMINI_API_KEY` | Google Gemini (Search Grounding) | Live Gemini GEO runs | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) |
| `ANTHROPIC_API_KEY` | Anthropic Claude (Web Search Tool) | Live Claude GEO runs | [console.anthropic.com/settings/keys](https://console.anthropic.com/settings/keys) |
| `SEARXNG_URL` | Self-Hosted SearXNG JSON API | $0/mo SERP rank tracking | Run [searxng/searxng](https://github.com/searxng/searxng) separately (e.g. `http://localhost:8888`) |
| `SERPER_API_KEY` | Serper.dev | Fast Google SERP API & features | [serper.dev](https://serper.dev) |
| `SERPAPI_KEY` | SerpAPI | Geo-targeted Google SERP API | [serpapi.com](https://serpapi.com) |
| `SERPBEAR_URL` & `SERPBEAR_API_KEY` | Self-Hosted SerpBear | Optional external rank sync | [github.com/towfiqi/serpbear](https://github.com/towfiqi/serpbear) |
| `JINA_API_KEY` | Jina Reader (`r.jina.ai`) | Higher rate limits on URL extraction (optional) | [jina.ai/reader](https://jina.ai/reader/) |
| `CRAWL4AI_URL` & `CRAWL4AI_API_TOKEN` | Self-Hosted Crawl4AI | Optional JS-rendered page crawling | [github.com/unclecode/crawl4ai](https://github.com/unclecode/crawl4ai) |
| `DATABASE_URL` | Optional Postgres URL | Future Postgres swap (default: DuckDB at `./data/app.duckdb`) | Your Postgres provider |

Optional CLI jobs for cron / GitHub Actions / scheduled runs:

```bash
uv run python -m app.seed                # Re-seed / reset demo data
uv run python -m app.cron.geo_run        # Run active prompts across configured AI engines
uv run python -m app.cron.cited_crawl    # Crawl newly discovered cited URLs with polite delays
```

---

## Honest Limits

- **AI answers vary run to run and by location** — run each prompt repeatedly over weeks and track trends/averages instead of reacting to single snapshots.
- **API answers can differ from consumer web apps** — ChatGPT, Perplexity, Gemini, and Claude API responses with web search grounding closely approximate consumer interfaces, but are not byte-identical; every run is labeled by engine, model, and source.
- **Scraping Google directly breaks often** — SearXNG results are an approximation of Google SERPs; for exact geo-targeted Google positions and SERP features, connect Serper.dev, SerpAPI, or a self-hosted SerpBear instance.

---

## Want More Free Self-Hosted AI Commerce Tools & Growth Playbooks?

Tracking your AI visibility and rankings should be free. Turning those citation gaps into compounding traffic, content systems, and winning creatives with AI is what we build inside the **[AI Commerce Community](https://ai-commerce-community.up.railway.app)**:

- Open-source self-hosted e-commerce & growth tools you own locally
- Practical GEO, SEO, and AI creative workflows for e-commerce operators
- Direct access to operators sharing tested playbooks and agent setups

👉 **[Join the AI Commerce Community →](https://ai-commerce-community.up.railway.app)**

---

---

## Unlock All 13+ Free E-Commerce Repos & Private AI Agent Skills

This tool is just **1 of 13+ open-source e-commerce SaaS replacements** built by the **[AI Commerce Community](https://ai-commerce-community.up.railway.app)** — covering Creative Analytics, 1st-Party Attribution, Store & Meta Ad Spy, GEO/SEO AI Search, AI Ad Ripper, Creator CRM, Landing Page Builder, MMM Budget Planner, Server-Side Tracking, AI Helpdesk, LTV Cohorts, AI Shopping Agent, and SMS Commerce.

Inside the **[AI Commerce Community](https://ai-commerce-community.up.railway.app)** you get:
- **Every free & member-only e-commerce repo** in one place (with `SKILL.md` agent setups for Claude Code, Antigravity & Cursor)
- **Private agentic ad-creation, AI B-roll, and one-shot creative workflows**
- **50%+ off frontier AI models** and 40+ 8- and 9-figure operators sharing what is working right now

👉 **[Join the AI Commerce Community for all our other repos →](https://ai-commerce-community.up.railway.app)**


## License & Attribution

MIT License — see [LICENSE](LICENSE).

Inspired by and compatible with these upstream open-source projects (only MIT/Apache/BSD libraries are bundled in this codebase):

- **[oneglanse/oneglanse](https://github.com/oneglanse/oneglanse)** — AI visibility / GEO tracking workflow inspiration (re-implemented cleanly in Python/FastAPI here).
- **[towfiqi/serpbear](https://github.com/towfiqi/serpbear)** (`MIT`) — Self-hosted keyword rank tracker design & optional external HTTP adapter.
- **[searxng/searxng](https://github.com/searxng/searxng)** (`AGPL-3.0`) — Run as a separate self-hosted service and called strictly over HTTP JSON API; **not bundled** in this repository.
- **[unclecode/crawl4ai](https://github.com/unclecode/crawl4ai)** (`Apache-2.0`) — Optional self-hosted URL-to-Markdown crawler adapter.
- **[jina-ai/reader](https://github.com/jina-ai/reader)** (`Apache-2.0`) — Clean URL-to-Markdown extraction via `r.jina.ai` with direct HTML fallback.

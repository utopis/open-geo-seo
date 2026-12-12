---
name: open-geo-seo
description: Operate Open GEO/SEO locally — a self-hosted AI citation & visibility (GEO) tracker, SERP keyword rank tracker, and competitor content gap analyzer running on FastAPI + DuckDB at http://localhost:8104.
---

# Open GEO/SEO — Agent Skill

Use this skill to boot, configure, query, and automate **Open GEO/SEO** for a founder or e-commerce operator.

## 1. Boot & Health Check

Start the local server (builds `web/dist` and creates `.venv` automatically on first run):

```bash
./start.sh
```

Default URL: **`http://localhost:8104`** (override with `PORT=8105 ./start.sh`).

Verify readiness:

```bash
curl -s http://localhost:8104/api/health
```

Expected response includes `"status": "ok"`, `"mode": "demo" | "live"`, `"configured_ai_engines"`, `"serp_provider"`, and row counts (`prompts`, `ai_runs`, `citations`, `keywords`, `serp_ranks`). On first start, the app auto-seeds a 90-day demo dataset into `./data/app.duckdb` unless `SKIP_DEMO_SEED=true`.

## 2. Live REST API Reference

Base URL: `http://localhost:8104/api`

### Health & Overview
- `GET /api/health` — Server status, mode (`demo`/`live`), configured AI engines, active SERP provider, and DB counts.
- `GET /api/overview` — KPIs (`ai_visibility_score`, `mention_rate_pct`, `share_of_voice_pct`, `avg_position`, `own_citation_share_pct`, SERP summary), `sov_by_engine`, `visibility_trend`, `brand_leaderboard`, and `weekly_digest`.
  - Query params: `start_date=YYYY-MM-DD`, `end_date=YYYY-MM-DD`, `engine=chatgpt|perplexity|gemini|claude|all`, `brand=<name>`

```bash
curl -s "http://localhost:8104/api/overview?engine=all"
```

### Prompts, Runs, Gaps & Content Briefs
- `GET /api/prompts` — Prompt × engine win/loss matrix and status counts (`won`, `partial`, `competitor_gap`, `unclaimed`).
  - Query params: `intent`, `product_line`, `gap_status`, `search`
- `POST /api/prompts` — Create a tracked buyer prompt:
  ```bash
  curl -s -X POST http://localhost:8104/api/prompts \
    -H "Content-Type: application/json" \
    -d '{"text":"best waterproof gold hoop earrings for swimming","intent":"commercial","product_line":"Earrings","tags":["waterproof","gold"]}'
  ```
- `DELETE /api/prompts/{prompt_id}` — Soft-delete (deactivate) a prompt.
- `POST /api/prompts/import` — Bulk import prompts from CSV (`text`/`prompt`, `intent`, `product_line`, `tags` pipe-delimited):
  ```bash
  curl -s -X POST http://localhost:8104/api/prompts/import \
    -H "Content-Type: application/json" \
    -d '{"csv_text":"text,intent,product_line,tags\nbest tarnish free necklaces,commercial,Necklaces,tarnish-free|gold"}'
  ```
- `GET /api/prompts/{prompt_id}/runs` — Full AI answers, brand mentions, and citations for a prompt (optional `?engine=chatgpt`).
- `GET /api/gaps` — Competitor gap prompts where competitors are mentioned and the target brand is missing, with cited URLs.
  - Query params: `brand=<name>`, `product_line=<name>`
- `POST /api/brief` — Generate and store a structured GEO content brief from top cited pages for a prompt:
  ```bash
  curl -s -X POST http://localhost:8104/api/brief \
    -H "Content-Type: application/json" \
    -d '{"prompt_id":"<prompt_id>"}'
  ```

### Citations & SERP Ranks
- `GET /api/citations` — Domain leaderboard with `citation_count`, `citation_share_pct`, per-engine counts, `outreach_priority`, `top_urls`, and `by_page_type`.
  - Query params: `engine`, `page_type`, `start_date`, `end_date`, `search`, `exclude_own=true|false`
- `GET /api/ranks` — Keyword rank table with `current_position`, `delta_7d`, `delta_30d`, `serp_features`, and 90-day sparkline.
  - Query params: `intent`, `product_line`, `filter=all|winners|losers|top3|top10|ai_overview`, `search`
- `GET /api/ranks/{keyword_id}/history` — Daily rank history for a keyword (`?start_date=&end_date=`).
- `POST /api/ranks/keywords` — Add a tracked SERP keyword:
  ```bash
  curl -s -X POST http://localhost:8104/api/ranks/keywords \
    -H "Content-Type: application/json" \
    -d '{"keyword":"waterproof gold hoops","target_domain":"mybrand.com","intent":"commercial","product_line":"Earrings","search_volume":2400,"cpc":1.35}'
  ```
- `DELETE /api/ranks/keywords/{keyword_id}` — Soft-delete a tracked keyword.

### Competitor Content Gap Analyzer
- `GET /api/content/gaps` — Saved URL gap analyses, `crawled_pages`, and `suggested_targets`.
- `POST /api/content/analyze` — Fetch and compare your URL vs. a cited competitor URL (uses Crawl4AI, Jina Reader, or direct HTML fallback):
  ```bash
  curl -s -X POST http://localhost:8104/api/content/analyze \
    -H "Content-Type: application/json" \
    -d '{"own_url":"https://mybrand.com/collections/hoops","competitor_url":"https://competitor.com/best-hoops","force_refresh":false}'
  ```

### Settings, Live Runs & CSV Exports
- `GET /api/settings` — Current mode, integrations status (masked keys), DuckDB path, and configured brands.
- `POST /api/settings/env` — Persist allowed `.env` keys immediately without restarting:
  ```bash
  curl -s -X POST http://localhost:8104/api/settings/env \
    -H "Content-Type: application/json" \
    -d '{"updates":{"OPENAI_API_KEY":"sk-...","SERPER_API_KEY":"..."}}'
  ```
- `PUT /api/settings/brands` — Replace the tracked primary brand and competitors:
  ```bash
  curl -s -X PUT http://localhost:8104/api/settings/brands \
    -H "Content-Type: application/json" \
    -d '{"brands":[{"name":"My Brand","domains":["mybrand.com"],"is_primary":true,"color":"#6366f1"},{"name":"Competitor A","domains":["compa.com"],"is_primary":false,"color":"#f59e0b"}]}'
  ```
- `POST /api/actions/run-geo` — Trigger live AI visibility runs (`{"prompt_ids":null,"engines":null,"limit":5}`).
- `POST /api/actions/run-serp` — Trigger live SERP rank checks (`{"keyword_ids":null,"limit":10}`).
- `POST /api/actions/reset-demo` — Reset database back to the 90-day demo dataset.
- `GET /api/export/{dataset}` — Download CSV for `prompts`, `gaps`, `citations`, `ranks`, `content_gaps`, or `sov`.

## 3. Environment Keys (`.env`)

All keys can be written to `.env` or set via `POST /api/settings/env`:

| Key | Unlocks | How to Get / Configure |
|---|---|---|
| `PORT` / `HOST` | Server port/host (defaults: `8104` / `0.0.0.0`) | Set in `.env` or pass `PORT=8105 ./start.sh` |
| `DUCKDB_PATH` | DuckDB file location (default `./data/app.duckdb`) | Local file path |
| `DATABASE_URL` | Optional Postgres URL placeholder | Postgres connection string |
| `BRAND_NAME` / `BRAND_DOMAINS` | Default brand metadata | Brand name and comma-separated domains |
| `OPENAI_API_KEY` (+ `OPENAI_MODEL`, default `gpt-4.1-mini`) | Live ChatGPT / OpenAI Responses API with web search | https://platform.openai.com/api-keys |
| `PERPLEXITY_API_KEY` (+ `PERPLEXITY_MODEL`, default `sonar`) | Live Perplexity Sonar GEO runs & citations | https://www.perplexity.ai/settings/api |
| `GEMINI_API_KEY` (+ `GEMINI_MODEL`, default `gemini-2.5-flash`) | Live Google Gemini runs with Search Grounding | https://aistudio.google.com/apikey |
| `ANTHROPIC_API_KEY` (+ `ANTHROPIC_MODEL`, default `claude-sonnet-4-20250514`) | Live Claude Messages API with web search tool | https://console.anthropic.com/settings/keys |
| `SEARXNG_URL` | $0/mo self-hosted SERP rank tracking | URL of your separate SearXNG JSON API instance |
| `SERPER_API_KEY` | Fast Google SERP API & AI Overview detection | https://serper.dev |
| `SERPAPI_KEY` | Geo-targeted Google SERP API | https://serpapi.com |
| `SERPBEAR_URL` & `SERPBEAR_API_KEY` | Sync ranks from self-hosted SerpBear | Your SerpBear instance URL + API key |
| `JINA_API_KEY` | Higher rate limits on `r.jina.ai` URL-to-Markdown extraction | https://jina.ai/reader/ (works free without key) |
| `CRAWL4AI_URL` & `CRAWL4AI_API_TOKEN` | JS-rendered page crawling via self-hosted Crawl4AI | Your Crawl4AI server URL + token |

## 4. Operator Workflows

1. **Onboard a founder's real brand & competitors:**
   Call `PUT /api/settings/brands` with the user's primary brand, domains, and 3–5 competitors, then bulk-import their buyer-intent prompts via `POST /api/prompts/import` and target keywords via `POST /api/ranks/keywords`.
2. **Connect live AI & SERP keys and run a baseline audit:**
   Save keys via `POST /api/settings/env`, then trigger `POST /api/actions/run-geo` (e.g. `{"limit": 10}`) and `POST /api/actions/run-serp` (e.g. `{"limit": 20}`), and summarize the resulting `GET /api/overview` KPIs.
3. **Find competitor citation gaps & generate GEO content briefs:**
   Query `GET /api/gaps` to list prompts where competitors win and the founder's brand is missing, pick the top 3 gaps, and call `POST /api/brief` for each to deliver ready-to-write content briefs.
4. **Build a PR / outreach hitlist from AI citation sources:**
   Query `GET /api/citations?exclude_own=true` and sort by `outreach_priority` to hand the founder the exact listicles, Reddit threads, YouTube channels, and review sites AI engines cite most.
5. **Run a side-by-side competitor page gap audit:**
   Call `POST /api/content/analyze` with the founder's PDP/collection URL and a top-cited competitor URL to extract missing headings, missing entities, word-count delta, and an optimization checklist.
6. **Weekly SERP winners/losers & CSV report:**
   Query `GET /api/ranks?filter=losers` and `GET /api/ranks?filter=ai_overview` to flag ranking drops and AI Overview exposure, or export raw tables from `GET /api/export/ranks` and `GET /api/export/sov`.

## 5. Troubleshooting

- **Port 8104 already in use:** Stop the existing listener (`lsof -i :8104`) or run `PORT=8105 ./start.sh`.
- **Missing `uv` or Node.js:** Install `uv` (`curl -LsSf https://astral.sh/uv/install.sh | sh`) and Node.js 20+.
- **Resetting the database:** Call `POST /api/actions/reset-demo`, run `uv run python -m app.seed`, or delete `./data/app.duckdb` and restart `./start.sh`.
- **Scheduled / CLI runs:** Use `uv run python -m app.cron.geo_run` and `uv run python -m app.cron.cited_crawl` for cron jobs.

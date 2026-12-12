# QA Notes — Open GEO/SEO

Adversarial QA, hole-patching, UI polish, and verification pass conducted inside `/workspace/standalone-repos/open-geo-seo`.

---

## 1. Bugs & Holes Found and Fixed

1. **Invalid date query parameters caused HTTP 500 Internal Server Errors (`app/api/routes.py`, `tests/test_api.py`)**
   - `GET /api/overview`, `GET /api/citations`, and `GET /api/ranks/{keyword_id}/history` passed unvalidated `start_date` and `end_date` strings directly into DuckDB `DATE` comparisons, triggering `ConversionException` 500s on invalid inputs (`not-a-date`, `2026-99-99`).
   - **Fix:** Added `_parse_iso_date()` validating `YYYY-MM-DD` and rejecting inverted date ranges (`start_date > end_date`) with clean `400` JSON errors.

2. **Duplicate brand IDs on `PUT /api/settings/brands` caused HTTP 500 AND wiped all existing brands (`app/api/routes.py`, `app/db.py`, `tests/test_api.py`)**
   - `update_brands()` executed `DELETE FROM brands` before `executemany()`, so a duplicate primary key raised a DuckDB constraint error (500) after the table was already cleared.
   - **Fix:** Added pre-write duplicate ID validation returning `400`, and wrapped brand replacement inside an atomic `Database.replace_brands()` transaction (`BEGIN TRANSACTION` / `COMMIT` / `ROLLBACK`).

3. **Whitespace-only payloads and malformed URLs were accepted or returned 502 (`app/api/routes.py`, `app/connectors/content_fetcher.py`, `tests/test_api.py`)**
   - `POST /api/prompts` (`"   "`), `POST /api/ranks/keywords` (`"   "`), and `PUT /api/settings/brands` (`name: "   "`) passed Pydantic length checks before trimming and inserted empty strings (`200`).
   - `POST /api/content/analyze` returned `502` instead of `4xx` for blank or malformed URLs (`"    "`, `"http://"`, `"not a url !!!"`).
   - **Fix:** Added Pydantic `@field_validator` trimming/validation across `PromptCreate`, `PromptImportRequest`, `KeywordCreate`, `BrandInput`, and `ContentAnalyzeRequest`, tightened `_validate_http_url()`, and mapped `ValueError` to `400` / Pydantic validation failures to `422`.

4. **Deleting non-existent prompts or keywords returned HTTP 200 instead of 404 (`app/api/routes.py`, `tests/test_api.py`)**
   - `DELETE /api/prompts/{prompt_id}` and `DELETE /api/ranks/keywords/{keyword_id}` blindly executed `UPDATE ... SET active = FALSE` and returned `200`.
   - **Fix:** Checked for an active matching record first and raised `404` when absent.

5. **Unsupported or empty config updates silently succeeded on `POST /api/settings/env` (`app/api/routes.py`, `tests/test_api.py`)**
   - **Fix:** Reject empty `updates` and unsupported key names with clean `400` JSON errors while preserving key clearing (`""`) and masking.

6. **Empty database on cold start when ambient shell API keys existed, plus non-zero empty visibility score & null rank summary fields (`app/main.py`, `app/analysis/metrics.py`, `app/api/routes.py`, `tests/test_metrics_and_sql.py`)**
   - If the host shell had any ambient API key (e.g., `GEMINI_API_KEY`), `ensure_initialized()` skipped seeding an empty DuckDB while the app still displayed `DEMO DATA`, leaving all tables empty. Empty DBs also reported `ai_visibility_score: 7.5` (from neutral sentiment baseline) and `null` counts in `/api/ranks` summary.
   - **Fix:** Auto-seed demo data on an empty DB unless `SKIP_DEMO_SEED=1`, return `0.0` visibility when mentions/position/citations are all zero, and `COALESCE` integer rank summary aggregates to `0`.

7. **Clicking "Analyze Gap" on demo Citations URLs returned 502 (`app/seed.py`, `tests/test_api.py`)**
   - Only 7 of the 23 demo URLs in `CITATION_POOL` were pre-seeded into `crawled_pages`, so launching Content Gap analysis from Citations (e.g. `reddit.com`) triggered a live fetch against a synthetic demo URL and failed with HTTP 502.
   - **Fix:** Seeded deterministic demo `crawled_pages` snapshots for every URL in `CITATION_POOL` so every demo Citation/Quick-Pick URL analyzes cleanly offline (`force_refresh=True` or custom URLs still fetch live).

8. **`uv sync` did not install `pytest` (`pyproject.toml`)**
   - `pytest` was only listed under `[project.optional-dependencies]` (`dev`), not `[dependency-groups]`.
   - **Fix:** Added `[dependency-groups] dev = ["pytest>=8.3.0"]` and renamed package metadata to `open-geo-seo`.

9. **Mobile layout broken across all 6 pages (`web/src/App.tsx`)**
   - At `390px` viewport width, the fixed `w-60` sidebar remained open permanently, leaving `150px` for main content and causing horizontal overflow (`scrollWidth` 417px–1025px) on all 6 pages.
   - **Fix:** Added a responsive sticky mobile header bar (`< lg`) with a slide-over navigation drawer, backdrop overlay, mode badge, and theme toggle; `0px` horizontal overflow across all 6 pages at `390px`.

10. **Desktop horizontal overflow & light-mode contrast bug on Content Gap Intel (`web/src/pages/ContentGapPage.tsx`)**
    - Long `<option>` labels in the quick-pick `<select>` elements widened the grid past the `1440px` viewport (`scrollWidth: 1588`), `<option>` hardcoded dark `#111118` background in light mode, and non-existent Tailwind opacity classes (`bg-indigo-500/8`, `bg-rose-500/12`, `bg-emerald-500/12`) generated no styles.
    - **Fix:** Constrained quick-pick selects (`max-w-[200px] sm:max-w-[240px] truncate`) and grid parents (`min-w-0`), replaced hardcoded option colors with CSS variables, and fixed Tailwind opacity classes.

11. **Prompt Explorer filter pills zeroed out sibling counts + missing error handling (`app/api/routes.py`, `web/src/pages/PromptsPage.tsx`, `web/src/types.ts`)**
    - Status pill counts (`Won`, `Partial`, `Competitor Gaps`) were computed client-side from already-filtered `items`, so selecting `Won (8)` dropped `Competitor Gaps` to `(0)`. Async handlers also lacked `.catch()` error handling and drawer/modal Escape/backdrop close.
    - **Fix:** Returned `status_counts` from `GET /api/prompts`, wired error banners on all API mutations/fetches, added Escape/backdrop dismiss, fixed negative/neutral sentiment coloring, and connected Overview's "Inspect Competitor GEO Gaps" CTA to pre-filter `competitor_gap`.

12. **Settings brand domain input broke comma entry (`web/src/pages/SettingsPage.tsx`)**
    - Splitting and filtering on commas inside `onChange` stripped trailing commas immediately, making it impossible to type a second comma-separated domain.
    - **Fix:** Stored raw `domainsText` per brand row in draft state and parsed comma-separated domains on save, added client-side blank-name validation, preserved a Primary brand when deleting rows, and added a per-key `Clear` button for saved env keys.

13. **Missing empty/error states & minor display bugs on Overview, Citations, and Ranks (`web/src/pages/OverviewPage.tsx`, `web/src/pages/CitationsPage.tsx`, `web/src/pages/RanksPage.tsx`)**
    - Fixed hardcoded `"All 60 →"` label, hardcoded `+` on negative sentiment, `#0.0` rank display when unmentioned, neutral `delta_30d === 0` coloring, date-range anchoring against `meta.max_date`, missing empty table states on Citations/Ranks/Content Gap, missing empty chart state on newly added keywords, and missing `.catch()` error banners.

14. **`start.sh` missing busy-port check + Docker/env/docs/branding alignment (`start.sh`, `Dockerfile`, `docker-compose.yml`, `.env.example`, `.gitignore`, `README.md`, `BLUEPRINT.md`, `web/index.html`, `web/package.json`, `web/src/App.tsx`, `app/*.py`)**
    - Added explicit busy-port detection (`ss`/`lsof`/Python socket check) with clear `PORT=8105 ./start.sh` hint while preserving `PORT` env override.
    - Updated `docker-compose.yml` to service `open-geo-seo` on port `8104` with `env_file` `required: false` and healthcheck; added `exec` in `Dockerfile`; updated `.gitignore` (`data/*.duckdb*`, `logs/`); documented `SKIP_DEMO_SEED` in `.env.example`.
    - Standardized product branding to **Open GEO/SEO** across UI, `<title>`, FastAPI OpenAPI title, CSV export filenames (`open-geo-seo-*.csv`), User-Agent, README, and BLUEPRINT, and added **AI Commerce Community** CTAs linking `https://ai-commerce-community.up.railway.app`.

---

## 2. Verification Summary

- **Pytest (`uv sync && uv run pytest -q`):** `27 passed, 1 warning in 7.74s` (up from 20 baseline tests; 7 regression tests added).
- **Frontend Typecheck & Production Build (`cd web && npx tsc --noEmit && npm run build`):** Passed with `0` TypeScript errors (`dist/index.html`, `dist/assets/index-ObyJzgj8.css`, `dist/assets/index-CtS0Vha3.js` built in `2.63s`).
- **`start.sh` busy-port test:** Verified `PORT=8104 ./start.sh` while port 8104 was occupied exited with code `1` and printed `Error: Port 8104 is already in use.`
- **Port cleanup:** Verified `ss -ltn | grep 8104` returned no listeners after stopping the test server.

---

## 3. Live API Routes Exercised (`http://127.0.0.1:8104`)

| Method | Route / Test Case | Observed Status |
|---|---|---|
| `GET` | `/api/health` | `200` |
| `GET` | `/api/nonexistent` | `404` |
| `GET` | `/openapi.json` | `200` |
| `GET` | `/` | `200` |
| `GET` | `/api/overview` | `200` |
| `GET` | `/api/overview?engine=chatgpt&brand=Solis%20%26%20Cove` | `200` |
| `GET` | `/api/overview?start_date=2026-01-01&end_date=2026-12-31` | `200` |
| `GET` | `/api/overview?start_date=not-a-date` | `400` |
| `GET` | `/api/overview?end_date=2026-99-99` | `400` |
| `GET` | `/api/overview?start_date=2026-12-31&end_date=2026-01-01` | `400` |
| `GET` | `/api/prompts` | `200` |
| `GET` | `/api/prompts?gap_status=won` | `200` |
| `GET` | `/api/prompts?intent=commercial&gap_status=competitor_gap&search=gold` | `200` |
| `GET` | `/api/prompts/prompt-001/runs` | `200` |
| `GET` | `/api/prompts/prompt-001/runs?engine=perplexity` | `200` |
| `GET` | `/api/prompts/does-not-exist/runs` | `404` |
| `POST` | `/api/prompts` (valid) | `200` |
| `POST` | `/api/prompts` (whitespace `"   "` / too short `"ab"`) | `422` |
| `DELETE` | `/api/prompts/{created_id}` | `200` |
| `DELETE` | `/api/prompts/does-not-exist` | `404` |
| `POST` | `/api/prompts/import` (valid CSV) | `200` |
| `POST` | `/api/prompts/import` (invalid CSV headers) | `400` |
| `GET` | `/api/gaps` & `/api/gaps?brand=Solis%20%26%20Cove&product_line=Waterproof%20Necklaces` | `200` |
| `POST` | `/api/brief` (valid `prompt-004`) | `200` |
| `POST` | `/api/brief` (missing prompt / empty body) | `404` / `422` |
| `GET` | `/api/citations` & filtered query | `200` |
| `GET` | `/api/citations?start_date=bad-date` & `?end_date=bad-date` | `400` |
| `GET` | `/api/ranks` & filtered query | `200` |
| `GET` | `/api/ranks/kw-001/history` | `200` |
| `GET` | `/api/ranks/kw-001/history?start_date=bad-date` | `400` |
| `GET` | `/api/ranks/does-not-exist/history` | `404` |
| `POST` | `/api/ranks/keywords` (valid) | `200` |
| `POST` | `/api/ranks/keywords` (whitespace / negative volume) | `422` |
| `DELETE` | `/api/ranks/keywords/{created_id}` | `200` |
| `DELETE` | `/api/ranks/keywords/does-not-exist` | `404` |
| `GET` | `/api/content/gaps` | `200` |
| `POST` | `/api/content/analyze` (cached URLs) | `200` |
| `POST` | `/api/content/analyze` (blank / malformed URLs) | `422` |
| `GET` | `/api/settings` | `200` |
| `POST` | `/api/settings/env` (empty / unsupported key) | `400` |
| `PUT` | `/api/settings/brands` (empty list / duplicate IDs) | `400` |
| `PUT` | `/api/settings/brands` (whitespace brand name) | `422` |
| `POST` | `/api/actions/run-geo` (invalid `limit: 999`) | `422` |
| `POST` | `/api/actions/run-serp` (valid unconfigured -> skipped / invalid `limit: 0`) | `200` / `422` |
| `POST` | `/api/actions/reset-demo` | `200` |
| `GET` | `/api/export/prompts` (42 rows), `gaps` (32), `citations` (19), `ranks` (61), `content_gaps` (5), `sov` (192) | `200` |
| `GET` | `/api/export/invalid_dataset` | `404` |

Total `5xx` responses across all tested routes: **0**.

---

## 4. Playwright Headless Chromium Verification (`google-chrome`)

Tested across all 6 pages at both desktop (`1440×900`) and mobile (`390×844`) viewports, plus interactive regression checks (theme persistence across reload, Overview→Prompts gap filter handoff, stable Prompt status pill counts, Answer Inspector drawer + GEO Brief generation + Escape close, Citations empty state + Analyze Gap handoff + Content Gap run, Ranks empty state + 90-day history chart, Settings comma-separated domain typing, and AI Commerce Community CTA presence).

| Page / Tab | Desktop (1440px) Console Errors | Desktop OverflowX | Mobile (390px) Console Errors | Mobile OverflowX | Failed HTTP Requests |
|---|---:|---|---:|---|---:|
| GEO Overview | 0 | No (1440/1440) | 0 | No (390/390) | 0 |
| Prompt Explorer | 0 | No (1440/1440) | 0 | No (390/390) | 0 |
| Citation Sources | 0 | No (1440/1440) | 0 | No (390/390) | 0 |
| SERP Rank Tracker | 0 | No (1440/1440) | 0 | No (390/390) | 0 |
| Content Gap Intel | 0 | No (1440/1440) | 0 | No (390/390) | 0 |
| Settings & Connect | 0 | No (1440/1440) | 0 | No (390/390) | 0 |

# CLAUDE.md — Open GEO/SEO

This repository is **Open GEO/SEO**, a self-hosted AI visibility (GEO), SERP rank tracker, and competitor content gap analyzer (FastAPI + DuckDB + React).

## Agent Instructions

1. **Read [`SKILL.md`](./SKILL.md) first** — it documents every live REST endpoint, `.env` variable, and operator workflow.
2. **Start the app** by running `./start.sh` from the repo root (default port `8104`; override with `PORT=8105 ./start.sh`).
3. **Verify health** by checking `GET http://localhost:8104/api/health` returns `"status": "ok"`.
4. **Automate via the local REST API** (`http://localhost:8104/api/*`) instead of manually editing DuckDB files:
   - Configure brands (`PUT /api/settings/brands`) and API keys (`POST /api/settings/env`).
   - Import prompts (`POST /api/prompts/import`), add keywords (`POST /api/ranks/keywords`), and run live checks (`POST /api/actions/run-geo`, `POST /api/actions/run-serp`).
   - Query gaps (`GET /api/gaps`), generate briefs (`POST /api/brief`), inspect citations (`GET /api/citations`), and compare URLs (`POST /api/content/analyze`).
5. **Never commit `.env` or `data/*.duckdb*`** — secrets stay strictly local.

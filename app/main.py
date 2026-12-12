"""FastAPI application entry point for Open GEO/SEO."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router as api_router
from app.config import PROJECT_ROOT, get_env
from app.db import get_db
from app.models_runner import run_models
from app.seed import seed_demo_data

WEB_DIST_DIR = PROJECT_ROOT / "web" / "dist"


def ensure_initialized() -> None:
    """Initialize DB, auto-seed demo data on first start if empty, and build SQL views."""
    db = get_db()
    prompt_count = int(db.scalar("SELECT COUNT(*) FROM prompts") or 0)
    run_count = int(db.scalar("SELECT COUNT(*) FROM ai_runs") or 0)
    skip_seed = get_env("SKIP_DEMO_SEED", "").lower() in ("1", "true", "yes")
    if prompt_count == 0 and run_count == 0 and not skip_seed:
        seed_demo_data(db, reset=False)
    else:
        run_models(db)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    ensure_initialized()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Open GEO/SEO — AI Citation & Rank Tracker",
        version="1.0.0",
        description="Free, self-hosted AI visibility, citation tracking, SERP rank tracking, and competitor content intel.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router)

    # Serve built Vite frontend at '/' with SPA fallback
    assets_dir = WEB_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found")
        if WEB_DIST_DIR.exists():
            requested = (WEB_DIST_DIR / full_path).resolve()
            if full_path and requested.is_file() and str(requested).startswith(str(WEB_DIST_DIR.resolve())):
                return FileResponse(str(requested))
            index_file = WEB_DIST_DIR / "index.html"
            if index_file.exists():
                return FileResponse(str(index_file))
        raise HTTPException(
            status_code=503,
            detail="Frontend build not found at ./web/dist. Run 'cd web && npm install && npm run build' or './start.sh'.",
        )

    return app


app = create_app()

"""dbt-style sequential SQL model runner for ./models/*.sql."""

from __future__ import annotations

from pathlib import Path

from app.config import PROJECT_ROOT
from app.db import Database, get_db

MODELS_DIR = PROJECT_ROOT / "models"


def run_models(db: Database | None = None, models_dir: Path | None = None) -> list[str]:
    """Execute all .sql files in ./models in alphabetical order."""
    database = db or get_db()
    directory = models_dir or MODELS_DIR
    if not directory.exists():
        return []

    executed: list[str] = []
    for sql_file in sorted(directory.glob("*.sql")):
        sql = sql_file.read_text(encoding="utf-8")
        if sql.strip():
            database.execute(sql)
            executed.append(sql_file.name)
    return executed


if __name__ == "__main__":
    ran = run_models()
    print(f"Executed {len(ran)} SQL models: {', '.join(ran)}")

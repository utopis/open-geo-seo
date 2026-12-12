"""Pytest fixtures providing an isolated seeded DuckDB instance and FastAPI TestClient."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

from app.db import Database, reset_db_instance
from app.main import create_app
from app.seed import seed_demo_data


@pytest.fixture(scope="session")
def seeded_db(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Database]:
    db_file: Path = tmp_path_factory.mktemp("geo_db") / "test_app.duckdb"
    db = Database(db_file)
    seed_demo_data(db, reset=True, anchor_date=date(2026, 12, 12))
    reset_db_instance(db)
    yield db
    reset_db_instance(None)
    db.close()


@pytest.fixture(scope="session")
def client(seeded_db: Database) -> Iterator[TestClient]:
    app = create_app()
    with TestClient(app) as tc:
        yield tc

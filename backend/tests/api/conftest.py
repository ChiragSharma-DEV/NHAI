"""Pytest fixtures for API integration tests."""

from __future__ import annotations

import sys
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app
from app.models.db import init_db, reset_engine


@pytest.fixture()
def storage_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[Path, None, None]:
    """Isolate DPR_STORAGE and SQLite database per test."""
    target = tmp_path / "storage"
    monkeypatch.setenv("DPR_STORAGE", str(target))
    reset_engine()
    init_db()
    yield target
    reset_engine()


@pytest.fixture()
def client(storage_dir: Path) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient bound to isolated test storage."""
    with TestClient(app) as test_client:
        yield test_client

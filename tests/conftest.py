"""Shared fixtures. Environment is set before the app module is imported."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

TEST_DB = Path(__file__).resolve().parent / ".tmp-mia.db"
os.environ["MIA_DB_PATH"] = str(TEST_DB)
os.environ["MIA_ANALYSIS_MODE"] = "offline"
os.environ["MIA_ALLOW_NETWORK"] = "0"
os.environ.pop("OPENAI_API_KEY", None)


@pytest.fixture()
def db_file(tmp_path: Path) -> Path:
    return tmp_path / "mia.db"


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "api.db"
    monkeypatch.setenv("MIA_DB_PATH", str(db_path))
    monkeypatch.setenv("MIA_ANALYSIS_MODE", "offline")
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client

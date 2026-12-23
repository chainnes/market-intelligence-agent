"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SAMPLE_DIR = DATA_DIR / "sample"
FRONTEND_DIR = ROOT / "frontend"
MIGRATIONS_DIR = ROOT / "migrations"
SQLITE_SCHEMA = MIGRATIONS_DIR / "sqlite.sql"


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def db_path() -> Path:
    raw = _env("MIA_DB_PATH", str(DATA_DIR / "mia.db"))
    path = Path(raw)
    if not path.is_absolute():
        path = ROOT / path
    return path


def analysis_mode() -> str:
    mode = _env("MIA_ANALYSIS_MODE", "offline").lower() or "offline"
    if mode not in {"auto", "offline", "openai", "ollama"}:
        return "offline"
    return mode


def allow_network() -> bool:
    return _env("MIA_ALLOW_NETWORK", "0") in {"1", "true", "TRUE", "yes", "YES"}


def openai_api_key() -> str:
    return _env("OPENAI_API_KEY")


def openai_base_url() -> str:
    return _env("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")


def openai_model() -> str:
    return _env("OPENAI_MODEL", "gpt-4o-mini")


def ollama_base_url() -> str:
    return _env("OLLAMA_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")


def ollama_model() -> str:
    return _env("OLLAMA_MODEL", "llama3.2")


def live_rss_urls() -> list[str]:
    raw = _env("MIA_LIVE_RSS_URLS")
    return [item.strip() for item in raw.split(",") if item.strip()]


def live_web_urls() -> list[str]:
    raw = _env("MIA_LIVE_WEB_URLS")
    return [item.strip() for item in raw.split(",") if item.strip()]


def host() -> str:
    return _env("MIA_HOST", "127.0.0.1")


def port() -> int:
    try:
        return int(_env("MIA_PORT", "8000"))
    except ValueError:
        return 8000

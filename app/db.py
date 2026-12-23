"""SQLite persistence for signals, briefs, alerts, and pipeline runs."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from app.config import SQLITE_SCHEMA, db_path


def connect(path: Path | None = None) -> sqlite3.Connection:
    db_file = path or db_path()
    db_file.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_file))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(path: Path | None = None) -> None:
    schema = SQLITE_SCHEMA.read_text(encoding="utf-8")
    with connect(path) as conn:
        conn.executescript(schema)
        conn.commit()


@contextmanager
def session(path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = connect(path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    data = dict(row)
    if "is_sample" in data:
        data["is_sample"] = bool(data["is_sample"])
    if "signal_ids" in data and isinstance(data["signal_ids"], str):
        try:
            data["signal_ids"] = json.loads(data["signal_ids"])
        except json.JSONDecodeError:
            data["signal_ids"] = []
    if "analysis_json" in data and isinstance(data["analysis_json"], str) and data["analysis_json"]:
        try:
            data["analysis_json"] = json.loads(data["analysis_json"])
        except json.JSONDecodeError:
            pass
    return data


def fetch_all(conn: sqlite3.Connection, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    rows = conn.execute(sql, params).fetchall()
    return [row_to_dict(row) for row in rows if row is not None]  # type: ignore[misc]


def fetch_one(conn: sqlite3.Connection, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    return row_to_dict(conn.execute(sql, params).fetchone())

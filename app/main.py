"""FastAPI application and static dashboard host."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.analysis.llm import resolve_mode
from app.analysis.pipeline import ingest_n8n_signals, latest_digest, run_pipeline
from app.collectors.sample import load_competitors
from app.config import FRONTEND_DIR, db_path
from app.db import fetch_all, fetch_one, init_db, session


def _db() -> Path:
    return db_path()


def seed_if_empty() -> None:
    init_db(_db())
    with session(_db()) as conn:
        existing = fetch_one(conn, "SELECT id FROM pipeline_runs LIMIT 1")
    if existing is None:
        run_pipeline(_db(), mode="offline")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    seed_if_empty()
    yield


app = FastAPI(
    title="Market Intelligence Agent",
    description="Collect competitor signals, generate briefs, and serve alert digests.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class PipelineRequest(BaseModel):
    mode: str | None = Field(default=None, description="offline, openai, ollama, or auto")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "market-intelligence-agent",
        "analysis_mode": resolve_mode(),
        "sample_data": True,
    }


@app.get("/api/stats")
def stats() -> dict[str, Any]:
    init_db(_db())
    with session(_db()) as conn:
        counts = {
            "competitors": fetch_one(conn, "SELECT COUNT(*) AS n FROM competitors")["n"],
            "signals": fetch_one(conn, "SELECT COUNT(*) AS n FROM signals")["n"],
            "briefs": fetch_one(conn, "SELECT COUNT(*) AS n FROM briefs")["n"],
            "alerts": fetch_one(conn, "SELECT COUNT(*) AS n FROM alerts")["n"],
            "high_priority_alerts": fetch_one(
                conn,
                "SELECT COUNT(*) AS n FROM alerts WHERE severity IN ('high', 'critical')",
            )["n"],
        }
        latest = fetch_one(conn, "SELECT * FROM pipeline_runs ORDER BY started_at DESC LIMIT 1")
    return {
        "counts": counts,
        "latest_run": latest,
        "analysis_mode": resolve_mode(),
        "sample_data": True,
        "disclaimer": "Dashboard figures are generated from SAMPLE / SYNTHETIC feeds unless live collection is enabled.",
    }


@app.get("/api/competitors")
def competitors() -> dict[str, Any]:
    init_db(_db())
    with session(_db()) as conn:
        rows = fetch_all(conn, "SELECT * FROM competitors ORDER BY name ASC")
    return {"items": rows, "sample_data": True}


@app.get("/api/signals")
def signals(
    competitor_id: str | None = None,
    signal_type: str | None = None,
    q: str | None = Query(default=None),
) -> dict[str, Any]:
    init_db(_db())
    sql = "SELECT * FROM signals WHERE 1=1"
    params: list[Any] = []
    if competitor_id:
        sql += " AND competitor_id = ?"
        params.append(competitor_id)
    if signal_type:
        sql += " AND signal_type = ?"
        params.append(signal_type)
    if q:
        sql += " AND (title LIKE ? OR summary LIKE ?)"
        like = f"%{q}%"
        params.extend([like, like])
    sql += " ORDER BY importance DESC, title ASC"
    with session(_db()) as conn:
        rows = fetch_all(conn, sql, tuple(params))
    return {"items": rows, "sample_data": True}


@app.get("/api/briefs")
def briefs(competitor_id: str | None = None) -> dict[str, Any]:
    init_db(_db())
    sql = "SELECT * FROM briefs"
    params: tuple[Any, ...] = ()
    if competitor_id:
        sql += " WHERE competitor_id = ?"
        params = (competitor_id,)
    sql += " ORDER BY title ASC"
    with session(_db()) as conn:
        rows = fetch_all(conn, sql, params)
    return {"items": rows, "sample_data": True}


@app.get("/api/briefs/{brief_id}")
def brief_detail(brief_id: str) -> dict[str, Any]:
    init_db(_db())
    with session(_db()) as conn:
        brief = fetch_one(conn, "SELECT * FROM briefs WHERE id = ?", (brief_id,))
        if brief is None:
            raise HTTPException(status_code=404, detail="Brief not found")
        signal_ids = brief.get("signal_ids") or []
        signals = []
        if signal_ids:
            placeholders = ",".join("?" for _ in signal_ids)
            signals = fetch_all(
                conn,
                f"SELECT * FROM signals WHERE id IN ({placeholders}) ORDER BY importance DESC",
                tuple(signal_ids),
            )
        alerts = fetch_all(conn, "SELECT * FROM alerts WHERE brief_id = ? ORDER BY severity DESC", (brief_id,))
    return {"brief": brief, "signals": signals, "alerts": alerts, "sample_data": True}


@app.get("/api/alerts")
def alerts(severity: str | None = None) -> dict[str, Any]:
    init_db(_db())
    sql = "SELECT * FROM alerts"
    params: tuple[Any, ...] = ()
    if severity:
        sql += " WHERE severity = ?"
        params = (severity,)
    sql += " ORDER BY created_at DESC, title ASC"
    with session(_db()) as conn:
        rows = fetch_all(conn, sql, params)
    return {"items": rows, "sample_data": True}


@app.get("/api/runs")
def runs() -> dict[str, Any]:
    init_db(_db())
    with session(_db()) as conn:
        rows = fetch_all(conn, "SELECT * FROM pipeline_runs ORDER BY started_at DESC LIMIT 20")
    return {"items": rows}


@app.post("/api/pipeline/run")
def pipeline_run(body: PipelineRequest | None = None) -> dict[str, Any]:
    mode = body.mode if body else None
    result = run_pipeline(_db(), mode=mode)
    return result


@app.get("/api/n8n/digest")
def n8n_digest() -> dict[str, Any]:
    return latest_digest(_db())


@app.post("/api/n8n/webhook")
def n8n_webhook(payload: dict[str, Any]) -> dict[str, Any]:
    init_db(_db())
    competitors = load_competitors()
    with session(_db()) as conn:
        stored = ingest_n8n_signals(conn, payload, competitors, resolve_mode())
    result = run_pipeline(_db())
    result["ingested"] = stored
    return result


@app.get("/")
def dashboard() -> FileResponse:
    index = FRONTEND_DIR / "index.html"
    if not index.exists():
        raise HTTPException(status_code=404, detail="Dashboard is missing")
    return FileResponse(index)


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

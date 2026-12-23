from app.analysis.pipeline import content_hash, run_pipeline
from app.db import fetch_all, fetch_one, session
from app.models import RawSignal


def test_pipeline_stores_briefs_alerts_and_sample_flags(db_file):
    result = run_pipeline(db_file, mode="offline")
    run = result["run"]
    assert run["status"] == "succeeded"
    assert run["analysis_mode"] == "offline"
    assert run["signals_collected"] >= 10
    assert run["briefs_created"] >= 4
    assert run["alerts_created"] >= 1

    with session(db_file) as conn:
        signals = fetch_all(conn, "SELECT * FROM signals")
        briefs = fetch_all(conn, "SELECT * FROM briefs")
        alerts = fetch_all(conn, "SELECT * FROM alerts")
        competitors = fetch_all(conn, "SELECT * FROM competitors")

    assert signals
    assert briefs
    assert alerts
    assert all(item["is_sample"] for item in signals)
    assert all(item["is_sample"] for item in briefs)
    assert {item["id"] for item in competitors} >= {"helioforge", "verdant", "northwind", "lumen"}
    assert result["n8n"]["event"] == "alert_digest"
    assert result["n8n"]["sample_data"] is True


def test_pipeline_is_idempotent_for_sample_hashes(db_file):
    first = run_pipeline(db_file, mode="offline")
    second = run_pipeline(db_file, mode="offline")
    with session(db_file) as conn:
        count = fetch_one(conn, "SELECT COUNT(*) AS n FROM signals")["n"]
    assert first["run"]["signals_collected"] == second["run"]["signals_collected"]
    assert count == first["run"]["signals_collected"]


def test_content_hash_is_stable():
    signal = RawSignal(source_id="s", title="Hello", url="https://example.invalid/a")
    assert content_hash(signal) == content_hash(signal)

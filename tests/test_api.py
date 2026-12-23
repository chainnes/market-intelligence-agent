from pathlib import Path

from app.config import FRONTEND_DIR


def test_health_and_dashboard(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["analysis_mode"] == "offline"

    page = client.get("/")
    assert page.status_code == 200
    assert "Market Intelligence Agent" in page.text
    assert "SAMPLE / SYNTHETIC DATA" in page.text

    css = client.get("/static/styles.css")
    js = client.get("/static/app.js")
    assert css.status_code == 200
    assert js.status_code == 200
    assert (FRONTEND_DIR / "index.html").exists()


def test_dashboard_endpoints_after_startup(client):
    stats = client.get("/api/stats").json()
    assert stats["counts"]["signals"] >= 10
    assert stats["sample_data"] is True

    briefs = client.get("/api/briefs").json()["items"]
    assert briefs
    detail = client.get(f"/api/briefs/{briefs[0]['id']}")
    assert detail.status_code == 200
    assert detail.json()["brief"]["id"] == briefs[0]["id"]

    signals = client.get("/api/signals", params={"q": "HelioForge"}).json()["items"]
    assert signals
    assert all("HelioForge" in item["title"] or "HelioForge" in (item["summary"] or "") for item in signals)

    alerts = client.get("/api/alerts").json()["items"]
    assert alerts

    digest = client.get("/api/n8n/digest").json()
    assert digest["event"] == "alert_digest"
    assert digest["counts"]["briefs"] >= 1


def test_pipeline_run_and_n8n_webhook(client):
    run = client.post("/api/pipeline/run", json={"mode": "offline"})
    assert run.status_code == 200
    assert run.json()["run"]["status"] == "succeeded"

    webhook = client.post(
        "/api/n8n/webhook",
        json={
            "title": "SAMPLE: Northwind Microgrids schedules follow-up islanding test",
            "summary": "SAMPLE SYNTHETIC n8n payload for Northwind Microgrids.",
            "url": "https://example.invalid/n8n/northwind-islanding",
        },
    )
    assert webhook.status_code == 200
    assert webhook.json()["ingested"] >= 1
    signals = client.get("/api/signals", params={"q": "islanding"}).json()["items"]
    assert signals


def test_missing_brief_returns_404(client):
    response = client.get("/api/briefs/does-not-exist")
    assert response.status_code == 404


def test_frontend_files_are_english():
    html = Path(FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
    assert 'lang="en"' in html
    assert "Run pipeline" in html

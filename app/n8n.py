"""n8n-friendly webhook payload helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def digest_payload(
    *,
    run_id: str,
    analysis_mode: str,
    briefs: list[dict[str, Any]],
    alerts: list[dict[str, Any]],
    signals: list[dict[str, Any]],
) -> dict[str, Any]:
    """Return a stable JSON body that n8n HTTP or Webhook nodes can consume."""
    high_alerts = [item for item in alerts if item.get("severity") in {"high", "critical"}]
    return {
        "source": "market-intelligence-agent",
        "event": "alert_digest",
        "generated_at": utc_now(),
        "run_id": run_id,
        "analysis_mode": analysis_mode,
        "sample_data": True,
        "counts": {
            "briefs": len(briefs),
            "alerts": len(alerts),
            "high_priority_alerts": len(high_alerts),
            "signals": len(signals),
        },
        "digest": {
            "headline": _digest_headline(high_alerts, briefs),
            "high_priority_alerts": high_alerts,
        },
        "briefs": briefs,
        "alerts": alerts,
        "signals": signals,
    }


def parse_inbound_webhook(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Accept a loose n8n payload and normalize it into signal-like records."""
    items: list[dict[str, Any]] = []
    if isinstance(payload.get("signals"), list):
        candidates = payload["signals"]
    elif isinstance(payload.get("items"), list):
        candidates = payload["items"]
    elif payload.get("title"):
        candidates = [payload]
    else:
        candidates = []

    for raw in candidates:
        if not isinstance(raw, dict):
            continue
        title = str(raw.get("title") or raw.get("headline") or "").strip()
        if not title:
            continue
        items.append(
            {
                "title": title,
                "url": str(raw.get("url") or raw.get("link") or ""),
                "summary": str(raw.get("summary") or raw.get("description") or raw.get("body") or ""),
                "body": str(raw.get("body") or raw.get("content") or raw.get("summary") or ""),
                "published_at": str(raw.get("published_at") or raw.get("pubDate") or ""),
                "source": str(raw.get("source") or "n8n"),
            }
        )
    return items


def _digest_headline(high_alerts: list[dict[str, Any]], briefs: list[dict[str, Any]]) -> str:
    if high_alerts:
        return f"{len(high_alerts)} high-priority market alert(s) require review."
    if briefs:
        return f"{len(briefs)} intelligence brief(s) are ready."
    return "No new market alerts."

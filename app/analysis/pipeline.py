"""End-to-end collection, analysis, briefing, and alert pipeline."""

from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path
from typing import Any

from app.analysis.llm import analyze_signal, resolve_mode
from app.analysis.offline import severity_for
from app.collectors.sample import collect_sample_signals, load_competitors
from app.db import fetch_all, fetch_one, init_db, session
from app.models import BriefDraft, Competitor, RawSignal
from app.n8n import digest_payload, parse_inbound_webhook, utc_now


def content_hash(signal: RawSignal) -> str:
    basis = "|".join(
        [
            signal.source_id.strip().lower(),
            signal.url.strip().lower(),
            signal.title.strip().lower(),
        ]
    )
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()


def _stable_id(prefix: str, *parts: str) -> str:
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16]
    return f"{prefix}_{digest}"


def seed_reference_data(conn, competitors: list[Competitor], sources) -> None:
    for competitor in competitors:
        conn.execute(
            """
            INSERT INTO competitors (id, name, website, sector, notes, is_sample)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name=excluded.name,
                website=excluded.website,
                sector=excluded.sector,
                notes=excluded.notes,
                is_sample=excluded.is_sample
            """,
            (
                competitor.id,
                competitor.name,
                competitor.website,
                competitor.sector,
                competitor.notes,
                1 if competitor.is_sample else 0,
            ),
        )
    for source in sources:
        conn.execute(
            """
            INSERT INTO sources (id, name, kind, url, is_sample)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name=excluded.name,
                kind=excluded.kind,
                url=excluded.url,
                is_sample=excluded.is_sample
            """,
            (
                source.id,
                source.name,
                source.kind,
                source.url,
                1 if source.is_sample else 0,
            ),
        )


def store_signal(conn, signal: RawSignal, analysis, collected_at: str) -> tuple[str, bool]:
    digest = content_hash(signal)
    existing = fetch_one(conn, "SELECT id FROM signals WHERE content_hash = ?", (digest,))
    signal_id = existing["id"] if existing else _stable_id("sig", digest)
    conn.execute(
        """
        INSERT INTO signals (
            id, source_id, competitor_id, title, url, summary, body, published_at,
            collected_at, content_hash, signal_type, sentiment, importance,
            analysis_mode, analysis_json, is_sample
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            competitor_id=excluded.competitor_id,
            summary=excluded.summary,
            body=excluded.body,
            signal_type=excluded.signal_type,
            sentiment=excluded.sentiment,
            importance=excluded.importance,
            analysis_mode=excluded.analysis_mode,
            analysis_json=excluded.analysis_json
        """,
        (
            signal_id,
            signal.source_id,
            analysis.competitor_id,
            signal.title,
            signal.url,
            signal.summary,
            signal.body,
            signal.published_at,
            collected_at,
            digest,
            analysis.signal_type,
            analysis.sentiment,
            analysis.importance,
            analysis.analysis_mode,
            json.dumps(analysis.to_dict(), ensure_ascii=True),
            1 if signal.is_sample else 0,
        ),
    )
    return signal_id, existing is None


def _period_bounds(signals: list[dict[str, Any]]) -> tuple[str, str]:
    dates = sorted(item.get("published_at") or item.get("collected_at") or "" for item in signals)
    dates = [item for item in dates if item]
    if not dates:
        now = utc_now()
        return now, now
    return dates[0], dates[-1]


def build_briefs(
    stored_signals: list[dict[str, Any]],
    competitors: list[Competitor],
    analysis_mode: str,
) -> list[BriefDraft]:
    by_competitor: dict[str | None, list[dict[str, Any]]] = {}
    for signal in stored_signals:
        by_competitor.setdefault(signal.get("competitor_id"), []).append(signal)

    names = {item.id: item.name for item in competitors}
    drafts: list[BriefDraft] = []
    for competitor_id, group in sorted(by_competitor.items(), key=lambda item: item[0] or "market"):
        group = sorted(group, key=lambda item: (-int(item.get("importance") or 0), item.get("title") or ""))
        label = names.get(competitor_id, "Market overview") if competitor_id else "Market overview"
        top = group[0]
        types = sorted({item.get("signal_type") or "market" for item in group})
        negatives = [item for item in group if item.get("sentiment") == "negative"]
        period_start, period_end = _period_bounds(group)
        headline = f"{label}: {top.get('title')}"
        summary_bits = [
            f"{len(group)} signal(s) collected for {label}.",
            f"Dominant themes: {', '.join(types)}.",
            f"Highest-importance item scored {top.get('importance')}: {top.get('title')}.",
        ]
        if negatives:
            summary_bits.append(f"{len(negatives)} negative operational or commercial signal(s) detected.")
        implications = (
            f"{label} activity in this window centers on {', '.join(types)}. "
            "Review pricing, launch, and reliability signals before the next planning cycle."
        )
        actions = (
            "1. Confirm whether the highest-importance signal changes win/loss messaging. "
            "2. Brief sales or delivery leads on competitor moves. "
            "3. Watch follow-on coverage in the next collection run."
        )
        drafts.append(
            BriefDraft(
                title=f"{label} intelligence brief",
                competitor_id=competitor_id,
                headline=headline,
                summary=" ".join(summary_bits),
                implications=implications,
                recommended_actions=actions,
                signal_ids=[item["id"] for item in group],
                analysis_mode=analysis_mode,
                period_start=period_start,
                period_end=period_end,
            )
        )
    return drafts


def store_briefs_and_alerts(conn, drafts: list[BriefDraft], created_at: str) -> tuple[int, int]:
    brief_count = 0
    alert_count = 0
    for draft in drafts:
        brief_id = _stable_id("brf", draft.competitor_id or "market", draft.title)
        conn.execute(
            """
            INSERT INTO briefs (
                id, title, competitor_id, period_start, period_end, headline, summary,
                implications, recommended_actions, signal_ids, analysis_mode, created_at, is_sample
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            ON CONFLICT(id) DO UPDATE SET
                period_start=excluded.period_start,
                period_end=excluded.period_end,
                headline=excluded.headline,
                summary=excluded.summary,
                implications=excluded.implications,
                recommended_actions=excluded.recommended_actions,
                signal_ids=excluded.signal_ids,
                analysis_mode=excluded.analysis_mode,
                created_at=excluded.created_at
            """,
            (
                brief_id,
                draft.title,
                draft.competitor_id,
                draft.period_start,
                draft.period_end,
                draft.headline,
                draft.summary,
                draft.implications,
                draft.recommended_actions,
                json.dumps(draft.signal_ids),
                draft.analysis_mode,
                created_at,
            ),
        )
        brief_count += 1
        placeholders = ",".join("?" for _ in draft.signal_ids) or "''"
        rows = []
        if draft.signal_ids:
            rows = fetch_all(
                conn,
                f"SELECT * FROM signals WHERE id IN ({placeholders})",
                tuple(draft.signal_ids),
            )
        for signal in rows:
            importance = int(signal.get("importance") or 0)
            if importance < 55:
                continue
            severity = severity_for(importance, signal.get("sentiment") or "neutral")
            alert_id = _stable_id("alt", brief_id, signal["id"])
            conn.execute(
                """
                INSERT INTO alerts (id, brief_id, signal_id, severity, title, body, created_at, is_sample)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                ON CONFLICT(id) DO UPDATE SET
                    severity=excluded.severity,
                    title=excluded.title,
                    body=excluded.body,
                    created_at=excluded.created_at
                """,
                (
                    alert_id,
                    brief_id,
                    signal["id"],
                    severity,
                    signal["title"],
                    f"{severity.upper()} alert from {signal.get('signal_type')} signal. {signal.get('summary') or ''}".strip(),
                    created_at,
                ),
            )
            alert_count += 1
    return brief_count, alert_count


def ingest_n8n_signals(conn, payload: dict[str, Any], competitors: list[Competitor], mode: str) -> int:
    items = parse_inbound_webhook(payload)
    collected_at = utc_now()
    source_id = "n8n-webhook"
    conn.execute(
        """
        INSERT INTO sources (id, name, kind, url, is_sample)
        VALUES (?, ?, ?, ?, 0)
        ON CONFLICT(id) DO NOTHING
        """,
        (source_id, "n8n webhook", "n8n", ""),
    )
    stored = 0
    for item in items:
        signal = RawSignal(
            source_id=source_id,
            title=item["title"],
            url=item["url"],
            summary=item["summary"],
            body=item["body"],
            published_at=item["published_at"],
            is_sample=False,
        )
        analysis = analyze_signal(signal, competitors, mode=mode)
        _signal_id, created = store_signal(conn, signal, analysis, collected_at)
        if created:
            stored += 1
    return stored


def run_pipeline(
    db_file: Path | None = None,
    mode: str | None = None,
    extra_signals: list[RawSignal] | None = None,
) -> dict[str, Any]:
    init_db(db_file)
    resolved = resolve_mode(mode)
    run_id = f"run_{uuid.uuid4().hex[:12]}"
    started = utc_now()
    competitors = load_competitors()
    sources, raw_signals = collect_sample_signals()
    if extra_signals:
        raw_signals.extend(extra_signals)

    with session(db_file) as conn:
        conn.execute(
            """
            INSERT INTO pipeline_runs (id, started_at, status, analysis_mode)
            VALUES (?, ?, 'running', ?)
            """,
            (run_id, started, resolved),
        )
        try:
            seed_reference_data(conn, competitors, sources)
            collected_at = utc_now()
            new_count = 0
            for raw in raw_signals:
                analysis = analyze_signal(raw, competitors, mode=resolved)
                _signal_id, created = store_signal(conn, raw, analysis, collected_at)
                if created:
                    new_count += 1

            stored_signals = fetch_all(conn, "SELECT * FROM signals ORDER BY importance DESC, title ASC")
            drafts = build_briefs(stored_signals, competitors, resolved)
            brief_count, alert_count = store_briefs_and_alerts(conn, drafts, utc_now())
            finished = utc_now()
            conn.execute(
                """
                UPDATE pipeline_runs
                SET finished_at = ?, status = 'succeeded', signals_collected = ?,
                    briefs_created = ?, alerts_created = ?, notes = ?
                WHERE id = ?
                """,
                (
                    finished,
                    len(raw_signals),
                    brief_count,
                    alert_count,
                    f"{new_count} new signal(s); sample/synthetic sources used by default.",
                    run_id,
                ),
            )
        except Exception as exc:
            conn.execute(
                """
                UPDATE pipeline_runs
                SET finished_at = ?, status = 'failed', error = ?
                WHERE id = ?
                """,
                (utc_now(), str(exc), run_id),
            )
            raise

        briefs = fetch_all(conn, "SELECT * FROM briefs ORDER BY title ASC")
        alerts = fetch_all(conn, "SELECT * FROM alerts ORDER BY severity DESC, title ASC")
        signals = fetch_all(conn, "SELECT * FROM signals ORDER BY importance DESC, title ASC")
        run = fetch_one(conn, "SELECT * FROM pipeline_runs WHERE id = ?", (run_id,))

    return {
        "run": run,
        "analysis_mode": resolved,
        "n8n": digest_payload(
            run_id=run_id,
            analysis_mode=resolved,
            briefs=briefs,
            alerts=alerts,
            signals=signals,
        ),
    }


def latest_digest(db_file: Path | None = None) -> dict[str, Any]:
    init_db(db_file)
    with session(db_file) as conn:
        run = fetch_one(conn, "SELECT * FROM pipeline_runs ORDER BY started_at DESC LIMIT 1")
        briefs = fetch_all(conn, "SELECT * FROM briefs ORDER BY title ASC")
        alerts = fetch_all(conn, "SELECT * FROM alerts ORDER BY created_at DESC, title ASC")
        signals = fetch_all(conn, "SELECT * FROM signals ORDER BY importance DESC, title ASC")
    run_id = run["id"] if run else "none"
    mode = run["analysis_mode"] if run else resolve_mode()
    return digest_payload(
        run_id=run_id,
        analysis_mode=mode or "offline",
        briefs=briefs,
        alerts=alerts,
        signals=signals,
    )

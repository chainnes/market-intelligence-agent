-- SQLite schema for the Market Intelligence Agent MVP.
-- Applied automatically on startup.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS competitors (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    website TEXT,
    sector TEXT,
    notes TEXT,
    is_sample INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS sources (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    url TEXT,
    is_sample INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS signals (
    id TEXT PRIMARY KEY,
    source_id TEXT,
    competitor_id TEXT,
    title TEXT NOT NULL,
    url TEXT,
    summary TEXT,
    body TEXT,
    published_at TEXT,
    collected_at TEXT NOT NULL,
    content_hash TEXT NOT NULL UNIQUE,
    signal_type TEXT,
    sentiment TEXT,
    importance INTEGER,
    analysis_mode TEXT,
    analysis_json TEXT,
    is_sample INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (source_id) REFERENCES sources(id),
    FOREIGN KEY (competitor_id) REFERENCES competitors(id)
);

CREATE TABLE IF NOT EXISTS briefs (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    competitor_id TEXT,
    period_start TEXT,
    period_end TEXT,
    headline TEXT,
    summary TEXT,
    implications TEXT,
    recommended_actions TEXT,
    signal_ids TEXT,
    analysis_mode TEXT,
    created_at TEXT NOT NULL,
    is_sample INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (competitor_id) REFERENCES competitors(id)
);

CREATE TABLE IF NOT EXISTS alerts (
    id TEXT PRIMARY KEY,
    brief_id TEXT,
    signal_id TEXT,
    severity TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT,
    created_at TEXT NOT NULL,
    is_sample INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (brief_id) REFERENCES briefs(id),
    FOREIGN KEY (signal_id) REFERENCES signals(id)
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    analysis_mode TEXT,
    signals_collected INTEGER DEFAULT 0,
    briefs_created INTEGER DEFAULT 0,
    alerts_created INTEGER DEFAULT 0,
    notes TEXT,
    error TEXT
);

CREATE INDEX IF NOT EXISTS idx_signals_competitor ON signals(competitor_id);
CREATE INDEX IF NOT EXISTS idx_signals_collected ON signals(collected_at);
CREATE INDEX IF NOT EXISTS idx_briefs_created ON briefs(created_at);
CREATE INDEX IF NOT EXISTS idx_alerts_severity ON alerts(severity);

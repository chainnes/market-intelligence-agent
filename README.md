# Market Intelligence Agent

Automated AI market and competitor intelligence agent. It collects signals from sample RSS feeds and web pages, runs an analysis pipeline, stores structured briefs in SQLite, and serves a lightweight dashboard for briefs, competitor signals, and alert digests.

The default path uses **SAMPLE / SYNTHETIC** data and a deterministic offline analyzer, so the MVP runs with zero paid keys and no network access.

## Architecture

```text
 Sample RSS / sample pages / optional live URLs / n8n webhook
                            |
                            v
                   Collectors (RSS, web, sample)
                            |
                            v
              Analysis pipeline
              - offline rules (default, deterministic)
              - Ollama local LLM (optional)
              - OpenAI-compatible API (optional)
                            |
                            v
                 SQLite briefs, signals, alerts
                 Supabase SQL schema ready
                            |
              +-------------+--------------+
              |                            |
              v                            v
     FastAPI JSON endpoints        Static HTML/JS dashboard
              |
              v
        n8n digest payload
```

## Features

- Collectors for RSS, HTML pages, bundled sample feeds, and optional live URLs
- Analysis modes: `offline`, `ollama`, `openai`, `auto`
- Deterministic offline fallback when no model or API key is available
- SQLite storage for competitors, sources, signals, briefs, alerts, and pipeline runs
- Supabase/Postgres migration in `migrations/supabase.sql`
- Dashboard for overview stats, briefs, signals, and alerts
- n8n-compatible digest (`GET /api/n8n/digest`) and inbound webhook (`POST /api/n8n/webhook`)
- Unit tests that run entirely offline

## Local quickstart

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

# Optional: generate briefs from the sample feeds
python3 -m app run --mode offline

# Start the API and dashboard
python3 -m app serve
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The first startup seeds the SQLite database from the sample feeds if no pipeline run exists yet.

Run tests:

```bash
python3 -m pytest
```

## Configuration

Copy `.env.example` and adjust as needed.

| Variable | Default | Purpose |
| --- | --- | --- |
| `MIA_ANALYSIS_MODE` | `offline` | `offline`, `ollama`, `openai`, or `auto` |
| `MIA_DB_PATH` | `data/mia.db` | SQLite file |
| `OPENAI_API_KEY` | empty | Enables OpenAI-compatible analysis |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | Any OpenAI-compatible server |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434/v1` | Local Ollama OpenAI-compatible endpoint |
| `MIA_ALLOW_NETWORK` | `0` | Set to `1` to fetch live RSS/web URLs |
| `MIA_LIVE_RSS_URLS` | empty | Comma-separated live RSS feeds |
| `MIA_LIVE_WEB_URLS` | empty | Comma-separated live pages |

If `openai` or `ollama` is requested but unavailable, the pipeline falls back to offline rules.

## API

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Service health and active analysis mode |
| `GET` | `/api/stats` | Counts and latest pipeline run |
| `GET` | `/api/competitors` | Watchlist |
| `GET` | `/api/signals` | Competitor signals, with optional filters |
| `GET` | `/api/briefs` | Structured briefs |
| `GET` | `/api/briefs/{id}` | Brief detail with supporting signals |
| `GET` | `/api/alerts` | Alert digest items |
| `POST` | `/api/pipeline/run` | Run collection and analysis |
| `GET` | `/api/n8n/digest` | n8n-ready digest payload |
| `POST` | `/api/n8n/webhook` | Ingest an n8n signal payload |

## Dashboard and Cloudflare Pages

The UI in `frontend/` is static HTML, CSS, and vanilla JavaScript. FastAPI serves it locally.

To host the UI on Cloudflare Pages, publish the `frontend/` directory and set `window.MIA_API_BASE` in `frontend/config.js` to the deployed Python API origin. The API already allows cross-origin requests.

## Sample data

Everything under `data/sample/` is labeled **SAMPLE / SYNTHETIC**. Competitor names such as HelioForge Energy, Verdant Circuit, Northwind Microgrids, and Lumen Habitat Co. are fictional demo records.

## Supabase

Local development uses SQLite. When you want hosted Postgres, apply `migrations/supabase.sql` in the Supabase SQL editor. The table names and fields match the SQLite schema, with Postgres types, JSONB, and starter read policies.

## Project layout

```text
app/                 FastAPI app, collectors, analysis, SQLite access
frontend/            Static dashboard
data/sample/         Synthetic RSS feeds, pages, and watchlist
migrations/          SQLite schema and Supabase migration
tests/               Offline unit and API tests
scripts/run_pipeline.py
```

---

## Portfolio summary

**Market Intelligence Agent** is listed on [charlenecordero.com/portfolio](https://charlenecordero.com/portfolio) under **AI & Automation**.

An automated Philippines and ASEAN market research workflow for solar and renewables, built as an Amazon QuickSuite agent on the WRI Global Power Plant Database.

- **Portfolio status:** Prototype
- **Live demo:** None published yet (Case study / demo available upon request)
- **Portfolio tags:** Amazon QuickSuite

## Tech stack

- Amazon QuickSuite

## Usage

1. Run the pipeline on the sample data.
2. Open the dashboard to read the generated briefs.

## Roadmap

- Scheduled research runs
- More public data sources

## License

No license file is included yet. Until one is added, all rights are reserved by the author. Ask before reusing the code or content.

## Author

Charlene Cordero — [charlenecordero.com](https://charlenecordero.com) · [Portfolio](https://charlenecordero.com/portfolio) · GitHub [@chainnes](https://github.com/chainnes)

"""Load clearly labeled sample/synthetic feeds bundled with the MVP."""

from __future__ import annotations

import json
from pathlib import Path

from app.collectors.rss import parse_rss
from app.collectors.web import extract_page_signal, fetch_url
from app.config import SAMPLE_DIR, allow_network, live_rss_urls, live_web_urls
from app.models import Competitor, RawSignal, Source


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_competitors(sample_dir: Path | None = None) -> list[Competitor]:
    payload = _read_json((sample_dir or SAMPLE_DIR) / "competitors.json")
    competitors = []
    for item in payload.get("competitors", []):
        competitors.append(
            Competitor(
                id=item["id"],
                name=item["name"],
                website=item.get("website", ""),
                sector=item.get("sector", ""),
                notes=item.get("notes", ""),
                is_sample=True,
            )
        )
    return competitors


def load_sources(sample_dir: Path | None = None) -> list[Source]:
    payload = _read_json((sample_dir or SAMPLE_DIR) / "sources.json")
    sources = []
    for item in payload.get("sources", []):
        sources.append(
            Source(
                id=item["id"],
                name=item["name"],
                kind=item["kind"],
                url=item.get("url", ""),
                is_sample=True,
            )
        )
    return sources


def collect_sample_signals(sample_dir: Path | None = None) -> tuple[list[Source], list[RawSignal]]:
    base = sample_dir or SAMPLE_DIR
    payload = _read_json(base / "sources.json")
    sources: list[Source] = []
    signals: list[RawSignal] = []

    for item in payload.get("sources", []):
        source = Source(
            id=item["id"],
            name=item["name"],
            kind=item["kind"],
            url=item.get("url", ""),
            is_sample=True,
        )
        sources.append(source)
        path = base / item["path"]
        text = path.read_text(encoding="utf-8")
        if source.kind == "rss":
            signals.extend(parse_rss(text, source.id, is_sample=True))
        elif source.kind == "web":
            signals.append(
                extract_page_signal(text, source.id, url=source.url, is_sample=True)
            )

    if allow_network():
        sources, signals = _collect_live(sources, signals)

    return sources, signals


def _collect_live(
    sources: list[Source], signals: list[RawSignal]
) -> tuple[list[Source], list[RawSignal]]:
    for index, url in enumerate(live_rss_urls(), start=1):
        source = Source(
            id=f"live-rss-{index}",
            name=f"Live RSS {index}",
            kind="rss",
            url=url,
            is_sample=False,
        )
        sources.append(source)
        xml_text = fetch_url(url)
        signals.extend(parse_rss(xml_text, source.id, is_sample=False))

    for index, url in enumerate(live_web_urls(), start=1):
        source = Source(
            id=f"live-web-{index}",
            name=f"Live page {index}",
            kind="web",
            url=url,
            is_sample=False,
        )
        sources.append(source)
        html = fetch_url(url)
        signals.append(extract_page_signal(html, source.id, url=url, is_sample=False))

    return sources, signals

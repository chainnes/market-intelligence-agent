from pathlib import Path

from app.collectors.rss import parse_rss
from app.collectors.sample import collect_sample_signals, load_competitors
from app.collectors.web import extract_page_signal
from app.config import SAMPLE_DIR


def test_parse_sample_rss_feed():
    xml_text = (SAMPLE_DIR / "feeds" / "climate-tech-news.xml").read_text(encoding="utf-8")
    signals = parse_rss(xml_text, "sample-climate-wire", is_sample=True)
    assert len(signals) == 4
    assert all(item.is_sample for item in signals)
    assert all("SAMPLE" in item.title for item in signals)
    assert signals[0].url.startswith("https://example.invalid/")


def test_parse_atom_feed():
    xml_text = """<?xml version="1.0"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <title>SAMPLE Atom headline</title>
        <link href="https://example.invalid/atom-1"/>
        <summary>SAMPLE SYNTHETIC atom entry.</summary>
        <updated>2026-12-20T00:00:00Z</updated>
      </entry>
    </feed>
    """
    signals = parse_rss(xml_text, "atom-source")
    assert len(signals) == 1
    assert signals[0].title == "SAMPLE Atom headline"
    assert signals[0].url == "https://example.invalid/atom-1"


def test_extract_sample_page():
    html = (SAMPLE_DIR / "pages" / "helioforge-pricing.html").read_text(encoding="utf-8")
    signal = extract_page_signal(html, "sample-helioforge-page", url="https://example.invalid/helioforge/pricing")
    assert "HelioForge" in signal.title
    assert "SAMPLE" in signal.body
    assert signal.summary


def test_collect_sample_signals_includes_rss_and_web():
    sources, signals = collect_sample_signals()
    kinds = {source.kind for source in sources}
    assert kinds == {"rss", "web"}
    assert len(signals) >= 10
    assert all(signal.is_sample for signal in signals)


def test_sample_competitors_are_labeled():
    competitors = load_competitors()
    assert len(competitors) == 4
    assert all(item.is_sample for item in competitors)
    assert all("SAMPLE" in item.notes for item in competitors)


def test_sample_files_exist():
    assert (SAMPLE_DIR / "competitors.json").exists()
    assert Path(SAMPLE_DIR / "sources.json").exists()

from app.analysis.offline import analyze_signal_offline, severity_for
from app.collectors.sample import load_competitors
from app.models import RawSignal


def _signal(title: str, summary: str = "") -> RawSignal:
    return RawSignal(
        source_id="test",
        title=title,
        summary=summary or title,
        body=summary or title,
        is_sample=True,
    )


def test_offline_analysis_is_deterministic():
    competitors = load_competitors()
    signal = _signal(
        "SAMPLE: HelioForge Energy cuts residential battery pricing by 12 percent",
        "HelioForge Energy announced a price cut and installer discount tier.",
    )
    first = analyze_signal_offline(signal, competitors)
    second = analyze_signal_offline(signal, competitors)
    assert first.to_dict() == second.to_dict()
    assert first.analysis_mode == "offline"
    assert first.competitor_id == "helioforge"
    assert first.signal_type == "pricing"
    assert 1 <= first.importance <= 100


def test_offline_detects_negative_operations_signal():
    competitors = load_competitors()
    signal = _signal(
        "SAMPLE: Lumen Habitat Co. delays water-reuse module after supplier outage",
        "Shipments delayed after a supplier outage.",
    )
    result = analyze_signal_offline(signal, competitors)
    assert result.competitor_id == "lumen"
    assert result.signal_type == "operations"
    assert result.sentiment == "negative"


def test_severity_thresholds():
    assert severity_for(90, "positive") == "critical"
    assert severity_for(76, "negative") == "critical"
    assert severity_for(72, "neutral") == "high"
    assert severity_for(60, "neutral") == "medium"
    assert severity_for(40, "neutral") == "low"

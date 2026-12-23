from app.analysis.llm import analyze_signal, resolve_mode
from app.collectors.sample import load_competitors
from app.models import RawSignal


def test_resolve_mode_defaults_to_offline_without_keys(monkeypatch):
    monkeypatch.setenv("MIA_ANALYSIS_MODE", "auto")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:9/v1")
    assert resolve_mode("auto") == "offline"
    assert resolve_mode("openai") == "offline"
    assert resolve_mode("offline") == "offline"


def test_analyze_signal_uses_offline_fallback(monkeypatch):
    monkeypatch.setenv("MIA_ANALYSIS_MODE", "openai")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    competitors = load_competitors()
    signal = RawSignal(
        source_id="test",
        title="SAMPLE: Verdant Circuit launches grid-aware carbon ledger for utilities",
        summary="Verdant Circuit released a utility carbon ledger.",
        body="Verdant Circuit released a utility carbon ledger.",
        is_sample=True,
    )
    result = analyze_signal(signal, competitors, mode="openai")
    assert result.analysis_mode == "offline"
    assert result.competitor_id == "verdant"
    assert result.signal_type == "product"

from app.n8n import digest_payload, parse_inbound_webhook


def test_parse_n8n_webhook_shapes():
    single = parse_inbound_webhook(
        {"title": "SAMPLE inbound", "url": "https://example.invalid/n8n", "summary": "From n8n"}
    )
    assert len(single) == 1
    nested = parse_inbound_webhook(
        {"signals": [{"headline": "SAMPLE nested", "link": "https://example.invalid/2"}]}
    )
    assert nested[0]["title"] == "SAMPLE nested"
    empty = parse_inbound_webhook({"foo": "bar"})
    assert empty == []


def test_digest_payload_counts_high_priority():
    payload = digest_payload(
        run_id="run_test",
        analysis_mode="offline",
        briefs=[{"id": "b1"}],
        alerts=[
            {"id": "a1", "severity": "high", "title": "High"},
            {"id": "a2", "severity": "low", "title": "Low"},
        ],
        signals=[{"id": "s1"}, {"id": "s2"}],
    )
    assert payload["source"] == "market-intelligence-agent"
    assert payload["counts"]["high_priority_alerts"] == 1
    assert payload["counts"]["signals"] == 2
    assert "high-priority" in payload["digest"]["headline"]

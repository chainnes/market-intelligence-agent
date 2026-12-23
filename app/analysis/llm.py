"""OpenAI-compatible and Ollama chat client with offline fallback."""

from __future__ import annotations

import json
from typing import Any

import httpx

from app.analysis.offline import analyze_signal_offline
from app.config import (
    analysis_mode,
    ollama_base_url,
    ollama_model,
    openai_api_key,
    openai_base_url,
    openai_model,
)
from app.models import AnalyzedSignal, Competitor, RawSignal

SYSTEM_PROMPT = """You are a market intelligence analyst.
Return ONLY valid JSON with keys:
signal_type, sentiment, importance, competitor_id, competitor_name, keywords, rationale.
signal_type must be one of: pricing, product, hiring, partnership, funding, operations, regulatory, market.
sentiment must be one of: positive, negative, neutral.
importance is an integer from 1 to 100.
keywords is an array of short English strings.
Use only the supplied competitor ids and names. If none match, competitor_id and competitor_name must be null.
Write rationale in English.
"""


def resolve_mode(requested: str | None = None) -> str:
    mode = (requested or analysis_mode()).lower()
    if mode == "offline":
        return "offline"
    if mode == "openai":
        return "openai" if openai_api_key() else "offline"
    if mode == "ollama":
        return "ollama" if ollama_available() else "offline"
    # auto
    if ollama_available():
        return "ollama"
    if openai_api_key():
        return "openai"
    return "offline"


def ollama_available(timeout: float = 0.4) -> bool:
    url = ollama_base_url().replace("/v1", "") + "/api/tags"
    try:
        response = httpx.get(url, timeout=timeout)
        return response.status_code == 200
    except httpx.HTTPError:
        return False


def _chat(base_url: str, model: str, api_key: str, user_prompt: str) -> str:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }
    response = httpx.post(
        f"{base_url}/chat/completions",
        headers=headers,
        json=payload,
        timeout=30.0,
    )
    response.raise_for_status()
    data = response.json()
    return data["choices"][0]["message"]["content"]


def _parse_llm_json(content: str) -> dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.strip()
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("LLM response did not contain JSON")
    return json.loads(text[start : end + 1])


def _from_llm_payload(
    payload: dict[str, Any],
    fallback: AnalyzedSignal,
    mode: str,
    competitors: list[Competitor],
) -> AnalyzedSignal:
    valid_ids = {item.id: item for item in competitors}
    competitor_id = payload.get("competitor_id") or fallback.competitor_id
    if competitor_id not in valid_ids:
        competitor_id = fallback.competitor_id
    competitor_name = valid_ids[competitor_id].name if competitor_id in valid_ids else None
    keywords = payload.get("keywords") or fallback.keywords
    if not isinstance(keywords, list):
        keywords = fallback.keywords
    try:
        importance = int(payload.get("importance", fallback.importance))
    except (TypeError, ValueError):
        importance = fallback.importance
    importance = max(1, min(100, importance))
    signal_type = str(payload.get("signal_type") or fallback.signal_type)
    sentiment = str(payload.get("sentiment") or fallback.sentiment)
    if sentiment not in {"positive", "negative", "neutral"}:
        sentiment = fallback.sentiment
    rationale = str(payload.get("rationale") or fallback.rationale)
    return AnalyzedSignal(
        signal_type=signal_type,
        sentiment=sentiment,
        importance=importance,
        competitor_id=competitor_id,
        competitor_name=competitor_name,
        keywords=[str(item) for item in keywords][:8],
        rationale=rationale,
        analysis_mode=mode,
    )


def analyze_signal(
    signal: RawSignal,
    competitors: list[Competitor],
    mode: str | None = None,
) -> AnalyzedSignal:
    fallback = analyze_signal_offline(signal, competitors)
    resolved = resolve_mode(mode)
    if resolved == "offline":
        return fallback

    catalog = [
        {"id": item.id, "name": item.name, "sector": item.sector} for item in competitors
    ]
    user_prompt = json.dumps(
        {
            "competitors": catalog,
            "signal": {
                "title": signal.title,
                "summary": signal.summary,
                "body": signal.body,
                "url": signal.url,
            },
        },
        ensure_ascii=True,
    )
    try:
        if resolved == "ollama":
            content = _chat(ollama_base_url(), ollama_model(), "ollama", user_prompt)
        else:
            content = _chat(openai_base_url(), openai_model(), openai_api_key(), user_prompt)
        payload = _parse_llm_json(content)
        return _from_llm_payload(payload, fallback, resolved, competitors)
    except (httpx.HTTPError, KeyError, ValueError, json.JSONDecodeError, IndexError):
        fallback.rationale = (
            fallback.rationale + " LLM analysis was unavailable, so offline rules were used."
        )
        fallback.analysis_mode = "offline"
        return fallback

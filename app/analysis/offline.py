"""Deterministic offline analysis used when no LLM is configured."""

from __future__ import annotations

import re
from collections import Counter

from app.models import AnalyzedSignal, Competitor, RawSignal

TOKEN_RE = re.compile(r"[a-z0-9]+")

SIGNAL_TYPES: dict[str, tuple[str, ...]] = {
    "pricing": ("price", "pricing", "discount", "rebate", "subscription", "tier", "cost"),
    "product": ("launch", "launched", "released", "unveil", "beta", "feature", "product"),
    "hiring": ("hiring", "hired", "roles", "technician", "recruit", "jobs", "expansion"),
    "partnership": ("partnership", "partner", "alliance", "cooperative", "collaborat"),
    "funding": ("funding", "raised", "series", "investment", "grant", "award", "contract"),
    "operations": ("outage", "delay", "delayed", "supplier", "incident", "slip", "recall"),
    "regulatory": ("regulation", "policy", "compliance", "standard", "methodology"),
}

POSITIVE = {
    "launch",
    "growth",
    "partnership",
    "award",
    "wins",
    "win",
    "expand",
    "expansion",
    "rebate",
    "open",
    "published",
    "selected",
}
NEGATIVE = {
    "outage",
    "delay",
    "delayed",
    "lawsuit",
    "recall",
    "slip",
    "cut",
    "cuts",
    "pressure",
    "incident",
    "failure",
    "outage",
}

STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "that",
    "this",
    "from",
    "sample",
    "synthetic",
    "fictional",
    "after",
    "into",
    "over",
    "its",
    "was",
    "are",
    "has",
    "have",
    "not",
    "page",
    "data",
    "demo",
}


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def _combined_text(signal: RawSignal) -> str:
    return " ".join(part for part in [signal.title, signal.summary, signal.body] if part)


def match_competitor(text: str, competitors: list[Competitor]) -> Competitor | None:
    lowered = text.lower()
    ranked = sorted(competitors, key=lambda item: len(item.name), reverse=True)
    for competitor in ranked:
        if competitor.name.lower() in lowered:
            return competitor
        token = competitor.id.replace("-", " ")
        if token and token in lowered:
            return competitor
    return None


def classify_type(tokens: list[str]) -> str:
    scores: dict[str, int] = {}
    token_set = set(tokens)
    joined = " ".join(tokens)
    for signal_type, keywords in SIGNAL_TYPES.items():
        score = 0
        for keyword in keywords:
            if keyword in token_set or keyword in joined:
                score += 1
        if score:
            scores[signal_type] = score
    if not scores:
        return "market"
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))[0][0]


def classify_sentiment(tokens: list[str]) -> str:
    token_set = set(tokens)
    pos = len(token_set & POSITIVE)
    neg = len(token_set & NEGATIVE)
    if pos > neg:
        return "positive"
    if neg > pos:
        return "negative"
    return "neutral"


def score_importance(signal_type: str, sentiment: str, competitor: Competitor | None, tokens: list[str]) -> int:
    score = 35
    type_boost = {
        "funding": 25,
        "pricing": 22,
        "operations": 24,
        "product": 18,
        "partnership": 16,
        "hiring": 14,
        "regulatory": 15,
        "market": 8,
    }
    score += type_boost.get(signal_type, 8)
    if competitor:
        score += 12
    if sentiment == "negative":
        score += 8
    if "sample" in tokens:
        score += 0
    unique = len(set(tokens))
    score += min(10, unique // 8)
    return max(1, min(100, score))


def extract_keywords(tokens: list[str], limit: int = 8) -> list[str]:
    counts = Counter(token for token in tokens if token not in STOPWORDS and len(token) > 3)
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [word for word, _count in ranked[:limit]]


def analyze_signal_offline(signal: RawSignal, competitors: list[Competitor]) -> AnalyzedSignal:
    text = _combined_text(signal)
    tokens = tokenize(text)
    competitor = match_competitor(text, competitors)
    signal_type = classify_type(tokens)
    sentiment = classify_sentiment(tokens)
    importance = score_importance(signal_type, sentiment, competitor, tokens)
    keywords = extract_keywords(tokens)
    who = competitor.name if competitor else "the broader market"
    rationale = (
        f"Offline rules classified this {signal_type} signal for {who} "
        f"with {sentiment} sentiment and importance {importance}."
    )
    return AnalyzedSignal(
        signal_type=signal_type,
        sentiment=sentiment,
        importance=importance,
        competitor_id=competitor.id if competitor else None,
        competitor_name=competitor.name if competitor else None,
        keywords=keywords,
        rationale=rationale,
        analysis_mode="offline",
    )


def severity_for(importance: int, sentiment: str) -> str:
    if importance >= 85 or (importance >= 75 and sentiment == "negative"):
        return "critical"
    if importance >= 70:
        return "high"
    if importance >= 55:
        return "medium"
    return "low"

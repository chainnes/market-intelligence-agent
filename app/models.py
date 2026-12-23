"""Shared data structures for collection, analysis, and storage."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Competitor:
    id: str
    name: str
    website: str = ""
    sector: str = ""
    notes: str = ""
    is_sample: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Source:
    id: str
    name: str
    kind: str
    url: str = ""
    is_sample: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RawSignal:
    source_id: str
    title: str
    url: str = ""
    summary: str = ""
    body: str = ""
    published_at: str = ""
    is_sample: bool = True
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class AnalyzedSignal:
    signal_type: str
    sentiment: str
    importance: int
    competitor_id: str | None
    competitor_name: str | None
    keywords: list[str]
    rationale: str
    analysis_mode: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BriefDraft:
    title: str
    competitor_id: str | None
    headline: str
    summary: str
    implications: str
    recommended_actions: str
    signal_ids: list[str]
    analysis_mode: str
    period_start: str = ""
    period_end: str = ""

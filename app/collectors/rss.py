"""RSS and Atom parsing using the Python standard library."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from typing import Iterable

from app.models import RawSignal

ATOM_NS = {"atom": "http://www.w3.org/2005/Atom"}


def _text(node: ET.Element | None) -> str:
    if node is None or node.text is None:
        return ""
    return " ".join(node.text.split())


def _child(item: ET.Element, names: Iterable[str]) -> ET.Element | None:
    for name in names:
        found = item.find(name)
        if found is not None:
            return found
    return None


def _first(*nodes: ET.Element | None) -> ET.Element | None:
    for node in nodes:
        if node is not None:
            return node
    return None


def _normalize_date(value: str) -> str:
    if not value:
        return ""
    try:
        return parsedate_to_datetime(value).isoformat()
    except (TypeError, ValueError, IndexError):
        return value


def parse_rss(xml_text: str, source_id: str, is_sample: bool = True) -> list[RawSignal]:
    """Parse RSS 2.0 or Atom XML into raw signals."""
    root = ET.fromstring(xml_text)
    signals: list[RawSignal] = []

    items = root.findall("./channel/item")
    if items:
        for item in items:
            title = _text(_child(item, ["title"]))
            link = _text(_child(item, ["link"]))
            guid = _text(_child(item, ["guid"]))
            description = _text(_child(item, ["description"]))
            published = _normalize_date(_text(_child(item, ["pubDate"])))
            url = link or guid
            if not title:
                continue
            signals.append(
                RawSignal(
                    source_id=source_id,
                    title=title,
                    url=url,
                    summary=description,
                    body=description,
                    published_at=published,
                    is_sample=is_sample,
                )
            )
        return signals

    entries = root.findall("atom:entry", ATOM_NS) or root.findall("entry")
    for entry in entries:
        title = _text(_first(entry.find("atom:title", ATOM_NS), entry.find("title")))
        summary = _text(
            _first(
                entry.find("atom:summary", ATOM_NS),
                entry.find("summary"),
                entry.find("atom:content", ATOM_NS),
                entry.find("content"),
            )
        )
        link_node = _first(entry.find("atom:link", ATOM_NS), entry.find("link"))
        url = ""
        if link_node is not None:
            url = link_node.attrib.get("href", "") or _text(link_node)
        published = _text(
            _first(
                entry.find("atom:updated", ATOM_NS),
                entry.find("updated"),
                entry.find("atom:published", ATOM_NS),
                entry.find("published"),
            )
        )
        if not title:
            continue
        signals.append(
            RawSignal(
                source_id=source_id,
                title=title,
                url=url,
                summary=summary,
                body=summary,
                published_at=published,
                is_sample=is_sample,
            )
        )
    return signals

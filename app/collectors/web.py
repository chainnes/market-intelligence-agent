"""Lightweight HTML page collection and text extraction."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from urllib.error import URLError
from urllib.request import Request, urlopen

from app.models import RawSignal

USER_AGENT = "MarketIntelligenceAgent/0.1 (local research demo)"


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title_parts: list[str] = []
        self.description = ""
        self.text_parts: list[str] = []
        self._in_title = False
        self._skip = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = {key: value or "" for key, value in attrs}
        if tag in {"script", "style", "noscript"}:
            self._skip = True
        if tag == "title":
            self._in_title = True
        if tag == "meta" and attrs_dict.get("name", "").lower() == "description":
            self.description = attrs_dict.get("content", "").strip()

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"}:
            self._skip = False
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if not text or self._skip:
            return
        if self._in_title:
            self.title_parts.append(text)
        else:
            self.text_parts.append(text)


def extract_page_signal(
    html: str,
    source_id: str,
    url: str = "",
    is_sample: bool = True,
) -> RawSignal:
    parser = _PageParser()
    parser.feed(html)
    title = " ".join(parser.title_parts).strip() or "Untitled page"
    body = " ".join(parser.text_parts)
    body = re.sub(r"\s+", " ", body).strip()
    summary = parser.description or body[:280]
    return RawSignal(
        source_id=source_id,
        title=title,
        url=url,
        summary=summary,
        body=body,
        is_sample=is_sample,
    )


def fetch_url(url: str, timeout: float = 12.0) -> str:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=timeout) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            return response.read().decode(charset, errors="replace")
    except URLError as exc:
        raise RuntimeError(f"Failed to fetch {url}: {exc}") from exc

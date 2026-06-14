"""Pull recent headlines per technology from Google News RSS (free, no key).

Headlines are the raw material the LLM reads to judge near-term momentum that the
annual survey can't see yet (a major release, a layoff wave, a license change, an
AI-framework breakout). We keep only titles + dates — light and robust.
"""
from __future__ import annotations

import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

RSS = "https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"
UA = {"User-Agent": "Mozilla/5.0 (tech-radar news layer)"}


def _query_for(tech: str) -> str:
    # disambiguate short/overloaded names
    extra = {
        "Go": "Go programming language", "R": "R programming language",
        "C": "C programming language", "Rust": "Rust programming language",
        "Swift": "Swift programming language", "Dart": "Dart programming language",
    }
    base = extra.get(tech, tech)
    return urllib.parse.quote_plus(f'{base} when:45d')


def fetch_headlines(tech: str, limit: int = 8) -> list[str]:
    url = RSS.format(q=_query_for(tech))
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=20) as resp:
            xml = resp.read()
    except Exception:  # noqa: BLE001 - network best-effort
        return []
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return []
    titles = []
    for item in root.iter("item"):
        t = item.findtext("title")
        if t:
            titles.append(t.strip())
        if len(titles) >= limit:
            break
    return titles

#!/usr/bin/env python3
"""Free (Rs 0) primary-source news watcher for SurScope.

Detects new drops, teasers, and high-velocity uploads directly from
YouTube channel RSS feeds and iTunes India Store releases — without
copying or scraping any third-party news portals.

Output: data/news.json
"""

from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES_PATH = ROOT / "data" / "watch_sources.json"
NEWS_OUT = ROOT / "data" / "news.json"
USER_AGENT = "Mozilla/5.0 (compatible; SurScopeBot/1.0)"


def fetch_text(url: str, timeout: int = 12) -> str | None:
    """Fetch UTF-8 text from a URL."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError):
        return None


def resolve_youtube_channel_id(handle: str) -> str | None:
    """Resolve a YouTube @handle to its UC... channel ID from the channel page."""
    handle = handle.lstrip("@")
    html = fetch_text(f"https://www.youtube.com/@{handle}")
    if not html:
        return None
    for pat in (r'"channelId":"(UC[\w-]+)"', r'itemprop="identifier"\s+content="(UC[\w-]+)"'):
        m = re.search(pat, html)
        if m:
            return m.group(1)
    return None


def fetch_youtube_rss(entry: dict) -> list[dict]:
    """Read latest uploads from a YouTube channel's free public RSS feed."""
    cid = entry.get("channel_id") or resolve_youtube_channel_id(entry.get("handle", ""))
    if not cid:
        return []
    entry["channel_id"] = cid  # cache back into watch_sources.json

    xml_text = fetch_text(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
    if not xml_text:
        return []

    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "yt": "http://www.youtube.com/xml/schemas/2015",
        "media": "http://search.yahoo.com/mrss/",
    }
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []

    items = []
    for node in root.findall("atom:entry", ns)[:3]:
        vid = node.findtext("yt:videoId", default="", namespaces=ns)
        title = node.findtext("atom:title", default="", namespaces=ns).strip()
        published = node.findtext("atom:published", default="", namespaces=ns)
        link_el = node.find("atom:link", ns)
        url = link_el.attrib.get("href") if link_el is not None else f"https://www.youtube.com/watch?v={vid}"
        stats = node.find("media:group/media:community/media:statistics", ns)
        views = int(stats.attrib.get("views", "0")) if stats is not None else 0

        tag = "YouTube Drop"
        low = title.lower()
        if "teaser" in low or "trailer" in low:
            tag = "Teaser Alert"
        elif views >= 500_000:
            tag = "Trending Upload"

        view_note = f"{views:,} views on YouTube" if views else "Fresh official upload"
        items.append(
            {
                "id": f"yt-{vid}",
                "title": title,
                "summary": f"{entry['name']} ({entry.get('scene', 'Music')}) · {view_note}.",
                "artist": entry["name"],
                "scene": entry.get("scene", "Music"),
                "tag": tag,
                "kind": "video",
                "video_id": vid,
                "source": "YouTube Official",
                "published_at": published,
                "views": views,
                "image": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg" if vid else None,
                "url": url,
                "profile_page": entry.get("page"),
            }
        )
    return items


def fetch_itunes_latest(entry: dict) -> list[dict]:
    """Fetch recent songs for an artist from iTunes India Store."""
    q = urllib.parse.quote(entry["name"])
    raw = fetch_text(f"https://itunes.apple.com/search?term={q}&entity=song&country=IN&limit=5")
    if not raw:
        return []
    try:
        results = json.loads(raw).get("results", [])
    except json.JSONDecodeError:
        return []

    items = []
    for r in results:
        if entry["name"].lower() not in (r.get("artistName") or "").lower():
            continue
        rel = r.get("releaseDate") or ""
        track = r.get("trackName")
        tid = r.get("trackId")
        if not track or not rel:
            continue
        art = (r.get("artworkUrl100") or "").replace("100x100bb", "600x600bb")
        items.append(
            {
                "id": f"it-{tid}",
                "title": f"{track} — {r.get('collectionName') or 'Single'}",
                "summary": f"New audio release by {r.get('artistName') or entry['name']} in {r.get('primaryGenreName') or entry.get('scene', 'Music')}.",
                "artist": entry["name"],
                "scene": entry.get("scene", "Music"),
                "tag": "Release Radar",
                "kind": "release",
                "video_id": None,
                "source": "Apple Music / iTunes",
                "published_at": rel,
                "views": None,
                "image": art,
                "url": r.get("trackViewUrl"),
                "profile_page": entry.get("page"),
            }
        )
    return items


def build_news() -> dict:
    """Collect, deduplicate, and sort primary-source music stories."""
    sources = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    collected: list[dict] = []

    for yt_entry in sources.get("youtube_handles", []):
        collected.extend(fetch_youtube_rss(yt_entry))

    for it_entry in sources.get("itunes_artists", []):
        collected.extend(fetch_itunes_latest(it_entry))

    # Persist resolved YouTube channel IDs so future runs are instant
    SOURCES_PATH.write_text(json.dumps(sources, indent=2, ensure_ascii=False), encoding="utf-8")

    # Deduplicate by id and sort newest first
    by_id = {item["id"]: item for item in collected}
    stories = sorted(by_id.values(), key=lambda x: x.get("published_at") or "", reverse=True)[:18]

    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(stories),
        "stories": stories,
    }


def main() -> int:
    payload = build_news()
    NEWS_OUT.parent.mkdir(parents=True, exist_ok=True)
    NEWS_OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {payload['count']} primary-source stories to {NEWS_OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

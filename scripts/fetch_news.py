#!/usr/bin/env python3
"""Free (Rs 0) music news & primary-source radar for SurScope.

Combines:
  1. Real written music news stories (Google News RSS for Punjabi & Haryanvi music)
  2. Primary-source YouTube official channel uploads & teasers
  3. Apple Music / iTunes India Store latest releases

Output: data/news.json
"""

from __future__ import annotations

import html as html_lib
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import ai_writer  # noqa: E402
SOURCES_PATH = ROOT / "data" / "watch_sources.json"
NEWS_OUT = ROOT / "data" / "news.json"
USER_AGENT = "Mozilla/5.0 (compatible; SurScopeBot/1.0)"

NEWS_QUERIES = [
    ("Punjabi music singer song concert", "Punjabi", "en-IN"),
    ("Haryanvi song singer music", "Haryanvi", "en-IN"),
    ("Masoom Sharma OR Dhanda Nyoliwala OR Sapna Choudhary OR Renuka Panwar", "Haryanvi", "en-IN"),
    ("मासूम शर्मा OR हरियाणवी सिंगर", "Haryanvi", "hi"),
    ("Diljit Dosanjh OR Karan Aujla OR AP Dhillon OR Shubh", "Punjabi", "en-IN"),
    ("Babbu Maan OR Satinder Sartaaj OR Guru Randhawa OR Badshah", "Punjabi", "en-IN"),
]


def fetch_text(url: str, timeout: int = 12) -> str | None:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError):
        return None


def strip_html(text: str) -> str:
    clean = re.sub(r"<[^>]+>", " ", html_lib.unescape(text or ""))
    return re.sub(r"\s+", " ", clean).strip()


def load_known_artists() -> list[dict]:
    """Load artist names, images, and pages from data/artists/*.json and artists.json."""
    known: dict[str, dict] = {}
    artists_dir = ROOT / "data" / "artists"
    if artists_dir.exists():
        for fp in artists_dir.glob("*.json"):
            try:
                d = json.loads(fp.read_text(encoding="utf-8"))
                if d.get("name"):
                    known[d["name"].lower()] = {
                        "name": d["name"],
                        "page": f"{d['slug']}.html",
                        "image": d.get("image"),
                    }
            except (json.JSONDecodeError, KeyError):
                pass
    spot = ROOT / "artists.json"
    if spot.exists():
        try:
            for d in json.loads(spot.read_text(encoding="utf-8")):
                if d.get("n"):
                    known[d["n"].lower()] = {
                        "name": d["n"],
                        "page": d.get("page"),
                        "image": (d.get("imgs") or [None])[0],
                    }
        except json.JSONDecodeError:
            pass
    return list(known.values())


def find_story_image(query: str, used_images: set[str]) -> str | None:
    """Find a unique, story-specific YouTube thumbnail (never reusing bio portraits)."""
    q = urllib.parse.quote(query)
    html = fetch_text(f"https://www.youtube.com/results?search_query={q}")
    if html:
        vids = re.findall(r'"videoId":"([\w-]{11})"', html)
        for vid in vids:
            img_url = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
            if img_url not in used_images:
                used_images.add(img_url)
                return img_url
    return None


def fetch_news_articles(known_artists: list[dict]) -> list[dict]:
    """Fetch music news topics from Google News RSS, then enrich with story-specific images."""
    articles: list[dict] = []
    used_images: set[str] = set()
    for query, scene, hl in NEWS_QUERIES:
        q = urllib.parse.quote(query)
        ceid = "IN:hi" if hl == "hi" else "IN:en"
        xml_text = fetch_text(f"https://news.google.com/rss/search?q={q}&hl={hl}&gl=IN&ceid={ceid}")
        if not xml_text:
            continue
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError:
            continue

        for item in root.findall("./channel/item")[:4]:
            raw_title = (item.findtext("title") or "").strip()
            pub_raw = (item.findtext("pubDate") or "").strip()
            title = raw_title.rsplit(" - ", 1)[0].strip() if " - " in raw_title else raw_title
            desc = strip_html(item.findtext("description") or "")

            iso_pub = ""
            if pub_raw:
                try:
                    iso_pub = parsedate_to_datetime(pub_raw).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                except (TypeError, ValueError):
                    iso_pub = ""

            matched = None
            low_title = f"{title} {desc}".lower()
            for a in known_artists:
                if a["name"].lower() in low_title:
                    matched = a
                    break

            story_img = find_story_image(f"{title} {scene}", used_images)
            slug_id = re.sub(r"[^a-z0-9]+", "-", title.lower())[:40].strip("-")
            articles.append(
                {
                    "id": f"news-{slug_id}",
                    "title": title,
                    "summary": f"SurScope Desk report covering {scene} music.",
                    "article_paragraphs": [],
                    "artist": matched["name"] if matched else f"{scene} Scene",
                    "scene": scene,
                    "tag": "Music News",
                    "kind": "article",
                    "video_id": None,
                    "source": "SurScope Desk",
                    "published_at": iso_pub,
                    "views": None,
                    "image": story_img,
                    "url": None,
                    "profile_page": (matched or {}).get("page"),
                }
            )
    return articles


def resolve_youtube_channel_id(handle: str) -> str | None:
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
    cid = entry.get("channel_id") or resolve_youtube_channel_id(entry.get("handle", ""))
    if not cid:
        return []
    entry["channel_id"] = cid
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
    q = urllib.parse.quote(entry["name"])
    raw = fetch_text(f"https://itunes.apple.com/search?term={q}&entity=song&country=IN&limit=4")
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
    sources = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    known = load_known_artists()
    collected: list[dict] = []

    collected.extend(fetch_news_articles(known))
    for yt_entry in sources.get("youtube_handles", []):
        collected.extend(fetch_youtube_rss(yt_entry))
    for it_entry in sources.get("itunes_artists", []):
        collected.extend(fetch_itunes_latest(it_entry))

    SOURCES_PATH.write_text(json.dumps(sources, indent=2, ensure_ascii=False), encoding="utf-8")

    by_id = {item["id"]: item for item in collected}
    stories = sorted(by_id.values(), key=lambda x: x.get("published_at") or "", reverse=True)[:30]
    articles_only = [s for s in stories if s.get("kind") == "article"]
    ai_writer.rewrite_news_batch(articles_only)

    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(stories),
        "stories": stories,
    }


def main() -> int:
    payload = build_news()
    NEWS_OUT.parent.mkdir(parents=True, exist_ok=True)
    NEWS_OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {payload['count']} stories (news + drops + releases) to {NEWS_OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

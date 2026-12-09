#!/usr/bin/env python3
"""Free (Rs 0) artist research fetcher for SurScope.

Pulls structured artist metadata from zero-cost, no-key public APIs:
  - Wikipedia REST API (bio summary, image, Wikidata QID)
  - Wikidata API (verified DOB -> age, birth name, birthplace)
  - MusicBrainz API (area, life-span, tags)
  - iTunes Search API (top tracks, release dates, high-res artwork)

Usage:
  python scripts/fetch_artist.py "Dhanda Nyoliwala"
  python scripts/fetch_artist.py "Diljit Dosanjh" --lang Punjabi
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "artists"
USER_AGENT = "SurScopeBot/1.0 (https://github.com/nikhildswl/surscope)"


def get_json(url: str, timeout: int = 12) -> dict | list | None:
    """Fetch JSON from URL with a polite User-Agent."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return None


def slugify(name: str) -> str:
    """Convert an artist name into a URL-safe filename slug."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower().strip()).strip("-")


def calc_age(iso_dob: str) -> int | None:
    """Calculate integer age from an ISO date string like '+1998-05-21T00:00:00Z'."""
    m = re.match(r"^[+-]?(\d{4})-(\d{2})-(\d{2})", iso_dob or "")
    if not m:
        return None
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if mo == 0 or d == 0:
        return None
    try:
        born = date(y, mo, d)
    except ValueError:
        return None
    today = date.today()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def fetch_wikipedia_and_wikidata(name: str) -> dict:
    """Query Wikipedia search -> summary -> Wikidata entity for DOB and birthplace."""
    result: dict = {}
    q = urllib.parse.quote(name)
    search = get_json(
        f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={q}&format=json&srlimit=1"
    )
    hits = (search or {}).get("query", {}).get("search", [])
    if not hits:
        return result

    title = hits[0]["title"]
    summary = get_json(
        f"https://en.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title.replace(' ', '_'))}"
    )
    if not summary or summary.get("type") == "disambiguation":
        return result

    # Strict identity guard: reject unrelated Wikipedia articles (e.g. partial word matches)
    norm_name = re.sub(r"[^a-z0-9 ]+", "", name.lower()).strip()
    norm_title = re.sub(r"[^a-z0-9 ]+", "", (summary.get("title") or "").lower()).strip()
    norm_extract = re.sub(r"[^a-z0-9 ]+", "", (summary.get("extract") or "")[:300].lower())
    if norm_name not in norm_title and norm_name not in norm_extract:
        return result

    result["wikipedia_title"] = summary.get("title")
    result["wikipedia_url"] = summary.get("content_urls", {}).get("desktop", {}).get("page")
    result["bio"] = summary.get("extract")
    result["description"] = summary.get("description")
    if summary.get("originalimage", {}).get("source"):
        result["image"] = summary["originalimage"]["source"]

    # Fetch fuller multi-paragraph Wikipedia intro for deeper biography
    ext_doc = get_json(
        f"https://en.wikipedia.org/w/api.php?action=query&prop=extracts&exintro=1&explaintext=1&titles={urllib.parse.quote(title)}&format=json"
    )
    pages = (ext_doc or {}).get("query", {}).get("pages", {})
    for pg in pages.values():
        full_ext = (pg.get("extract") or "").strip()
        if len(full_ext) > len(result.get("bio") or ""):
            result["bio"] = full_ext
            break

    qid = summary.get("wikibase_item")
    if not qid:
        return result
    result["wikidata_id"] = qid

    entity_doc = get_json(f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json")
    entity = (entity_doc or {}).get("entities", {}).get(qid, {})
    claims = entity.get("claims", {})

    def resolve_qid_label(item_qid: str | None) -> str | None:
        if not item_qid:
            return None
        doc = get_json(
            f"https://www.wikidata.org/w/api.php?action=wbgetentities&ids={item_qid}&props=labels&languages=en&format=json"
        )
        return (doc or {}).get("entities", {}).get(item_qid, {}).get("labels", {}).get("en", {}).get("value")

    # P569 = date of birth
    dob_claims = claims.get("P569", [])
    if dob_claims:
        dob_raw = dob_claims[0].get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("time")
        if dob_raw:
            clean_dob = dob_raw.lstrip("+").split("T")[0]
            if not clean_dob.endswith("-00") and "-00-" not in clean_dob:
                result["dob"] = clean_dob
            age = calc_age(dob_raw)
            if age is not None:
                result["age"] = age

    # P1477 = birth name
    bname_claims = claims.get("P1477", [])
    if bname_claims:
        val = bname_claims[0].get("mainsnak", {}).get("datavalue", {}).get("value", {})
        if isinstance(val, dict) and val.get("text"):
            result["real_name"] = val["text"]

    # P19 = place of birth
    pob_claims = claims.get("P19", [])
    if pob_claims:
        pob_qid = pob_claims[0].get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("id")
        label = resolve_qid_label(pob_qid)
        if label:
            result["birthplace"] = label

    # P2031 = work period (start)
    wp_claims = claims.get("P2031", [])
    if wp_claims:
        wp_raw = wp_claims[0].get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("time")
        m_yr = re.match(r"^[+-]?(\d{4})", wp_raw or "")
        if m_yr:
            result["active_since"] = m_yr.group(1)

    # P264 = record label (first 2)
    labels = []
    for cl in claims.get("P264", [])[:2]:
        l_qid = cl.get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("id")
        lbl = resolve_qid_label(l_qid)
        if lbl:
            labels.append(lbl)
    if labels:
        result["labels"] = labels

    return result


def fetch_musicbrainz(name: str) -> dict:
    """Query MusicBrainz for artist area, life-span, and ID."""
    q = urllib.parse.quote(f'artist:"{name}"')
    data = get_json(f"https://musicbrainz.org/ws/2/artist/?query={q}&fmt=json&limit=1")
    artists = (data or {}).get("artists", [])
    if not artists:
        return {}
    a = artists[0]
    out = {
        "musicbrainz_id": a.get("id"),
        "country": a.get("country"),
        "area": (a.get("area") or {}).get("name"),
        "begin_area": (a.get("begin-area") or {}).get("name"),
        "active_from": (a.get("life-span") or {}).get("begin"),
    }
    return {k: v for k, v in out.items() if v}


def fetch_itunes(name: str, limit: int = 12) -> dict:
    """Query iTunes Search API (India store) for top songs and artwork."""
    q = urllib.parse.quote(name)
    data = get_json(f"https://itunes.apple.com/search?term={q}&entity=song&country=IN&limit={limit}")
    results = (data or {}).get("results", [])
    songs = []
    seen = set()
    artwork = None
    for item in results:
        track = item.get("trackName")
        if not track or track.lower() in seen:
            continue
        seen.add(track.lower())
        art = (item.get("artworkUrl100") or "").replace("100x100bb", "600x600bb")
        if not artwork and art:
            artwork = art
        songs.append(
            {
                "title": track,
                "artist": item.get("artistName"),
                "album": item.get("collectionName"),
                "release_date": (item.get("releaseDate") or "")[:10],
                "genre": item.get("primaryGenreName"),
                "artwork": art,
                "apple_music_url": item.get("trackViewUrl"),
            }
        )
    return {"artwork": artwork, "songs": songs}


def research_artist(name: str, lang: str = "Unknown") -> dict:
    """Combine all free sources into one verified SurScope artist profile JSON."""
    wiki = fetch_wikipedia_and_wikidata(name)
    mb = fetch_musicbrainz(name)
    itunes = fetch_itunes(name)

    profile = {
        "name": name,
        "slug": slugify(name),
        "scene": lang,
        "real_name": wiki.get("real_name"),
        "dob": wiki.get("dob"),
        "age": wiki.get("age"),
        "birthplace": wiki.get("birthplace") or mb.get("begin_area") or mb.get("area"),
        "active_since": wiki.get("active_since") or (mb.get("active_from") or "")[:4] or None,
        "labels": wiki.get("labels", []),
        "description": wiki.get("description"),
        "bio": wiki.get("bio"),
        "image": wiki.get("image") or itunes.get("artwork"),
        "top_songs": itunes.get("songs", []),
        "sources": {
            "wikipedia": wiki.get("wikipedia_url"),
            "wikidata_id": wiki.get("wikidata_id"),
            "musicbrainz_id": mb.get("musicbrainz_id"),
        },
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    return profile


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch free artist research for SurScope.")
    parser.add_argument("name", help="Artist name to research")
    parser.add_argument("--lang", default="Haryanvi", help="Scene/language tag (default: Haryanvi)")
    args = parser.parse_args()

    profile = research_artist(args.name, lang=args.lang)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"{profile['slug']}.json"
    out_path.write_text(json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {out_path}")
    print(json.dumps({k: profile[k] for k in ("name", "real_name", "age", "birthplace", "description") if profile.get(k)}, indent=2, ensure_ascii=False))
    print(f"Tracks found: {len(profile['top_songs'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

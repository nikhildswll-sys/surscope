#!/usr/bin/env python3
"""Automated Haryanvi & Punjabi artist discovery for SurScope.

Scans iTunes India Store for new/trending Haryanvi and Punjabi artists
not yet in the directory, fetches full research (Wikipedia, Wikidata,
MusicBrainz, iTunes), generates full profile pages with #money Revenue
Models, and updates artists.html, index.html, and watch_sources.json.
"""

from __future__ import annotations

import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import add_revenue_models  # noqa: E402
import build_punjabi_artists as builder  # noqa: E402
import fetch_artist  # noqa: E402

MAX_NEW_PER_RUN = 4
USER_AGENT = "SurScopeBot/1.0"
SKIP_NAMES = {
    "various artists", "soundtrack", "t-series", "sonotek", "zee music", "unknown",
    "thought", "haryanvi song", "punjabi song", "haryanvi", "punjabi", "dj", "remix",
}


def discover_candidates(scene: str) -> list[str]:
    q = urllib.parse.quote(f"{scene} song")
    url = f"https://itunes.apple.com/search?term={q}&entity=song&country=IN&limit=40"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            results = json.loads(resp.read().decode("utf-8")).get("results", [])
    except Exception:
        return []

    results.sort(key=lambda r: r.get("releaseDate") or "", reverse=True)
    names: list[str] = []
    seen: set[str] = set()
    for r in results:
        raw = r.get("artistName") or ""
        for part in re.split(r"\s*(?:,|&|feat\.|ft\.|x)\s*", raw, flags=re.I):
            clean = part.strip()
            low = clean.lower()
            if (
                len(clean) < 4
                or len(clean) > 34
                or low in SKIP_NAMES
                or low in seen
                or re.search(r"records|music|films|entertainment|official|song|hits|remix|status|lofi|mashup|lyrics|playlist|channel", low)
            ):
                continue
            seen.add(low)
            names.append(clean)
    return names


def update_site_counts(artists_html: str) -> None:
    haryanvi_n = len(re.findall(r'data-lang="Haryanvi"', artists_html))
    punjabi_n = len(re.findall(r'data-lang="Punjabi"', artists_html))
    total_n = len(re.findall(r'class=portrait[^>]*data-lang=', artists_html))

    # Update artists.html header count
    artists_html = re.sub(
        r"\d+ Haryanvi · \d+ Punjabi",
        f"{haryanvi_n} Haryanvi · {punjabi_n} Punjabi",
        artists_html,
    )
    (ROOT / "artists.html").write_text(artists_html, encoding="utf-8")

    # Update index.html counts & stats bar
    index_path = ROOT / "index.html"
    idx_html = index_path.read_text(encoding="utf-8")
    idx_html = re.sub(
        r'(href="artists\.html\?lang=Haryanvi"><b>View all )\d+( →</b></a>)',
        rf"\g<1>{haryanvi_n}\g<2>",
        idx_html,
    )
    idx_html = re.sub(
        r'(href="artists\.html\?lang=Punjabi"><b>View all )\d+( →</b></a>)',
        rf"\g<1>{punjabi_n}\g<2>",
        idx_html,
    )
    idx_html = re.sub(
        r'(<h2>)\d+( artists\. Two music scenes\.</h2>)',
        rf"\g<1>{total_n}\g<2>",
        idx_html,
    )
    idx_html = re.sub(
        r'(<small>INDUSTRY 01</small><strong>)\d+(</strong>)',
        rf"\g<1>{haryanvi_n}\g<2>",
        idx_html,
    )
    idx_html = re.sub(
        r'(<small>INDUSTRY 02</small><strong>)\d+(</strong>)',
        rf"\g<1>{punjabi_n}\g<2>",
        idx_html,
    )
    index_path.write_text(idx_html, encoding="utf-8")


def main() -> int:
    artists_path = ROOT / "artists.html"
    artists_html = artists_path.read_text(encoding="utf-8")
    sources_path = ROOT / "data" / "watch_sources.json"
    sources = json.loads(sources_path.read_text(encoding="utf-8"))
    watched_names = {x["name"].lower() for x in sources.get("itunes_artists", [])}

    added_cards: list[str] = []
    idx_counter = 0

    for scene in ("Haryanvi", "Punjabi"):
        if len(added_cards) >= MAX_NEW_PER_RUN:
            break
        for name in discover_candidates(scene):
            if len(added_cards) >= MAX_NEW_PER_RUN:
                break
            slug = fetch_artist.slugify(name)
            if (
                not slug
                or (ROOT / f"{slug}.html").exists()
                or f'href="{slug}.html"' in artists_html
                or f">{name.lower()}<" in artists_html.lower()
            ):
                continue

            profile = fetch_artist.research_artist(name, lang=scene)
            if not profile.get("top_songs") and not profile.get("bio"):
                continue

            (ROOT / "data" / "artists").mkdir(parents=True, exist_ok=True)
            (ROOT / "data" / "artists" / f"{slug}.json").write_text(
                json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            page_html = builder.render_profile_html(profile, "Vocals", "Singer", idx_counter)
            page_html = page_html.replace("PUNJABI &nbsp; / &nbsp; ARTIST PROFILE", f"{scene.upper()} &nbsp; / &nbsp; ARTIST PROFILE")
            page_html = page_html.replace("<dd>Punjabi</dd>", f"<dd>{scene}</dd>")
            page_path = ROOT / f"{slug}.html"
            page_path.write_text(page_html, encoding="utf-8")
            add_revenue_models.patch_file(page_path)

            card = builder.render_directory_card(profile, "Vocals", "Singer")
            card = card.replace('data-lang="Punjabi"', f'data-lang="{scene}"')
            added_cards.append(card)
            idx_counter += 1

            if name.lower() not in watched_names:
                sources.setdefault("itunes_artists", []).append(
                    {"name": name, "scene": scene, "page": f"{slug}.html"}
                )
                watched_names.add(name.lower())

            print(f"Discovered & added [{scene}]: {name} -> {slug}.html")

    if added_cards:
        marker = "</div><div class=paging>"
        if marker in artists_html:
            artists_html = artists_html.replace(marker, "".join(added_cards) + marker, 1)
        update_site_counts(artists_html)
        sources_path.write_text(json.dumps(sources, indent=2, ensure_ascii=False), encoding="utf-8")
    else:
        print("No new artists discovered this cycle.")

    return 0


if __name__ == "__main__":
    sys.exit(main())

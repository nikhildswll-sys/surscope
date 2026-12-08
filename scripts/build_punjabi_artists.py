#!/usr/bin/env python3
"""Batch-fetch and generate SurScope profile pages for Punjabi artists.

Uses scripts/fetch_artist.py (Wikipedia, Wikidata, MusicBrainz, iTunes)
to pull real details for 45+ Punjabi artists, writes <slug>.html pages,
and registers them into artists.html and index.html.
"""

from __future__ import annotations

import html
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import fetch_artist  # noqa: E402

PUNJABI_ROSTER = [
    ("Babbu Maan", "Vocals", "Singer · Lyricist · Composer"),
    ("Gurdas Maan", "Vocals", "Singer · Songwriter · Actor"),
    ("Satinder Sartaaj", "Vocals", "Singer · Poet · Actor"),
    ("Bohemia", "Hip-hop", "Rapper · Producer"),
    ("Yo Yo Honey Singh", "Hip-hop", "Rapper · Music producer"),
    ("Badshah", "Hip-hop", "Rapper · Singer · Producer"),
    ("Harrdy Sandhu", "Vocals", "Singer · Actor"),
    ("Jassie Gill", "Vocals", "Singer · Actor"),
    ("B Praak", "Vocals", "Singer · Composer"),
    ("Jaani", "Writers", "Lyricist · Composer"),
    ("Garry Sandhu", "Vocals", "Singer · Lyricist"),
    ("Parmish Verma", "Vocals", "Singer · Director · Actor"),
    ("Mankirt Aulakh", "Vocals", "Singer · Actor"),
    ("Sharry Mann", "Vocals", "Singer · Lyricist"),
    ("Amrinder Gill", "Vocals", "Singer · Actor"),
    ("Ranjit Bawa", "Vocals", "Singer · Actor"),
    ("Kulwinder Billa", "Vocals", "Singer · Actor"),
    ("Tarsem Jassar", "Writers", "Singer · Lyricist · Actor"),
    ("Prabh Gill", "Vocals", "Singer"),
    ("Jazzy B", "Vocals", "Singer · Performer"),
    ("Sukhbir", "Vocals", "Singer · Composer"),
    ("Daler Mehndi", "Vocals", "Singer · Songwriter"),
    ("Mika Singh", "Vocals", "Singer · Composer"),
    ("Neha Kakkar", "Vocals", "Playback singer"),
    ("Sunanda Sharma", "Vocals", "Singer · Actress"),
    ("Miss Pooja", "Vocals", "Singer · Performer"),
    ("Kaur B", "Vocals", "Singer"),
    ("Afsana Khan", "Vocals", "Singer · Playback vocalist"),
    ("Gurlez Akhtar", "Vocals", "Singer"),
    ("Harnoor", "Vocals", "Singer · Songwriter"),
    ("Talwiinder", "Hip-hop", "Singer · Songwriter · Producer"),
    ("Arjan Dhillon", "Writers", "Singer · Lyricist"),
    ("Prem Dhillon", "Vocals", "Singer · Lyricist"),
    ("Navaan Sandhu", "Vocals", "Singer · Lyricist"),
    ("Jordan Sandhu", "Vocals", "Singer · Actor"),
    ("Ninja", "Vocals", "Singer · Actor"),
    ("Singga", "Vocals", "Singer · Lyricist"),
    ("R Nait", "Writers", "Singer · Lyricist"),
    ("Gurnam Bhullar", "Vocals", "Singer · Actor"),
    ("Akhil", "Vocals", "Singer"),
    ("Millind Gaba", "Vocals", "Singer · Producer"),
    ("Jass Manak", "Vocals", "Singer · Lyricist"),
    ("Maninder Buttar", "Vocals", "Singer · Lyricist"),
    ("Hardy Sandhu", "Vocals", "Singer"),
    ("Kaka", "Writers", "Singer · Lyricist · Composer"),
    ("Happy Raikoti", "Writers", "Lyricist · Singer"),
    ("Intense", "Production", "Music producer"),
    ("Tru-Skool", "Production", "Music producer · DJ"),
    ("Ikky", "Production", "Music producer"),
    ("Sukhe", "Production", "Singer · Music producer"),
]

TONES = ["#3a2724", "#243b34", "#2d2a44", "#40311f", "#1f3440", "#3d2433"]


def initials(name: str) -> str:
    parts = [p[0].upper() for p in re.split(r"\s+", name.strip()) if p]
    return "".join(parts[:3]) or "P"


def fmt_dob(iso_dob: str | None) -> str:
    if not iso_dob:
        return "Reported in bio"
    try:
        dt = datetime.strptime(iso_dob, "%Y-%m-%d")
        return f"{dt.day} {dt.strftime('%b %Y')}"
    except ValueError:
        return iso_dob


def esc(val: str | None) -> str:
    return html.escape(val or "", quote=True)


def render_profile_html(p: dict, cat: str, roles: str, idx: int) -> str:
    name = p["name"]
    slug = p["slug"]
    parts = name.split(" ", 1)
    h1_html = f"{esc(parts[0])}<br>{esc(parts[1])}" if len(parts) == 2 else esc(name)
    tone = TONES[idx % len(TONES)]
    img1 = p.get("image") or (p["top_songs"][0]["artwork"] if p.get("top_songs") else "")
    img2 = (p["top_songs"][0]["artwork"] if p.get("top_songs") else "") or img1

    real_name = p.get("real_name") or name
    age = str(p["age"]) if p.get("age") else "Reported"
    dob = fmt_dob(p.get("dob"))
    roots = p.get("birthplace") or "Punjab"
    active_since = p.get("active_since")
    labels_str = ", ".join(p.get("labels") or []) or "Independent / Punjabi labels"
    songs = p.get("top_songs") or []

    raw_bio = (p.get("bio") or "").strip()
    if raw_bio:
        paras = [para.strip() for para in re.split(r"\n+", raw_bio) if para.strip()][:4]
        bio_paragraphs = "".join(f"<p>{esc(para)}</p>" for para in paras)
    else:
        top_names = ", ".join(s["title"] for s in songs[:3])
        bio_paragraphs = (
            f"<p>{esc(name)} is a prominent figure in the Punjabi music scene, active as a {esc(roles.lower())}."
            f"{' Their catalogue includes tracks such as ' + esc(top_names) + '.' if top_names else ''}</p>"
        )
    if songs:
        earliest = min((s.get("release_date") or "9999")[:4] for s in songs if s.get("release_date"))
        latest = max((s.get("release_date") or "0000")[:4] for s in songs if s.get("release_date"))
        if earliest != "9999" and latest != "0000":
            bio_paragraphs += (
                f"<h2>Catalogue &amp; releases</h2>"
                f"<p>Tracked streaming releases span from {esc(earliest)} to {esc(latest)}, "
                f"covering {len(songs)} featured singles and album tracks across Indian music stores.</p>"
            )

    featured_track = songs[0]["title"] if songs else "Catalogue releases"
    featured_album = (songs[0].get("album") or "Single") if songs else "Single"
    featured_genre = (songs[0].get("genre") or "Punjabi") if songs else "Punjabi"
    latest_date = songs[0].get("release_date") if songs else "Ongoing"

    picks_html = ""
    for i, s in enumerate(songs[:5], start=1):
        album = s.get("album") or "Single"
        rdate = s.get("release_date") or ""
        link = s.get("apple_music_url") or ""
        link_html = f' <a href="{esc(link)}" target="_blank" rel="noopener noreferrer" style="color:var(--lime)">Listen ↗</a>' if link else ""
        picks_html += (
            f'<div class=pick><em>{i:02d}</em><div><h3>{esc(s["title"])}</h3>'
            f'<p>{esc(album)}{" · " + esc(rdate) if rdate else ""}{link_html}</p></div></div>'
        )
    if not picks_html:
        picks_html = '<div class=pick><em>01</em><div><h3>Catalogue</h3><p>Streaming releases across Apple Music and YouTube.</p></div></div>'

    # Career milestones from verified dates & discography
    milestones: list[tuple[str, str]] = []
    if active_since:
        milestones.append((active_since, f"Active in Punjabi music ({roles})"))
    dated_songs = sorted([s for s in songs if s.get("release_date")], key=lambda x: x["release_date"])
    if dated_songs:
        first_s = dated_songs[0]
        milestones.append((first_s["release_date"][:4], f"Tracked release: {first_s['title']} ({first_s.get('album') or 'Single'})"))
        if len(dated_songs) > 2:
            mid_s = dated_songs[len(dated_songs) // 2]
            if mid_s["release_date"][:4] != first_s["release_date"][:4]:
                milestones.append((mid_s["release_date"][:4], f"Release: {mid_s['title']}"))
        last_s = dated_songs[-1]
        if last_s["release_date"][:4] != first_s["release_date"][:4]:
            milestones.append((last_s["release_date"][:4], f"Recent release: {last_s['title']}"))
    if not milestones:
        milestones.append(("Active", f"Releases in Punjabi {cat.lower()}"))
    timeline_html = "".join(f"<div><b>{esc(yr)}</b><p>{esc(txt)}</p></div>" for yr, txt in milestones[:5])

    faq_html = (
        f'<section class=box id=faq><h2>Questions fans ask</h2>'
        f'<details class=song><summary>What is {esc(name)}\'s real name and origin?</summary>'
        f'<p>{esc(real_name)} is associated with {esc(roots)} in the Punjabi music scene.</p></details>'
        f'<details class=song><summary>What are {esc(name)}\'s popular tracks?</summary>'
        f'<p>{esc(", ".join(s["title"] for s in songs[:4]) if songs else "Featured catalogue releases on streaming platforms.")}</p></details>'
        f'<details class=song><summary>Which labels or scenes are linked?</summary>'
        f'<p>Category: {esc(cat)} · {esc(labels_str)}.</p></details>'
        f'</section>'
    )

    wiki_url = (p.get("sources") or {}).get("wikipedia")
    mb_id = (p.get("sources") or {}).get("musicbrainz_id")
    src_bits = []
    if wiki_url:
        src_bits.append("en.wikipedia.org")
    if (p.get("sources") or {}).get("wikidata_id"):
        src_bits.append("wikidata.org")
    if mb_id:
        src_bits.append("musicbrainz.org")
    if songs:
        src_bits.append("itunes.apple.com")
    sources_line = " · ".join(src_bits) or "Public music catalogues"

    photos_html = ""
    if img1:
        photos_html = (
            f'<section id=photos><h2>In pictures</h2><div class=pair>'
            f'<figure><img loading=lazy referrerpolicy="no-referrer" src="{esc(img1)}" alt="{esc(name)}" '
            f'onerror="this.hidden=true"><figcaption>Artist portrait · {esc(name)}</figcaption></figure>'
            f'<figure><img loading=lazy referrerpolicy="no-referrer" src="{esc(img2)}" alt="{esc(featured_track)}" '
            f'onerror="this.hidden=true"><figcaption>Featured release artwork · {esc(featured_track)}</figcaption></figure>'
            f'</div></section>'
        )

    return (
        f'<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">'
        f'<title>{esc(name)} · SurScope</title><link rel=icon type="image/svg+xml" href="favicon.svg"><link rel=stylesheet href="base.css"><link rel=stylesheet href="library.css">'
        f'<header id=top><a href="./" class=logo><svg viewBox="0 0 64 64" fill="none" aria-hidden="true"><rect width="64" height="64" rx="16" fill="#141815"/><circle cx="32" cy="32" r="21" stroke="#c1fa34" stroke-opacity=".3" stroke-width="2"/><rect x="17" y="26" width="5" height="12" rx="2.5" fill="#c1fa34"/><rect x="25" y="18" width="5" height="28" rx="2.5" fill="#c1fa34"/><rect x="33" y="22" width="5" height="20" rx="2.5" fill="#fafafa"/><rect x="41" y="14" width="5" height="36" rx="2.5" fill="#c1fa34"/></svg><span>SurScope</span></a>'
        f'<div class=line><a href="./">Discover</a><a href="artists.html">Artists</a><a href="research.html">Research</a><a href="news.html">News</a></div>'
        f'<a class=searchlink href="artists.html#filter">⌕ &nbsp; Search artists</a></header>'
        f'<main class=hero><article style="--tone:{tone}">'
        f'<img referrerpolicy="no-referrer" src="{esc(img1)}" alt="{esc(name)}" '
        f'onerror="if(!this.dataset.retry){{this.dataset.retry=1;this.src=\'{esc(img2)}\'}}else{{this.hidden=true}}">'
        f'<small>PUNJABI &nbsp; / &nbsp; ARTIST PROFILE</small><h1>{h1_html}</h1>'
        f'<p>{esc(roles)}</p><a class=cta href="#life">Read biography ↓</a></article></main>'
        f'<section class="identity personal" id=identity><dl class=facts>'
        f'<div><dt>Full name</dt><dd>{esc(real_name)}</dd></div>'
        f'<div><dt>Age</dt><dd>{esc(age)}</dd></div>'
        f'<div><dt>Birthday</dt><dd>{esc(dob)}</dd></div>'
        f'<div><dt>Roots</dt><dd>{esc(roots)}</dd></div>'
        f'</dl></section>'
        f'<nav class=tabs><a href="#life">Biography</a><a href="#credits">Credits</a><a href="#facts">Quick facts</a>'
        f'<a href="#timeline">Timeline</a><a href="#guide">Music</a><a href="#photos">Photos</a><a href="#faq">FAQ</a><a href="#notes">Sources</a></nav>'
        f'<div class=columns><section id=life class="box life"><small>BIOGRAPHY</small>'
        f'<h2>{esc(p.get("description") or name)}</h2>{bio_paragraphs}</section>'
        f'<section class=box id=facts><small>ARTIST FILE</small><h2>At a glance</h2><dl class=facts>'
        f'<div><dt>Known as</dt><dd>{esc(name)}</dd></div>'
        f'<div><dt>Music scene</dt><dd>Punjabi</dd></div>'
        f'<div><dt>Roles</dt><dd>{esc(roles)}</dd></div>'
        f'<div><dt>Category</dt><dd>{esc(cat)}</dd></div>'
        f'<div><dt>Labels</dt><dd>{esc(labels_str)}</dd></div>'
        f'<div><dt>Featured track</dt><dd>{esc(featured_track)}</dd></div>'
        f'<div><dt>Latest release</dt><dd>{esc(latest_date)}</dd></div>'
        f'</dl></section></div>'
        f'<section id=credits class="box evidence"><small>RELEASE CREDITS &nbsp; / &nbsp; {esc(featured_genre.upper())}</small>'
        f'<h2>{esc(featured_track)}</h2><dl class=facts>'
        f'<div><dt>Credited artist</dt><dd>{esc(name)}</dd></div>'
        f'<div><dt>Album / Release</dt><dd>{esc(featured_album)}</dd></div></dl>'
        f'<p>Release date: {esc(latest_date)} · Genre: {esc(featured_genre)}.</p></section>'
        f'<section id=timeline class="box chronology"><small>CAREER</small><h2>Milestones</h2>{timeline_html}</section>'
        f'<section id=guide class=box><small>LISTENING GUIDE</small><h2>Where to start</h2>{picks_html}</section>'
        f'{photos_html}{faq_html}'
        f'<section id=notes class="box notes"><h2>Research notes</h2>'
        f'<p>Automated profile built from verified public sources: {esc(sources_line)}.</p></section>'
        f'<section><div class=line><h2>More in Punjabi</h2><a href="artists.html?lang=Punjabi"><b>View all →</b></a></div>'
        f'<div class=tiles>'
        f'<a class=portrait href="diljit-dosanjh.html"><div class=frame><strong>DD</strong></div><h3>Diljit Dosanjh</h3><span>Singer · Actor</span></a>'
        f'<a class=portrait href="karan-aujla.html"><div class=frame><strong>KA</strong></div><h3>Karan Aujla</h3><span>Singer · Rapper · Lyricist</span></a>'
        f'<a class=portrait href="sidhu-moose-wala.html"><div class=frame><strong>SMW</strong></div><h3>Sidhu Moose Wala</h3><span>Singer · Rapper · Lyricist</span></a>'
        f'<a class=portrait href="ap-dhillon.html"><div class=frame><strong>AD</strong></div><h3>AP Dhillon</h3><span>Singer · Producer</span></a>'
        f'</div></section>'
        f'<footer class=end><a href="./">SurScope</a> • Independent music profiles <a href="terms.html">Terms of Use</a> <a href="privacy.html">Privacy Policy</a> <a href="#top">Back to top ↑</a></footer>'
        f'<script src="profile.js"></script></html>'
    )


def render_directory_card(p: dict, cat: str, roles: str) -> str:
    name = p["name"]
    slug = p["slug"]
    img1 = p.get("image") or (p["top_songs"][0]["artwork"] if p.get("top_songs") else "")
    img2 = (p["top_songs"][0]["artwork"] if p.get("top_songs") else "") or img1
    songs = p.get("top_songs") or []
    song_names = " ".join(s["title"] for s in songs[:3])
    search_blob = f"{name} {p.get('real_name') or ''} {p.get('birthplace') or ''} {song_names} {roles}".lower()
    age_part = f"Age {p['age']}" if p.get("age") else "Punjabi"
    place_part = p.get("birthplace") or (songs[0]["title"] if songs else "Punjab")
    kind = "Biography" if p.get("bio") else "Release credits"

    return (
        f'<a class=portrait data-kind="{kind}" data-cat="{esc(cat)}" href="{esc(slug)}.html" '
        f'data-lang="Punjabi" data-search="{esc(search_blob)}">'
        f'<div class=frame><strong>{esc(initials(name))}</strong>'
        f'<img loading=lazy referrerpolicy="no-referrer" src="{esc(img1)}" alt="{esc(name)}" '
        f'onerror="if(!this.dataset.retry){{this.dataset.retry=1;this.src=\'{esc(img2)}\'}}else{{this.hidden=true}}"></div>'
        f'<h3>{esc(name)}</h3><div class=summaryline>{esc(age_part)} · {esc(place_part)}</div>'
        f'<span>{esc(roles)}</span><div class=tagline>{kind}</div></a>'
    )


def process_one(item: tuple[int, tuple[str, str, str]], rebuild: bool = False) -> tuple[str, str, str] | None:
    idx, (name, cat, roles) = item
    slug = fetch_artist.slugify(name)
    page_path = ROOT / f"{slug}.html"
    if page_path.exists() and not rebuild:
        return None
    profile = fetch_artist.research_artist(name, lang="Punjabi")
    (ROOT / "data" / "artists").mkdir(parents=True, exist_ok=True)
    (ROOT / "data" / "artists" / f"{slug}.json").write_text(
        json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    page_path.write_text(render_profile_html(profile, cat, roles, idx), encoding="utf-8")
    card_html = render_directory_card(profile, cat, roles)
    return slug, name, card_html


def main() -> int:
    rebuild = "--rebuild" in sys.argv
    seen_slugs = {"hardy-sandhu"}
    todo = []
    for idx, entry in enumerate(PUNJABI_ROSTER):
        slug = fetch_artist.slugify(entry[0])
        if slug in seen_slugs or ((ROOT / f"{slug}.html").exists() and not rebuild):
            continue
        seen_slugs.add(slug)
        todo.append((idx, entry))

    new_cards: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(process_one, item, rebuild) for item in todo]
        for fut in as_completed(futures):
            res = fut.result()
            if res:
                slug, name, card = res
                new_cards[slug] = card
                print(f"Generated {slug}.html ({name})")

    if not new_cards:
        print("No Punjabi artists updated.")
        return 0

    artists_path = ROOT / "artists.html"
    artists_html = artists_path.read_text(encoding="utf-8")
    # Remove any old cards for slugs we just rebuilt, then re-insert cleanly
    for slug in new_cards:
        artists_html = re.sub(
            rf'<a class=portrait[^>]*href="{re.escape(slug)}\.html"[^>]*>.*?</a>',
            "",
            artists_html,
            flags=re.DOTALL,
        )
    marker = '</div><div class=paging>'
    if marker not in artists_html:
        raise RuntimeError("Could not find #results end marker in artists.html")
    artists_html = artists_html.replace(marker, "".join(new_cards.values()) + marker, 1)
    artists_path.write_text(artists_html, encoding="utf-8")

    # Update Punjabi count and total count in index.html
    punjabi_count = len(re.findall(r'data-lang="Punjabi"', artists_html))
    total_count = len(re.findall(r'class=portrait[^>]*data-lang=', artists_html))
    index_path = ROOT / "index.html"
    index_html = index_path.read_text(encoding="utf-8")
    index_html = re.sub(
        r'(href="artists\.html\?lang=Punjabi"><b>View all )\d+( →</b></a>)',
        rf"\g<1>{punjabi_count}\g<2>",
        index_html,
    )
    index_html = re.sub(
        r'(<h2>)\d+( artists\. Two music scenes\.</h2>)',
        rf"\g<1>{total_count}\g<2>",
        index_html,
    )
    index_path.write_text(index_html, encoding="utf-8")

    print(f"Added {len(new_cards)} Punjabi artists. Punjabi total: {punjabi_count}, Overall total: {total_count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

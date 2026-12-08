#!/usr/bin/env python3
"""Ensure every SurScope artist profile page has an interactive #money Revenue Model section."""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_FILES = {"index.html", "artists.html", "research.html", "news.html", "story.html"}


def build_money_section(artist_name: str, track: str, views: int, exact: bool) -> str:
    low_lakh = (20 * views / 1000) / 100_000
    high_lakh = (45 * views / 1000) / 100_000
    mid_lakh = (30 * views / 1000) / 100_000
    fmt_range = f"₹{low_lakh:.2f} lakh – ₹{high_lakh:.2f} lakh"
    fmt_mid = f"₹{mid_lakh:.2f} lakh"
    note = (
        f"{views:,} tracked views · {artist_name}"
        if exact
        else f"Illustrative {views:,}-view benchmark · {artist_name}"
    )

    return (
        f'<section id=money class="box estimate"><small>REVENUE MODEL &nbsp; / &nbsp; YOUTUBE ESTIMATE</small>'
        f'<h2>{html.escape(track)}</h2><p>{html.escape(note)}</p>'
        f'<div class=grid><div><small>ILLUSTRATIVE GROSS AD REVENUE</small>'
        f'<h2>{fmt_range}</h2>'
        f'<p>This scenario applies ₹20–45 per 1,000 views to one upload. Actual ad rates, monetised views, and label/artist splits are private.</p></div>'
        f'<div class=box><label for=rate>Assumed rate per 1,000 views · ₹<b id=price>30</b></label>'
        f'<input type=range min=0 max=150 value=30 id=rate data-views="{views}">'
        f'<output id=rev>{fmt_mid}</output>'
        f'<p>Channel or rights-holder scenario only. The performer’s personal share and net worth are unknown.</p></div></div></section>'
    )


def patch_file(fp: Path) -> bool:
    content = fp.read_text(encoding="utf-8")
    if "id=money" in content or 'id="money"' in content:
        return False

    m_title = re.search(r"<title>(.*?)\s*·\s*SurScope</title>", content)
    artist = html.unescape(m_title.group(1)).strip() if m_title else fp.stem.replace("-", " ").title()

    m_track = re.search(r"<dt>Featured track</dt><dd>(.*?)</dd>", content)
    track = html.unescape(m_track.group(1)).strip() if m_track else "Featured Release"

    # Try extracting recorded views if present on page, else use 5,000,000 benchmark
    m_views = re.search(r"([\d,]{6,})\s+(?:recorded\s+)?views", content, re.I)
    if m_views:
        views = max(100_000, int(m_views.group(1).replace(",", "")))
        exact = True
    else:
        views = 5_000_000
        exact = False

    section = build_money_section(artist, track, views, exact)

    # Add tab link if .tabs exists
    if "class=tabs>" in content and "#money" not in content:
        content = content.replace('<a href="#faq">FAQ</a>', '<a href="#money">Revenue model</a><a href="#faq">FAQ</a>', 1)
        if "#money" not in content:
            content = content.replace('<a href="#notes">Sources</a>', '<a href="#money">Revenue model</a><a href="#notes">Sources</a>', 1)

    # Insert #money before #faq or #notes
    if '<section class=box id=faq>' in content:
        content = content.replace('<section class=box id=faq>', section + '<section class=box id=faq>', 1)
    elif '<section id=notes' in content:
        content = content.replace('<section id=notes', section + '<section id=notes', 1)
    elif '<footer class=end>' in content:
        content = content.replace('<footer class=end>', section + '<footer class=end>', 1)
    else:
        return False

    fp.write_text(content, encoding="utf-8")
    return True


def main() -> int:
    updated = 0
    for fp in sorted(ROOT.glob("*.html")):
        if fp.name in SKIP_FILES:
            continue
        if patch_file(fp):
            updated += 1
    print(f"Added #money Revenue Model to {updated} artist pages.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

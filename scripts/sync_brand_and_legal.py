#!/usr/bin/env python3
"""Sync SurScope SVG logo, favicon, News nav, and Terms/Privacy footer across all HTML pages."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SVG_LOGO = (
    '<svg viewBox="0 0 64 64" fill="none" aria-hidden="true">'
    '<rect width="64" height="64" rx="16" fill="#141815"/>'
    '<circle cx="32" cy="32" r="21" stroke="#c1fa34" stroke-opacity=".3" stroke-width="2"/>'
    '<rect x="17" y="26" width="5" height="12" rx="2.5" fill="#c1fa34"/>'
    '<rect x="25" y="18" width="5" height="28" rx="2.5" fill="#c1fa34"/>'
    '<rect x="33" y="22" width="5" height="20" rx="2.5" fill="#fafafa"/>'
    '<rect x="41" y="14" width="5" height="36" rx="2.5" fill="#c1fa34"/>'
    '</svg><span>SurScope</span>'
)


def expand_index_haryanvi() -> None:
    idx_path = ROOT / "index.html"
    artists_html = (ROOT / "artists.html").read_text(encoding="utf-8")
    idx_html = idx_path.read_text(encoding="utf-8")

    extra_slugs = ["sapna.html", "kd-desi-rock.html", "gulzaar-chhaniwala.html", "sumit-goswami.html"]
    extra_cards = []
    for slug in extra_slugs:
        if slug in idx_html:
            continue
        m = re.search(rf'<a class=portrait[^>]*href="{re.escape(slug)}"[^>]*>.*?</a>', artists_html, re.DOTALL)
        if m:
            extra_cards.append(m.group(0))

    if extra_cards:
        target = '<a class=portrait data-kind="Biography" href="khasa.html"'
        pos = idx_html.find(target)
        if pos != -1:
            end_a = idx_html.find("</a>", pos)
            if end_a != -1:
                idx_html = idx_html[: end_a + 4] + "".join(extra_cards) + idx_html[end_a + 4 :]
                idx_path.write_text(idx_html, encoding="utf-8")
                print(f"Expanded Haryanvi shelf on index.html with {len(extra_cards)} cards.")


def sync_all_pages() -> None:
    updated = 0
    for fp in sorted(ROOT.glob("*.html")):
        c = fp.read_text(encoding="utf-8")
        orig = c

        # 1) Add favicon if missing
        if "favicon.svg" not in c:
            c = c.replace(
                '<link rel=stylesheet href="base.css">',
                '<link rel=icon type="image/svg+xml" href="favicon.svg"><link rel=stylesheet href="base.css">',
                1,
            )

        # 2) Replace old text logo with new SVG logo
        c = re.sub(r"<em>[^<]*</em>\s*SurScope", SVG_LOGO, c)

        # 3) Update Stories -> News nav link
        c = c.replace('<a href="./#news">Stories</a>', '<a href="news.html">News</a>')

        # 4) Add Terms of Use & Privacy Policy to footer if missing
        if "terms.html" not in c and '<a href="#top">Back to top ↑</a>' in c:
            c = c.replace(
                '<a href="#top">Back to top ↑</a>',
                '<a href="terms.html">Terms of Use</a> <a href="privacy.html">Privacy Policy</a> <a href="#top">Back to top ↑</a>',
                1,
            )

        if c != orig:
            fp.write_text(c, encoding="utf-8")
            updated += 1

    print(f"Synced logo, favicon, nav, and legal links across {updated} HTML pages.")


if __name__ == "__main__":
    expand_index_haryanvi()
    sync_all_pages()

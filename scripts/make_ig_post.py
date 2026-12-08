#!/usr/bin/env python3
"""Automated Instagram 1:1 (1080x1080) Full-Bleed Editorial News Post Generator.

Renders a NotchDope / RapTV style 1080x1080 square graphic with edge-to-edge
photography, dark vignette gradient, SurScope watermark, and bold headline.

Usage:
  python scripts/make_ig_post.py
  python scripts/make_ig_post.py --index 1
"""

from __future__ import annotations

import argparse
import io
import json
import sys
import textwrap
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
NEWS_PATH = ROOT / "data" / "news.json"
OUT_DIR = ROOT / "output" / "ig_posts"

sys.path.insert(0, str(ROOT / "scripts"))
import ai_writer  # noqa: E402

SIZE = 1080
LIME = (193, 250, 52)
WHITE = (252, 252, 252)
MUTED = (212, 216, 214)
DARK = (10, 11, 11)


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def fetch_hd_story_photo(story: dict) -> Image.Image | None:
    """Fetch clean, high-resolution (1080px+) scene-related photography."""
    # 1) Try Wikipedia high-res originalimage for the artist/subject (clean photography, no text/bars)
    artist = story.get("artist") or ""
    if artist and "Scene" not in artist:
        q = urllib.parse.quote(artist.replace(" ", "_"))
        try:
            req = urllib.request.Request(
                f"https://en.wikipedia.org/api/rest_v1/page/summary/{q}",
                headers={"User-Agent": "SurScopeBot/1.0"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            orig = (data.get("originalimage") or {}).get("source")
            if orig:
                im = fetch_image(orig, min_width=700)
                if im:
                    return im
        except Exception:
            pass

    # 2) Try iTunes 1400x1400 high-res cover art matching the story title/artist
    search_term = urllib.parse.quote(f"{artist} {story.get('scene', '')}".strip() or story["title"][:40])
    try:
        req = urllib.request.Request(
            f"https://itunes.apple.com/search?term={search_term}&entity=song&country=IN&limit=3",
            headers={"User-Agent": "SurScopeBot/1.0"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            results = json.loads(resp.read().decode("utf-8")).get("results", [])
        for r in results:
            art = (r.get("artworkUrl100") or "").replace("100x100bb", "1400x1400bb")
            if art:
                im = fetch_image(art, min_width=900)
                if im:
                    return im
    except Exception:
        pass

    # 3) Fallback to YouTube maxresdefault (1280x720)
    raw_url = story.get("image") or ""
    if "i.ytimg.com/vi/" in raw_url:
        maxres = raw_url.replace("/hqdefault.jpg", "/maxresdefault.jpg")
        im = fetch_image(maxres, min_width=900)
        if im:
            return im

    return fetch_image(raw_url)


def fetch_image(url: str, min_width: int = 0) -> Image.Image | None:
    if not url:
        return None
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            im = Image.open(io.BytesIO(resp.read())).convert("RGB")
            if im.width < min_width:
                return None
            if im.size == (480, 360):
                im = im.crop((0, 45, 480, 315))
            return im
    except Exception:
        return None


def fmt_date(iso: str | None) -> str:
    if not iso:
        return datetime.now().strftime("%d %b %Y").upper()
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return dt.strftime("%d %b %Y").upper()
    except ValueError:
        return iso[:10]


def apply_editorial_gradient(canvas: Image.Image) -> Image.Image:
    """Apply smooth top vignette and deep bottom gradient for crisp text contrast."""
    overlay = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Top subtle vignette (0..220)
    for y in range(220):
        alpha = int(165 * ((1 - y / 220) ** 1.7))
        draw.line((0, y, SIZE, y), fill=(8, 9, 9, alpha))

    # Bottom deep gradient (360..1080)
    for y in range(360, SIZE):
        t = (y - 360) / (SIZE - 360)
        alpha = int(252 * (t ** 1.15))
        draw.line((0, y, SIZE, y), fill=(8, 9, 9, alpha))

    return Image.alpha_composite(canvas.convert("RGBA"), overlay)


def make_post(story: dict) -> tuple[Path, Path]:
    photo = fetch_hd_story_photo(story)
    if photo:
        base = ImageOps.fit(photo, (SIZE, SIZE), method=Image.Resampling.LANCZOS).convert("RGBA")
    else:
        base = Image.new("RGBA", (SIZE, SIZE), (18, 22, 19, 255))

    canvas = apply_editorial_gradient(base)
    draw = ImageDraw.Draw(canvas)

    f_logo = load_font(30, bold=True)
    f_pill = load_font(20, bold=True)
    f_head = load_font(52, bold=True)
    f_deck = load_font(25, bold=False)
    f_meta = load_font(20, bold=True)

    # Top-left: SurScope badge
    lx, ly = 52, 46
    draw.rounded_rectangle((lx, ly, lx + 46, ly + 46), radius=12, fill=(14, 16, 15, 220), outline=(60, 66, 60, 255), width=2)
    bars = [(10, 18, 10, LIME), (17, 11, 24, LIME), (24, 15, 16, WHITE), (31, 8, 30, LIME)]
    for bx, by, bh, col in bars:
        draw.rounded_rectangle((lx + bx, ly + by, lx + bx + 4, ly + by + bh), radius=2, fill=col + (255,))
    draw.text((lx + 60, ly + 5), "SURSCOPE", font=f_logo, fill=WHITE + (255,))

    # Top-right: Category pill
    pill_txt = f"{story.get('tag', 'NEWS').upper()}"
    pb = draw.textbbox((0, 0), pill_txt, font=f_pill)
    pw, ph = pb[2] - pb[0] + 34, pb[3] - pb[1] + 20
    px = SIZE - 52 - pw
    draw.rounded_rectangle((px, ly + 3, px + pw, ly + 3 + ph), radius=99, fill=LIME + (255,))
    draw.text((px + 17, ly + 11), pill_txt, font=f_pill, fill=(14, 17, 12, 255))

    # Measure bottom text block dynamically so it sits cleanly anchored at bottom
    head_lines = textwrap.wrap(story["title"], width=32)[:3]
    summary_txt = story.get("summary") or ""
    deck_lines = textwrap.wrap(summary_txt, width=56)[:2]

    head_h = len(head_lines) * 62
    deck_h = len(deck_lines) * 34
    meta_h = 34
    total_h = head_h + (16 if deck_lines else 0) + deck_h + 26 + meta_h
    start_y = SIZE - 54 - total_h

    # Vertical lime accent bar next to headline
    draw.rounded_rectangle((52, start_y + 6, 60, start_y + head_h - 4), radius=4, fill=LIME + (255,))

    cy = start_y
    for line in head_lines:
        draw.text((80, cy), line, font=f_head, fill=WHITE + (255,))
        cy += 62

    if deck_lines:
        cy += 14
        for line in deck_lines:
            draw.text((80, cy), line, font=f_deck, fill=MUTED + (255,))
            cy += 34

    cy += 24
    meta_txt = f"{story.get('scene', 'MUSIC').upper()}  ·  {fmt_date(story.get('published_at'))}  ·  FULL STORY ON SURSCOPE"
    draw.text((80, cy), meta_txt, font=f_meta, fill=LIME + (255,))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    slug = story["id"]
    img_path = OUT_DIR / f"{slug}-1x1.png"
    canvas.convert("RGB").save(img_path, format="PNG", optimize=True)

    caption_prompt = (
        f"Write a punchy Instagram caption (3 short lines + 6 relevant hashtags) for this {story.get('scene')} music news post:\n"
        f"Headline: {story['title']}\nSummary: {summary_txt}\n"
        "Include a CTA to read the full story on SurScope."
    )
    caption = ai_writer.generate_text(caption_prompt, max_tokens=260) or (
        f"{story['title']}\n\n{summary_txt}\n\nRead the full story on SurScope.\n"
        f"#{story.get('scene', 'Music').replace(' ', '')}Music #SurScope #DesiMusic #MusicNews"
    )
    cap_path = OUT_DIR / f"{slug}.txt"
    cap_path.write_text(caption, encoding="utf-8")
    return img_path, cap_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate 1:1 full-bleed Instagram post from SurScope news.")
    parser.add_argument("--index", type=int, default=1, help="Index among article stories (default: 1)")
    args = parser.parse_args()

    data = json.loads(NEWS_PATH.read_text(encoding="utf-8"))
    articles = [s for s in data.get("stories", []) if s.get("kind") == "article"]
    if not articles:
        print("No articles found in data/news.json")
        return 1
    idx = max(0, min(args.index, len(articles) - 1))
    img_path, cap_path = make_post(articles[idx])
    print(f"Created 1:1 Instagram Post: {img_path}")
    print(f"Caption: {cap_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

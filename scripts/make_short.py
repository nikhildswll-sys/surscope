#!/usr/bin/env python3
"""NotchDope-style 1080x1920 (9:16) Reel & YouTube Short Generator (Original Audio + Pro Text).

No TTS narration — uses the artist's real video + original audio/music,
paired with a clean SurScope editorial text overlay.

Usage:
  python scripts/make_short.py --index 4
  python scripts/make_short.py --index 4 --video path/to/clip.mp4 --duration 16
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
NEWS_PATH = ROOT / "data" / "news.json"
OUT_DIR = ROOT / "output" / "reels"

sys.path.insert(0, str(ROOT / "scripts"))
import ai_writer  # noqa: E402
import make_ig_post  # noqa: E402

W, H = 1080, 1920
LIME = (193, 250, 52)
WHITE = (252, 252, 252)
MUTED = (222, 226, 224)


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    return make_ig_post.load_font(size, bold=bold)


def fetch_video_with_audio(story: dict, out_clip: Path, duration: int = 16) -> Path | None:
    """Download an HD video + original audio clip matching the story via yt-dlp."""
    artist = story.get("artist") or ""
    if "bairan" in story["title"].lower():
        query = "Bairan Haryanvi official music video"
    elif "Scene" in artist or not artist:
        query = f"{story['title'][:45]} official music video"
    else:
        query = f"{artist} live concert stage performance"

    end_sec = 20 + duration
    cmd = [
        "yt-dlp",
        "--no-playlist",
        "--quiet",
        "--no-warnings",
        "-f",
        "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best[height<=1080]",
        "--merge-output-format",
        "mp4",
        "--download-sections",
        f"*0:20-0:{end_sec:02d}",
        "--force-keyframes-at-cuts",
        "-o",
        str(out_clip),
        f"ytsearch1:{query}",
    ]
    try:
        subprocess.run(cmd, check=True, timeout=55)
        if out_clip.exists() and out_clip.stat().st_size > 80_000:
            return out_clip
    except Exception:
        pass
    return None


def generate_on_screen_points(story: dict) -> tuple[str, list[str]]:
    """Use Gemini to generate a sharp headline and 2 crisp bullet points for on-screen text."""
    paras = " ".join(story.get("article_paragraphs") or [story.get("summary") or ""])
    prompt = (
        "Write sharp on-screen text for a 15-second NotchDope-style Instagram Reel (NO voiceover). "
        "Return ONLY valid JSON: {\"headline\": \"...\", \"points\": [\"point 1\", \"point 2\"]}.\n"
        "- headline: punchy 7-10 word news headline.\n"
        "- points: 2 crisp factual lines (max 12 words each) in clean Hinglish or English.\n\n"
        f"Title: {story['title']}\nDetails: {paras}"
    )
    raw = ai_writer.generate_text(prompt, max_tokens=300, json_mode=True)
    if raw:
        try:
            obj = json.loads(raw)
            hl = (obj.get("headline") or story["title"]).strip()
            pts = [str(p).strip() for p in (obj.get("points") or []) if str(p).strip()][:2]
            if pts:
                return hl, pts
        except json.JSONDecodeError:
            pass
    return story["title"], [story.get("summary") or "Full breakdown now live on SurScope."]


def draw_highlighted_headline(draw: ImageDraw.ImageDraw, x: int, y: int, lines: list[str], font: ImageFont.ImageFont, highlight_words: set[str]) -> int:
    """Draw bold headline with key words highlighted in SurScope lime (#c1fa34)."""
    cy = y
    for line in lines:
        cx = x
        for token in line.split(" "):
            clean = token.strip(".,:;!?'\"").lower()
            col = LIME if clean in highlight_words else WHITE
            word_txt = token + " "
            draw.text((cx, cy), word_txt, font=font, fill=col + (255,))
            bbox = draw.textbbox((0, 0), word_txt, font=font)
            cx += bbox[2] - bbox[0]
        cy += 64
    return cy


def build_pro_overlay(story: dict, headline: str, points: list[str], out_png: Path) -> None:
    """Render catchy NotchDope/RapTV-grade 1080x1920 editorial overlay."""
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Top vignette
    for y in range(260):
        alpha = int(195 * ((1 - y / 260) ** 1.5))
        draw.line((0, y, W, y), fill=(6, 7, 7, alpha))

    # Bottom gradient
    for y in range(980, H):
        t = (y - 980) / (H - 980)
        alpha = int(245 * (t ** 1.2))
        draw.line((0, y, W, y), fill=(6, 7, 7, alpha))

    f_logo = load_font(34, bold=True)
    f_pill = load_font(22, bold=True)
    f_head = load_font(52, bold=True)
    f_pt = load_font(29, bold=False)
    f_meta = load_font(21, bold=True)

    # Top-left SurScope badge
    lx, ly = 54, 108
    draw.rounded_rectangle((lx, ly, lx + 52, ly + 52), radius=14, fill=(14, 16, 15, 235), outline=(75, 82, 75, 255), width=2)
    bars = [(11, 20, 12, LIME), (19, 12, 28, LIME), (27, 17, 18, WHITE), (35, 9, 34, LIME)]
    for bx, by, bh, col in bars:
        draw.rounded_rectangle((lx + bx, ly + by, lx + bx + 5, ly + by + bh), radius=2, fill=col + (255,))
    draw.text((lx + 68, ly + 6), "SURSCOPE", font=f_logo, fill=WHITE + (255,))

    # Top-right Breaking / Category pill
    pill_txt = f"{story.get('tag', 'NEWS').upper()}"
    pb = draw.textbbox((0, 0), pill_txt, font=f_pill)
    pw, ph = pb[2] - pb[0] + 36, pb[3] - pb[1] + 22
    px = W - 54 - pw
    draw.rounded_rectangle((px, ly + 4, px + pw, ly + 4 + ph), radius=99, fill=LIME + (255,))
    draw.text((px + 18, ly + 13), pill_txt, font=f_pill, fill=(14, 17, 12, 255))

    # Measure frosted-dark editorial card at bottom (safe zone y <= 1676)
    head_lines = textwrap.wrap(headline, width=29)[:3]
    pt_lines: list[str] = []
    for p in points:
        pt_lines.extend(textwrap.wrap(f"•  {p}", width=44)[:2])

    head_h = len(head_lines) * 64
    pt_h = len(pt_lines) * 38
    card_pad_y = 32
    card_h = card_pad_y * 2 + head_h + (18 if pt_lines else 0) + pt_h + 44
    card_top = 1676 - card_h
    card_bot = 1676

    # Sleek dark frosted card with subtle border
    draw.rounded_rectangle(
        (42, card_top, W - 42, card_bot),
        radius=28,
        fill=(12, 14, 13, 218),
        outline=(64, 72, 62, 230),
        width=2,
    )

    # Vertical lime accent bar inside card
    text_y = card_top + card_pad_y
    draw.rounded_rectangle((68, text_y + 6, 76, text_y + head_h - 6), radius=4, fill=LIME + (255,))

    # Highlight key words in lime
    hl_words = {
        "bairan", "bollywood", "haryanvi", "punjabi", "spotify", "diljit", "dosanjh",
        "chandigarh", "2026", "#1", "top", "banned", "ban", "record", "records", "billboard",
    }
    cy = draw_highlighted_headline(draw, 98, text_y, head_lines, f_head, hl_words)

    if pt_lines:
        cy += 16
        for line in pt_lines:
            draw.text((98, cy), line, font=f_pt, fill=MUTED + (255,))
            cy += 38

    cy += 18
    meta_txt = f"{story.get('scene', 'MUSIC').upper()}  ·  SURSCOPE.IN  ·  SWIPE FOR MORE"
    draw.text((98, cy), meta_txt, font=f_meta, fill=LIME + (255,))

    # Progress bar track background at y=1694
    draw.rounded_rectangle((42, 1694, W - 42, 1702), radius=4, fill=(255, 255, 255, 45))

    overlay.save(out_png, format="PNG")


def make_short(story: dict, video_path: str | None = None, duration: int = 16) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    slug = story["id"]
    raw_clip = OUT_DIR / f"{slug}-av.mp4"
    overlay_png = OUT_DIR / f"{slug}-pro-overlay.png"
    out_mp4 = OUT_DIR / f"{slug}-music-reel.mp4"

    clip = Path(video_path) if (video_path and Path(video_path).exists()) else fetch_video_with_audio(story, raw_clip, duration=duration)
    if not clip:
        raise RuntimeError("Could not fetch video+audio clip; pass --video <path>.")

    headline, points = generate_on_screen_points(story)
    build_pro_overlay(story, headline, points, overlay_png)

    fade_out_start = max(1.0, duration - 1.0)
    cmd = [
        "ffmpeg",
        "-y",
        "-stream_loop",
        "-1",
        "-i",
        str(clip),
        "-loop",
        "1",
        "-i",
        str(overlay_png),
        "-filter_complex",
        (
            f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},eq=contrast=1.08:saturation=1.16,fps=30[bg];"
            f"[bg][1:v]overlay=0:0:shortest=1,"
            f"drawbox=x=42:y=1694:w='min({W-84},({W-84})*t/{duration})':h=8:color=#c1fa34:t=fill[v];"
            f"[0:a]afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out_start:.1f}:d=1.0[a]"
        ),
        "-map",
        "[v]",
        "-map",
        "[a]",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-t",
        str(duration),
        "-movflags",
        "+faststart",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"Headline: {headline}")
    for pt in points:
        print(f"  • {pt}")
    return out_mp4


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate NotchDope-style Reel (Original Music/Video Sound + Pro Text).")
    parser.add_argument("--index", type=int, default=4, help="Index among article stories (default: 4)")
    parser.add_argument("--video", default=None, help="Optional local video+audio clip path")
    parser.add_argument("--duration", type=int, default=16, help="Output duration in seconds (default: 16)")
    args = parser.parse_args()

    data = json.loads(NEWS_PATH.read_text(encoding="utf-8"))
    articles = [s for s in data.get("stories", []) if s.get("kind") == "article"]
    if not articles:
        print("No articles found in data/news.json")
        return 1
    idx = max(0, min(args.index, len(articles) - 1))
    mp4 = make_short(articles[idx], video_path=args.video, duration=args.duration)
    print(f"Created Music Reel/Short: {mp4}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

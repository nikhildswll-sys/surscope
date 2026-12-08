#!/usr/bin/env python3
"""Automated 1080x1920 (9:16) Instagram Reel & YouTube Short Generator for SurScope.

Pipeline (Rs 0):
  1. Reads a story from data/news.json
  2. Writes a punchy 25-second spoken script via Gemini (with clean fallback)
  3. Generates natural neural voiceover via edge-tts
  4. Renders a 1080x1920 transparent newsroom overlay via Pillow
  5. Composites Ken Burns animated HD background + overlay + audio via FFmpeg

Usage:
  python scripts/make_short.py --index 4 --bg path/to/hd_bg.jpg
"""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
import textwrap
from pathlib import Path

import edge_tts
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
NEWS_PATH = ROOT / "data" / "news.json"
OUT_DIR = ROOT / "output" / "reels"

sys.path.insert(0, str(ROOT / "scripts"))
import ai_writer  # noqa: E402
import make_ig_post  # noqa: E402

W, H = 1080, 1920
LIME = (193, 250, 52)
WHITE = (252, 252, 252)
MUTED = (218, 222, 220)


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    return make_ig_post.load_font(size, bold=bold)


def probe_duration(audio_path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(audio_path),
    ]
    out = subprocess.check_output(cmd, text=True).strip()
    return float(out)


async def synth_voice(text: str, out_mp3: Path, voice: str = "en-IN-PrabhatNeural") -> None:
    comm = edge_tts.Communicate(text, voice=voice, rate="+6%")
    await comm.save(str(out_mp3))


def build_overlay_png(story: dict, out_png: Path) -> None:
    """Create a 1080x1920 transparent PNG with top masthead and bottom newsroom lower-third."""
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Top subtle vignette (0..320)
    for y in range(320):
        alpha = int(190 * ((1 - y / 320) ** 1.6))
        draw.line((0, y, W, y), fill=(8, 9, 9, alpha))

    # Bottom deep gradient (960..1920)
    for y in range(960, H):
        t = (y - 960) / (H - 960)
        alpha = int(248 * (t ** 1.15))
        draw.line((0, y, W, y), fill=(8, 9, 9, alpha))

    f_logo = load_font(34, bold=True)
    f_pill = load_font(22, bold=True)
    f_head = load_font(56, bold=True)
    f_deck = load_font(30, bold=False)
    f_meta = load_font(22, bold=True)

    # Top-left SurScope badge (safe zone y=110 for Reels/Shorts UI)
    lx, ly = 56, 110
    draw.rounded_rectangle((lx, ly, lx + 52, ly + 52), radius=14, fill=(14, 16, 15, 225), outline=(65, 72, 65, 255), width=2)
    bars = [(11, 20, 12, LIME), (19, 12, 28, LIME), (27, 17, 18, WHITE), (35, 9, 34, LIME)]
    for bx, by, bh, col in bars:
        draw.rounded_rectangle((lx + bx, ly + by, lx + bx + 5, ly + by + bh), radius=2, fill=col + (255,))
    draw.text((lx + 68, ly + 6), "SURSCOPE", font=f_logo, fill=WHITE + (255,))

    # Top-right Breaking / Category pill
    pill_txt = f"{story.get('tag', 'NEWS').upper()}"
    pb = draw.textbbox((0, 0), pill_txt, font=f_pill)
    pw, ph = pb[2] - pb[0] + 36, pb[3] - pb[1] + 22
    px = W - 56 - pw
    draw.rounded_rectangle((px, ly + 4, px + pw, ly + 4 + ph), radius=99, fill=LIME + (255,))
    draw.text((px + 18, ly + 13), pill_txt, font=f_pill, fill=(14, 17, 12, 255))

    # Bottom safe-zone headline & deck (above y=1690 so Reels/Shorts bottom UI doesn't cover text)
    head_lines = textwrap.wrap(story["title"], width=30)[:3]
    deck_lines = textwrap.wrap(story.get("summary") or "", width=48)[:3]

    head_h = len(head_lines) * 68
    deck_h = len(deck_lines) * 40
    total_h = head_h + (20 if deck_lines else 0) + deck_h + 64
    start_y = 1690 - total_h

    draw.rounded_rectangle((56, start_y + 8, 65, start_y + head_h - 6), radius=4, fill=LIME + (255,))
    cy = start_y
    for line in head_lines:
        draw.text((86, cy), line, font=f_head, fill=WHITE + (255,))
        cy += 68

    if deck_lines:
        cy += 18
        for line in deck_lines:
            draw.text((86, cy), line, font=f_deck, fill=MUTED + (255,))
            cy += 40

    cy += 26
    meta_txt = f"{story.get('scene', 'MUSIC').upper()}  ·  READ FULL STORY ON SURSCOPE"
    draw.text((86, cy), meta_txt, font=f_meta, fill=LIME + (255,))

    overlay.save(out_png, format="PNG")


def make_short(story: dict, bg_path: str | None = None) -> tuple[Path, Path]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    slug = story["id"]
    work_bg = OUT_DIR / f"{slug}-bg.jpg"
    overlay_png = OUT_DIR / f"{slug}-overlay.png"
    voice_mp3 = OUT_DIR / f"{slug}-voice.mp3"
    script_txt = OUT_DIR / f"{slug}-script.txt"
    out_mp4 = OUT_DIR / f"{slug}-short.mp4"

    # 1) Prepare 1080x1920 background photo
    if bg_path and Path(bg_path).exists():
        photo = Image.open(bg_path).convert("RGB")
    else:
        photo = make_ig_post.fetch_hd_story_photo(story)
        if not photo:
            photo = Image.new("RGB", (W, H), (18, 22, 19))
    fitted = ImageOps.fit(photo, (W, H), method=Image.Resampling.LANCZOS)
    fitted.save(work_bg, format="JPEG", quality=95)

    # 2) Build transparent newsroom overlay
    build_overlay_png(story, overlay_png)

    # 3) Write spoken Short/Reel script via Gemini
    paras = " ".join(story.get("article_paragraphs") or [story.get("summary") or ""])
    prompt = (
        "Write a crisp 20-second spoken news script (around 50-60 words, 3 short punchy sentences, NO hashtags, NO emojis, NO stage directions) "
        f"for a SurScope Instagram Reel / YouTube Short about this story:\nHeadline: {story['title']}\nDetails: {paras}"
    )
    spoken = ai_writer.generate_text(prompt, max_tokens=200) or (
        f"Big update from the {story.get('scene', '')} music scene. {story['title']}. "
        f"{story.get('summary', '')} Read the full report on SurScope."
    )
    script_txt.write_text(spoken, encoding="utf-8")

    # 4) Synthesize neural voiceover
    asyncio.run(synth_voice(spoken, voice_mp3))
    dur = probe_duration(voice_mp3) + 0.8
    frames = max(90, int(dur * 30))

    # 5) Render 1080x1920 30fps MP4 with smooth Ken Burns zoom + overlay + voiceover
    filter_complex = (
        f"[0:v]scale=1200:-1,zoompan=z='min(zoom+0.0008,1.12)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps=30[bg];"
        f"[bg][1:v]overlay=0:0:shortest=1[v]"
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(work_bg),
        "-loop",
        "1",
        "-i",
        str(overlay_png),
        "-i",
        str(voice_mp3),
        "-filter_complex",
        filter_complex,
        "-map",
        "[v]",
        "-map",
        "2:a",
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
        f"{dur:.2f}",
        "-movflags",
        "+faststart",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out_mp4, script_txt


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate 1080x1920 Reel/Short from SurScope news.")
    parser.add_argument("--index", type=int, default=4, help="Index among article stories (default: 4)")
    parser.add_argument("--bg", default=None, help="Optional HD background image path")
    args = parser.parse_args()

    data = json.loads(NEWS_PATH.read_text(encoding="utf-8"))
    articles = [s for s in data.get("stories", []) if s.get("kind") == "article"]
    if not articles:
        print("No articles found in data/news.json")
        return 1
    idx = max(0, min(args.index, len(articles) - 1))
    mp4, txt = make_short(articles[idx], bg_path=args.bg)
    print(f"Created Reel/Short: {mp4}")
    print(f"Voiceover Script: {txt}")
    print("--- SCRIPT ---")
    print(txt.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

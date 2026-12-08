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


def fetch_video_with_audio(story: dict, out_clip: Path, duration: int = 16, video_url: str | None = None) -> Path | None:
    """Download an HD video + original audio clip matching the story via yt-dlp."""
    target = video_url
    if not target:
        artist = story.get("artist") or ""
        if "bairan" in story["title"].lower():
            query = "Bairan Haryanvi official music video"
        elif "Scene" in artist or not artist:
            query = f"{story['title'][:45]} official music video"
        else:
            query = f"{artist} official music video"
        target = f"ytsearch1:{query}"

    end_sec = 25 + duration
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
        f"*0:25-0:{end_sec:02d}",
        "--force-keyframes-at-cuts",
        "-o",
        str(out_clip),
        target,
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


def build_pro_overlay(story: dict, headline: str, points: list[str], out_png: Path) -> None:
    """Render clean, borderless editorial typography (no heavy boxes) for 1080x1920 Reels."""
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Smooth top vignette
    for y in range(280):
        alpha = int(175 * ((1 - y / 280) ** 1.6))
        draw.line((0, y, W, y), fill=(6, 7, 7, alpha))

    # Smooth deep bottom gradient (no hard box edges)
    for y in range(960, H):
        t = (y - 960) / (H - 960)
        alpha = int(242 * (t ** 1.25))
        draw.line((0, y, W, y), fill=(6, 7, 7, alpha))

    f_logo = load_font(32, bold=True)
    f_pill = load_font(20, bold=True)
    f_kicker = load_font(22, bold=True)
    f_head = load_font(56, bold=True)
    f_sub = load_font(30, bold=False)
    f_meta = load_font(21, bold=True)

    # Top-left minimal SurScope mark
    lx, ly = 56, 110
    draw.rounded_rectangle((lx, ly, lx + 48, ly + 48), radius=12, fill=(14, 16, 15, 215), outline=(70, 76, 70, 220), width=2)
    bars = [(10, 18, 12, LIME), (18, 11, 26, LIME), (26, 16, 16, WHITE), (34, 8, 32, LIME)]
    for bx, by, bh, col in bars:
        draw.rounded_rectangle((lx + bx, ly + by, lx + bx + 4, ly + by + bh), radius=2, fill=col + (255,))
    draw.text((lx + 62, ly + 6), "SURSCOPE", font=f_logo, fill=WHITE + (255,))

    # Top-right subtle category pill
    pill_txt = f"{story.get('tag', 'NEWS').upper()}"
    pb = draw.textbbox((0, 0), pill_txt, font=f_pill)
    pw, ph = pb[2] - pb[0] + 32, pb[3] - pb[1] + 18
    px = W - 56 - pw
    draw.rounded_rectangle((px, ly + 5, px + pw, ly + 5 + ph), radius=99, fill=LIME + (255,))
    draw.text((px + 16, ly + 12), pill_txt, font=f_pill, fill=(14, 17, 12, 255))

    # Clean borderless lower-third typography
    head_lines = textwrap.wrap(headline, width=28)[:3]
    sub_text = points[0] if points else (story.get("summary") or "")
    sub_lines = textwrap.wrap(sub_text, width=48)[:2]

    head_h = len(head_lines) * 68
    sub_h = len(sub_lines) * 40
    total_h = 34 + head_h + (16 if sub_lines else 0) + sub_h + 48
    cy = 1690 - total_h

    # Uppercase lime kicker
    kicker = f"{story.get('scene', 'MUSIC').upper()}  ·  MUSIC DESK"
    draw.text((64, cy), kicker, font=f_kicker, fill=LIME + (255,))
    cy += 36

    # Crisp all-white headline with subtle shadow
    for line in head_lines:
        draw.text((66, cy + 2), line, font=f_head, fill=(0, 0, 0, 150))
        draw.text((64, cy), line, font=f_head, fill=WHITE + (255,))
        cy += 68

    if sub_lines:
        cy += 14
        for line in sub_lines:
            draw.text((64, cy), line, font=f_sub, fill=MUTED + (255,))
            cy += 40

    cy += 20
    draw.text((64, cy), "FULL STORY ON SURSCOPE", font=f_meta, fill=(175, 182, 178, 255))

    overlay.save(out_png, format="PNG")


def make_short(story: dict, video_path: str | None = None, duration: int = 16, video_url: str | None = None) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    slug = story["id"]
    raw_clip = OUT_DIR / f"{slug}-av.mp4"
    overlay_png = OUT_DIR / f"{slug}-pro-overlay.png"
    out_mp4 = OUT_DIR / f"{slug}-music-reel.mp4"

    clip = (
        Path(video_path)
        if (video_path and Path(video_path).exists())
        else fetch_video_with_audio(story, raw_clip, duration=duration, video_url=video_url)
    )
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
            f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},eq=contrast=1.06:saturation=1.12,fps=30[bg];"
            f"[bg][1:v]overlay=0:0:shortest=1[v];"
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

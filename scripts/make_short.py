#!/usr/bin/env python3
"""NotchDope-style 1080x1920 (9:16) Reel & YouTube Short Generator for SurScope.

Features (Rs 0):
  1. Fetches a real HD muted concert/teaser video clip via yt-dlp
  2. Writes an entertaining Hinglish + English hooky script via Gemini
  3. Generates energetic neural voiceover + synced word/phrase timings via edge-tts
  4. Burns bold, NotchDope-style animated ASS captions + SurScope masthead via FFmpeg

Usage:
  python scripts/make_short.py --index 4
  python scripts/make_short.py --index 4 --video path/to/clip.mp4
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


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    return make_ig_post.load_font(size, bold=bold)


def probe_duration(media_path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(media_path),
    ]
    return float(subprocess.check_output(cmd, text=True).strip())


def fetch_video_clip(story: dict, out_clip: Path) -> Path | None:
    """Download a 20s muted HD concert/teaser clip matching the story via yt-dlp."""
    artist = story.get("artist") or ""
    if "Scene" in artist or not artist:
        query = f"{story['title'][:45]} official video"
    else:
        query = f"{artist} live concert stage performance"

    cmd = [
        "yt-dlp",
        "--no-playlist",
        "--quiet",
        "--no-warnings",
        "-f",
        "bestvideo[height<=1080][ext=mp4]/bestvideo[height<=1080]/best[height<=1080]",
        "--download-sections",
        "*0:15-0:38",
        "--force-keyframes-at-cuts",
        "-o",
        str(out_clip),
        f"ytsearch1:{query}",
    ]
    try:
        subprocess.run(cmd, check=True, timeout=45)
        if out_clip.exists() and out_clip.stat().st_size > 50_000:
            return out_clip
    except Exception:
        pass
    return None


def fmt_ass_time(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


async def synth_voice_and_subs(text: str, out_mp3: Path, out_ass: Path, voice: str = "en-IN-PrabhatNeural") -> None:
    """Generate voiceover MP3 and synced 3-4 word NotchDope-style ASS captions."""
    comm = edge_tts.Communicate(text, voice=voice, rate="+10%", pitch="+2Hz")
    words: list[tuple[float, float, str]] = []
    with open(out_mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 10_000_000
                dur = chunk["duration"] / 10_000_000
                words.append((start, start + dur, chunk["text"]))

    # Group into punchy 3-word caption chunks
    events: list[str] = []
    for i in range(0, len(words), 3):
        grp = words[i : i + 3]
        if not grp:
            continue
        st = grp[0][0]
        en = grp[-1][1] + 0.06
        phrase = " ".join(w[2] for w in grp).upper()
        # Highlight last word in SurScope lime (#c1fa34 -> &H0034FAC1 in ASS BGR)
        parts = phrase.split(" ")
        if len(parts) > 1:
            styled = " ".join(parts[:-1]) + r" {\c&H0034FAC1&}" + parts[-1] + r"{\c&H00FFFFFF&}"
        else:
            styled = r"{\c&H0034FAC1&}" + parts[0]
        events.append(f"Dialogue: 0,{fmt_ass_time(st)},{fmt_ass_time(en)},Default,,0,0,0,,{styled}")

    ass_header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: Default,Arial,74,&H00FFFFFF,&H0034FAC1,&H00080909,&H80000000,-1,0,0,0,100,100,1,0,1,6,2,2,60,60,420,1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    out_ass.write_text(ass_header + "\n".join(events) + "\n", encoding="utf-8")


def build_top_overlay(story: dict, out_png: Path) -> None:
    """Create a 1080x1920 transparent PNG with top masthead + bottom gradient."""
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    for y in range(340):
        alpha = int(200 * ((1 - y / 340) ** 1.5))
        draw.line((0, y, W, y), fill=(8, 9, 9, alpha))

    for y in range(1100, H):
        t = (y - 1100) / (H - 1100)
        alpha = int(235 * (t ** 1.25))
        draw.line((0, y, W, y), fill=(8, 9, 9, alpha))

    f_logo = load_font(34, bold=True)
    f_pill = load_font(22, bold=True)
    f_hook = load_font(36, bold=True)

    # Top-left SurScope badge
    lx, ly = 54, 108
    draw.rounded_rectangle((lx, ly, lx + 52, ly + 52), radius=14, fill=(14, 16, 15, 225), outline=(65, 72, 65, 255), width=2)
    bars = [(11, 20, 12, LIME), (19, 12, 28, LIME), (27, 17, 18, WHITE), (35, 9, 34, LIME)]
    for bx, by, bh, col in bars:
        draw.rounded_rectangle((lx + bx, ly + by, lx + bx + 5, ly + by + bh), radius=2, fill=col + (255,))
    draw.text((lx + 68, ly + 6), "SURSCOPE", font=f_logo, fill=WHITE + (255,))

    # Top-right Category pill
    pill_txt = f"{story.get('tag', 'NEWS').upper()}"
    pb = draw.textbbox((0, 0), pill_txt, font=f_pill)
    pw, ph = pb[2] - pb[0] + 36, pb[3] - pb[1] + 22
    px = W - 54 - pw
    draw.rounded_rectangle((px, ly + 4, px + pw, ly + 4 + ph), radius=99, fill=LIME + (255,))
    draw.text((px + 18, ly + 13), pill_txt, font=f_pill, fill=(14, 17, 12, 255))

    # Top headline banner (compact, readable)
    hy = 186
    for line in textwrap.wrap(story["title"], width=42)[:2]:
        draw.text((54, hy), line, font=f_hook, fill=WHITE + (255,))
        hy += 46

    overlay.save(out_png, format="PNG")


def make_short(story: dict, video_path: str | None = None) -> tuple[Path, Path]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    slug = story["id"]
    raw_clip = OUT_DIR / f"{slug}-raw.mp4"
    overlay_png = OUT_DIR / f"{slug}-overlay.png"
    voice_mp3 = OUT_DIR / f"{slug}-voice.mp3"
    subs_ass = OUT_DIR / f"{slug}-subs.ass"
    script_txt = OUT_DIR / f"{slug}-script.txt"
    out_mp4 = OUT_DIR / f"{slug}-reel.mp4"

    # 1) Get real video background
    clip = Path(video_path) if (video_path and Path(video_path).exists()) else fetch_video_clip(story, raw_clip)

    # 2) Build top masthead + vignette overlay
    build_top_overlay(story, overlay_png)

    # 3) Write fun, hooky Hinglish + English commentary script via Gemini
    paras = " ".join(story.get("article_paragraphs") or [story.get("summary") or ""])
    prompt = (
        "You are a cool, energetic Indian music creator (like NotchDope) making an Instagram Reel / YouTube Short. "
        "Write a fun, conversational 20-second spoken script mixing natural Hinglish and English (Roman script, e.g. 'Bhai scene dekho...', 'Wait, plot twist yeh hai...'). "
        "Start with a strong 1-line hook, add witty energy so it feels entertaining rather than dry news, and end with a quick question for comments. "
        "55-65 words max. NO emojis, NO hashtags, NO stage directions.\n\n"
        f"Story: {story['title']}\nContext: {paras}"
    )
    spoken = ai_writer.generate_text(prompt, max_tokens=220) or (
        f"Wait, suno kya scene ho gaya! {story['title']}. "
        f"{story.get('summary', '')} Aapka kya take hai ispe, comments mein batao!"
    )
    script_txt.write_text(spoken, encoding="utf-8")

    # 4) Synthesize neural voiceover + synced ASS captions
    asyncio.run(synth_voice_and_subs(spoken, voice_mp3, subs_ass))
    dur = probe_duration(voice_mp3) + 0.6

    # 5) Render 1080x1920 30fps MP4 with real looping video + overlay + burned-in ASS captions
    ass_escaped = str(subs_ass).replace("\\", "/").replace(":", "\\:")
    if clip:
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
            "-i",
            str(voice_mp3),
            "-filter_complex",
            (
                f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30[bg];"
                f"[bg][1:v]overlay=0:0:shortest=1,ass='{ass_escaped}'[v]"
            ),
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
    else:
        raise RuntimeError("Could not fetch background video clip; pass --video <path>.")

    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out_mp4, script_txt


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate NotchDope-style 1080x1920 Hinglish/English Reel.")
    parser.add_argument("--index", type=int, default=4, help="Index among article stories (default: 4)")
    parser.add_argument("--video", default=None, help="Optional local background video clip path")
    args = parser.parse_args()

    data = json.loads(NEWS_PATH.read_text(encoding="utf-8"))
    articles = [s for s in data.get("stories", []) if s.get("kind") == "article"]
    if not articles:
        print("No articles found in data/news.json")
        return 1
    idx = max(0, min(args.index, len(articles) - 1))
    mp4, txt = make_short(articles[idx], video_path=args.video)
    print(f"Created Reel/Short: {mp4}")
    print(f"Script: {txt}")
    print("--- HINGLISH + ENGLISH SCRIPT ---")
    print(txt.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

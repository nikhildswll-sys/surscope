#!/usr/bin/env python3
"""Automated 1920x1080 (16:9) YouTube Long-Form Video Generator for SurScope.

Creates a multi-chapter widescreen music documentary/breakdown video using:
  - Official artist music video clips (via yt-dlp) with original music audio
  - 3 chaptered 1920x1080 editorial overlays (Intro Hook, Origins & Bio, Catalogue & Numbers)
  - Smooth fade transitions & chapter cuts via FFmpeg

Usage:
  python scripts/make_long_video.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output" / "long_videos"

sys.path.insert(0, str(ROOT / "scripts"))
import make_ig_post  # noqa: E402

W, H = 1920, 1080
LIME = (193, 250, 52)
WHITE = (252, 252, 252)
MUTED = (218, 222, 220)


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    return make_ig_post.load_font(size, bold=bold)


def download_clip(url: str, start_sec: int, dur_sec: int, out_path: Path) -> Path:
    if out_path.exists() and out_path.stat().st_size > 100_000:
        return out_path
    end_sec = start_sec + dur_sec
    s_str = f"{start_sec // 60}:{start_sec % 60:02d}"
    e_str = f"{end_sec // 60}:{end_sec % 60:02d}"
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
        f"*{s_str}-{e_str}",
        "--force-keyframes-at-cuts",
        "-o",
        str(out_path),
        url,
    ]
    subprocess.run(cmd, check=True, timeout=75)
    return out_path


def draw_header_bar(draw: ImageDraw.ImageDraw, tag: str) -> None:
    f_logo = load_font(34, bold=True)
    f_pill = load_font(20, bold=True)
    lx, ly = 64, 48
    draw.rounded_rectangle((lx, ly, lx + 50, ly + 50), radius=12, fill=(14, 16, 15, 225), outline=(70, 76, 70, 230), width=2)
    bars = [(10, 19, 12, LIME), (18, 12, 26, LIME), (26, 17, 16, WHITE), (34, 9, 32, LIME)]
    for bx, by, bh, col in bars:
        draw.rounded_rectangle((lx + bx, ly + by, lx + bx + 5, ly + by + bh), radius=2, fill=col + (255,))
    draw.text((lx + 66, ly + 25), "SURSCOPE", font=f_logo, fill=WHITE + (255,), anchor="lm")

    pb = draw.textbbox((0, 0), tag, font=f_pill)
    pw, ph = (pb[2] - pb[0]) + 36, (pb[3] - pb[1]) + 20
    px, py = W - 64 - pw, ly + 5
    draw.rounded_rectangle((px, py, px + pw, py + ph), radius=99, fill=LIME + (255,))
    draw.text((px + pw // 2, py + ph // 2), tag, font=f_pill, fill=(14, 17, 12, 255), anchor="mm")


def build_chapter_overlay(kicker: str, title: str, bullets: list[str], tag: str, out_png: Path, stats_cards: list[tuple[str, str]] | None = None) -> None:
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Top vignette + left/bottom editorial gradient for crisp widescreen readability
    for y in range(220):
        d.line((0, y, W, y), fill=(6, 7, 7, int(170 * ((1 - y / 220) ** 1.5))))
    for y in range(520, H):
        t = (y - 520) / (H - 520)
        d.line((0, y, W, y), fill=(6, 7, 7, int(238 * (t ** 1.2))))

    draw_header_bar(d, tag)

    f_kick = load_font(24, bold=True)
    f_title = load_font(68, bold=True)
    f_bul = load_font(34, bold=False)
    f_stat_val = load_font(44, bold=True)
    f_stat_lbl = load_font(22, bold=True)

    # Optional stat pills on right side for Chapter 3 (Catalogue & Numbers)
    if stats_cards:
        sx = W - 560
        sy = 260
        for lbl, val in stats_cards:
            d.rounded_rectangle((sx, sy, W - 64, sy + 128), radius=22, fill=(14, 16, 15, 222), outline=(60, 68, 58, 235), width=2)
            d.text((sx + 28, sy + 26), lbl.upper(), font=f_stat_lbl, fill=LIME + (255,))
            d.text((sx + 28, sy + 60), val, font=f_stat_val, fill=WHITE + (255,))
            sy += 150

    # Bottom-left widescreen typography
    max_w_chars = 36 if stats_cards else 48
    t_lines = textwrap.wrap(title, width=max_w_chars)[:2]
    b_lines: list[str] = []
    for b in bullets:
        b_lines.extend(textwrap.wrap(b, width=68)[:2])

    total_h = 40 + len(t_lines) * 80 + 18 + len(b_lines) * 44
    cy = H - 74 - total_h

    d.text((64, cy), kicker.upper(), font=f_kick, fill=LIME + (255,))
    cy += 42
    for line in t_lines:
        d.text((66, cy + 3), line, font=f_title, fill=(0, 0, 0, 160))
        d.text((64, cy), line, font=f_title, fill=WHITE + (255,))
        cy += 80
    cy += 16
    for line in b_lines:
        d.text((64, cy), line, font=f_bul, fill=MUTED + (255,))
        cy += 44

    ov.save(out_png, format="PNG")


def render_chapter(clip: Path, overlay_png: Path, dur: int, out_mp4: Path) -> None:
    fade_out = max(0.5, dur - 0.8)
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
            f"[1:v]format=rgba,fade=t=in:st=0:d=0.5:alpha=1[ov];"
            f"[bg][ov]overlay=0:0:shortest=1[v];"
            f"[0:a]afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out:.1f}:d=0.8[a]"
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
        str(dur),
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    final_mp4 = OUT_DIR / "dhanda-nyoliwala-deep-dive-1080p.mp4"

    # Download 2 real official Dhanda Nyoliwala clips (15s each)
    clip1 = download_clip("https://www.youtube.com/watch?v=DW9F2jELRd8", 25, 16, OUT_DIR / "clip_fullset.mp4")
    clip2 = download_clip("https://www.youtube.com/watch?v=E7ergOnpO1Q", 30, 16, OUT_DIR / "clip_notguilty.mp4")
    clip3 = download_clip("https://www.youtube.com/watch?v=DW9F2jELRd8", 55, 16, OUT_DIR / "clip_fullset2.mp4")

    ov1 = OUT_DIR / "ov1.png"
    ov2 = OUT_DIR / "ov2.png"
    ov3 = OUT_DIR / "ov3.png"

    build_chapter_overlay(
        "CHAPTER 01  ·  THE RISE",
        "How Dhanda Nyoliwala Took Over Haryanvi Rap",
        ["From Neoli Kalan, Hisar to pan-India playlists — breaking down his 2026 run across Bipolar, No Favours, and Full Set."],
        "SURSCOPE DEEP DIVE",
        ov1,
    )
    build_chapter_overlay(
        "CHAPTER 02  ·  THE SOUND & ROOTS",
        "Raw Haryanvi Delivery Meets Global Trap",
        ["Born Parveen Dhanda (21 May 1998) — blending street storytelling with modern basslines and cross-scene collabs like Xvir Grewal."],
        "ARTIST FILE",
        ov2,
    )
    build_chapter_overlay(
        "CHAPTER 03  ·  CATALOGUE & NUMBERS",
        "Consistent Drops Beyond One Viral Hit",
        ["Explore Dhanda Nyoliwala's full discography, credits, and interactive revenue estimates on SurScope."],
        "CATALOGUE STUDY",
        ov3,
        stats_cards=[
            ("ORIGIN", "Neoli Kalan, Hisar"),
            ("2026 RELEASES", "Bipolar · Full Set · No Favours"),
            ("READ FULL FILE", "SurScope · Haryanvi"),
        ],
    )

    ch1 = OUT_DIR / "ch1.mp4"
    ch2 = OUT_DIR / "ch2.mp4"
    ch3 = OUT_DIR / "ch3.mp4"
    render_chapter(clip1, ov1, 15, ch1)
    render_chapter(clip2, ov2, 15, ch2)
    render_chapter(clip3, ov3, 15, ch3)

    concat_txt = OUT_DIR / "concat.txt"
    concat_txt.write_text(
        f"file '{ch1.name}'\nfile '{ch2.name}'\nfile '{ch3.name}'\n",
        encoding="utf-8",
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_txt),
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            str(final_mp4),
        ],
        check=True,
        cwd=str(OUT_DIR),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Clean up temp chapter files
    for tmp in (clip1, clip2, clip3, ov1, ov2, ov3, ch1, ch2, ch3, concat_txt):
        tmp.unlink(missing_ok=True)

    print(f"Created 1080p Long Video: {final_mp4}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

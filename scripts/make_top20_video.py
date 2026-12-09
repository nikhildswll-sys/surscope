#!/usr/bin/env python3
"""1920x1080 (16:9) YouTube Top 20 Countdown Video Generator for SurScope.

Matches the exact reference layout:
  - Top-left: HARYANVI TOP 20 | Top-right: NOV 2026 · SURSCOPE
  - Left editorial gradient with huge lime #RANK, bold condensed SONG TITLE,
    Artist Name, Views, and animated lime progress bar (00:00 / 00:12)
  - Bottom-right: UP NEXT #N
  - Official music video clip + original song audio for all 20 tracks (#20 -> #1)
"""

from __future__ import annotations

import subprocess
import sys
import textwrap
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output" / "long_videos"
WORK_DIR = OUT_DIR / "top20_work"

W, H = 1920, 1080
CLIP_DUR = 12  # 12s per song = 240s (4 minutes) total
LIME = (193, 250, 52)
WHITE = (252, 252, 252)
MUTED = (210, 215, 212)

SONGS = [
    (20, "Aura", "Mohit Ladotiya", "11.04 lakh views"),
    (19, "Matak DJ Pe", "Raj Mawar, Ashu Twinkle", "11.28 lakh views"),
    (18, "Aura", "Filmy, Shiva Choudhary", "11.53 lakh views"),
    (17, "Note", "Raj Mawar, Ashu Twinkle", "12.22 lakh views"),
    (16, "Bahu Vs Chhori", "Renuka Panwar, Swara Verma", "16.10 lakh views"),
    (15, "Banjaara Main Tera", "Banjaare", "16.25 lakh views"),
    (14, "Allbaddi", "DG Immortals", "20.84 lakh views"),
    (13, "Jhoote Jaame", "Bintu Pabra", "22.69 lakh views"),
    (12, "Tedi Medi", "Sumit Parta", "23.71 lakh views"),
    (11, "Jailer", "Fazilpuria", "25.58 lakh views"),
    (10, "Bawli", "Sukh Deswal, Preeti Choudhary", "28.29 lakh views"),
    (9, "Nacho Nacho", "Harjeet Deewana", "30.67 lakh views"),
    (8, "Daade", "Gulzaar Chhaniwala, Manisha Sharma", "32.27 lakh views"),
    (7, "Sofi Mood", "Amit Saini Rohtakiya", "35.35 lakh views"),
    (6, "Narsimha", "Masoom Sharma", "54.12 lakh views"),
    (5, "Full Set", "Dhanda Nyoliwala, Xvir Grewal", "86.84 lakh views"),
    (4, "DJ Pe Morni", "Surender Romio, Komal Choudhry", "96.16 lakh views"),
    (3, "Kood Kood Nachiye", "Masoom Sharma, Manisha Sharma", "1.05 crore views"),
    (2, "60 Lakh", "Masoom Sharma", "1.50 crore views"),
    (1, "Kya Baat Hai", "Bintu Pabra", "2.78 crore views"),
]


def load_font(size: int, style: str = "bold") -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    paths = {
        "impact": ["C:/Windows/Fonts/impact.ttf", "C:/Windows/Fonts/arialbd.ttf"],
        "bold": ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"],
        "reg": ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"],
    }
    for p in paths.get(style, paths["bold"]):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def download_song_clip(item: tuple[int, str, str, str]) -> tuple[int, Path]:
    rank, title, artist, _ = item
    out_clip = WORK_DIR / f"raw_{rank:02d}.mp4"
    if out_clip.exists() and out_clip.stat().st_size > 100_000:
        return rank, out_clip

    query = f"{title} {artist.split(',')[0].strip()} Haryanvi official video"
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
        f"*0:35-0:{35 + CLIP_DUR}",
        "--force-keyframes-at-cuts",
        "-o",
        str(out_clip),
        f"ytsearch1:{query}",
    ]
    subprocess.run(cmd, check=True, timeout=65)
    return rank, out_clip


def build_overlay(rank: int, title: str, artist: str, views: str, out_png: Path) -> None:
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Smooth left-to-right gradient so text on left pops while artist video on right shines
    for x in range(1180):
        t = 1.0 - (x / 1180)
        alpha = int(238 * (t ** 1.35))
        d.line((x, 0, x, H), fill=(8, 9, 9, alpha))

    # Subtle bottom & top vignette
    for y in range(160):
        d.line((0, y, W, y), fill=(8, 9, 9, int(130 * (1 - y / 160))))
    for y in range(H - 150, H):
        d.line((0, y, W, y), fill=(8, 9, 9, int(150 * ((y - (H - 150)) / 150))))

    f_top = load_font(30, "bold")
    f_rank = load_font(172, "impact")
    f_title = load_font(104, "impact")
    f_artist = load_font(44, "bold")
    f_views = load_font(26, "reg")
    f_next = load_font(30, "bold")

    # Top header
    d.text((64, 52), "HARYANVI TOP 20", font=f_top, fill=WHITE + (255,))
    rt = "NOV 2026  ·  SURSCOPE"
    rb = d.textbbox((0, 0), rt, font=f_top)
    d.text((W - 64 - (rb[2] - rb[0]), 52), rt, font=f_top, fill=WHITE + (255,))

    # Rank (#20 -> #1)
    d.text((64, 240), f"#{rank}", font=f_rank, fill=LIME + (255,))

    # Song Title (ALL CAPS condensed, up to 2 lines if long)
    t_lines = textwrap.wrap(title.upper(), width=18)[:2]
    ty = 435
    for line in t_lines:
        d.text((66, ty + 3), line, font=f_title, fill=(0, 0, 0, 150))
        d.text((64, ty), line, font=f_title, fill=WHITE + (255,))
        ty += 110

    # Artist Name & Views
    d.text((64, ty + 14), artist, font=f_artist, fill=WHITE + (255,))
    d.text((64, ty + 72), views, font=f_views, fill=LIME + (255,))

    # Progress bar track at bottom-left (animated lime bar drawn in FFmpeg)
    d.rounded_rectangle((64, H - 114, 624, H - 106), radius=4, fill=(255, 255, 255, 190))
    d.text((64, H - 88), f"00:{CLIP_DUR:02d} CLIP  ·  SURSCOPE", font=f_views, fill=MUTED + (255,))

    # Bottom-right UP NEXT
    next_txt = f"UP NEXT   #{rank - 1}" if rank > 1 else "TOP TRACK  ·  #1"
    nb = d.textbbox((0, 0), next_txt, font=f_next)
    d.text((W - 64 - (nb[2] - nb[0]), H - 96), next_txt, font=f_next, fill=WHITE + (255,))

    ov.save(out_png, format="PNG")


def render_segment(rank: int, clip: Path, ov_png: Path, out_seg: Path) -> None:
    fade_out = CLIP_DUR - 0.6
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
        str(ov_png),
        "-filter_complex",
        (
            f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},eq=contrast=1.05:saturation=1.10,fps=30[bg];"
            f"[1:v]format=rgba,fade=t=in:st=0:d=0.35:alpha=1[ov];"
            f"[bg][ov]overlay=0:0:shortest=1,"
            f"drawbox=x=64:y={H - 114}:w='min(560,560*t/{CLIP_DUR})':h=8:color=#c1fa34:t=fill[v];"
            f"[0:a]afade=t=in:st=0:d=0.5,afade=t=out:st={fade_out:.1f}:d=0.6[a]"
        ),
        "-map",
        "[v]",
        "-map",
        "[a]",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-t",
        str(CLIP_DUR),
        str(out_seg),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"Rendered segment #{rank:02d}")


def main() -> int:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    final_mp4 = OUT_DIR / "haryanvi-top-20-nov-2026.mp4"

    print("Downloading 20 official Haryanvi clips...")
    clips: dict[int, Path] = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(download_song_clip, item) for item in SONGS]
        for fut in as_completed(futs):
            rank, path = fut.result()
            clips[rank] = path
            print(f"Downloaded clip #{rank:02d}")

    segs: list[Path] = []
    for rank, title, artist, views in SONGS:
        ov_png = WORK_DIR / f"ov_{rank:02d}.png"
        seg_mp4 = WORK_DIR / f"seg_{rank:02d}.mp4"
        build_overlay(rank, title, artist, views, ov_png)
        render_segment(rank, clips[rank], ov_png, seg_mp4)
        segs.append(seg_mp4)

    concat_txt = WORK_DIR / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{s.name}'" for s in segs) + "\n", encoding="utf-8")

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
        cwd=str(WORK_DIR),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print(f"Created YouTube Top 20 Video: {final_mp4}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

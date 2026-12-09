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
CLIP_DUR = 9  # 9s per song (snappier pacing + lower Content ID risk)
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


def build_intro(out_mp4: Path, dur: float = 4.0) -> None:
    """Render a 4s animated SurScope Equalizer + Title Intro (1920x1080, 30fps, stereo AAC)."""
    fps = 30
    total_frames = int(dur * fps)
    frames_dir = WORK_DIR / "intro_frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    f_brand = load_font(64, "bold")
    f_title = load_font(108, "impact")
    f_sub = load_font(34, "reg")

    for i in range(total_frames):
        t = i / fps
        im = Image.new("RGB", (W, H), (10, 11, 11))
        d = ImageDraw.Draw(im)

        # Subtle expanding radar ring
        ring_r = int(180 + (t / dur) * 260)
        ring_col = (48, 62, 22) if t < 3.2 else (25, 32, 14)
        d.ellipse((W // 2 - ring_r, H // 2 - 140 - ring_r, W // 2 + ring_r, H // 2 - 140 + ring_r), outline=ring_col, width=4)

        # Animated 4-bar equalizer logo centered above title
        import math
        cx, cy = W // 2, H // 2 - 140
        bar_specs = [(-78, 54, LIME, 0.0), (-26, 118, LIME, 1.1), (26, 84, WHITE, 2.2), (78, 140, LIME, 3.3)]
        for bx, base_h, col, phase in bar_specs:
            scale = 0.65 + 0.35 * abs(math.sin(t * 5.5 + phase))
            bh = int(base_h * scale)
            d.rounded_rectangle((cx + bx - 16, cy - bh // 2, cx + bx + 16, cy + bh // 2), radius=16, fill=col)

        # Fade-in title text
        alpha = min(1.0, t / 0.8)
        w_col = (int(252 * alpha), int(252 * alpha), int(252 * alpha))
        l_col = (int(193 * alpha), int(250 * alpha), int(52 * alpha))
        m_col = (int(190 * alpha), int(196 * alpha), int(192 * alpha))

        d.text((W // 2, H // 2 - 15), "SURSCOPE", font=f_brand, fill=l_col, anchor="mm")
        d.text((W // 2, H // 2 + 88), "HARYANVI TOP 20  ·  NOV 2026", font=f_title, fill=w_col, anchor="mm")
        d.text((W // 2, H // 2 + 185), "Ranked by YouTube Views  ·  Official Music Clips", font=f_sub, fill=m_col, anchor="mm")
        im.save(frames_dir / f"f_{i:04d}.png")

    cmd = [
        "ffmpeg", "-y", "-framerate", str(fps),
        "-i", str(frames_dir / "f_%04d.png"),
        "-f", "lavfi", "-i", f"sine=frequency=220:duration=0.35,apad=whole_dur={dur}",
        "-filter_complex", "[1:a]volume=0.12,afade=t=out:st=0.15:d=0.25[a]",
        "-map", "0:v", "-map", "[a]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2", "-t", str(dur),
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def build_outro(out_mp4: Path, dur: float = 5.0) -> None:
    """Render a 5s animated Like, Share & Subscribe Outro (1920x1080, 30fps, stereo AAC)."""
    fps = 30
    total_frames = int(dur * fps)
    frames_dir = WORK_DIR / "outro_frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    f_thanks = load_font(78, "impact")
    f_sub = load_font(34, "reg")
    f_btn = load_font(36, "bold")

    import math
    for i in range(total_frames):
        t = i / fps
        im = Image.new("RGB", (W, H), (10, 11, 11))
        d = ImageDraw.Draw(im)

        # SurScope logo at top-center
        cx, cy = W // 2, 240
        for bx, bh, col in [(-60, 44, LIME), (-20, 96, LIME), (20, 68, WHITE), (60, 116, LIME)]:
            d.rounded_rectangle((cx + bx - 12, cy - bh // 2, cx + bx + 12, cy + bh // 2), radius=12, fill=col)

        d.text((W // 2, 390), "THANKS FOR WATCHING", font=f_thanks, fill=WHITE, anchor="mm")
        d.text((W // 2, 465), "Which track was your #1? Drop it in the comments!", font=f_sub, fill=MUTED, anchor="mm")

        # Animated Like / Share / Subscribe buttons (pulsing highlight sequentially)
        pulse = int((t * 1.4) % 3)
        btns = [
            (W // 2 - 420, "LIKE", 0),
            (W // 2, "SHARE", 1),
            (W // 2 + 420, "SUBSCRIBE", 2),
        ]
        for bx, label, idx in btns:
            active = idx == pulse
            scale = 1.0 + (0.06 * abs(math.sin(t * 6)) if active else 0.0)
            bw, bh = int(340 * scale), int(96 * scale)
            fill_col = (225, 29, 72) if (idx == 2 and active) else (LIME if active else (24, 28, 25))
            txt_col = WHITE if (idx == 2 and active) else ((12, 15, 10) if active else WHITE)
            border_col = LIME if not active else fill_col
            d.rounded_rectangle((bx - bw // 2, 620 - bh // 2, bx + bw // 2, 620 + bh // 2), radius=48, fill=fill_col, outline=border_col, width=3)
            d.text((bx, 620), label, font=f_btn, fill=txt_col, anchor="mm")

        d.text((W // 2, 820), "SURSCOPE  ·  215+ ARTISTS & LIVE MUSIC NEWS", font=f_sub, fill=LIME, anchor="mm")
        im.save(frames_dir / f"f_{i:04d}.png")

    cmd = [
        "ffmpeg", "-y", "-framerate", str(fps),
        "-i", str(frames_dir / "f_%04d.png"),
        "-f", "lavfi", "-i", f"anullsrc=channel_layout=stereo:sample_rate=44100",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-t", str(dur),
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def normalize_asset_clip(src: Path, dst: Path) -> None:
    """Re-encode an uploaded intro/outro MP4 to match segment concat specs (1920x1080, 30fps, stereo AAC)."""
    cmd = [
        "ffmpeg", "-y", "-i", str(src),
        "-vf", f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,fps=30",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
        str(dst),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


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

    intro_mp4 = WORK_DIR / "00_intro.mp4"
    outro_mp4 = WORK_DIR / "99_outro.mp4"
    custom_intro = ROOT / "assets" / "intro.mp4"
    custom_outro = ROOT / "assets" / "outro.mp4"
    if custom_intro.exists():
        print(f"Using custom intro: {custom_intro}")
        normalize_asset_clip(custom_intro, intro_mp4)
    else:
        print("Rendering SurScope Intro animation...")
        build_intro(intro_mp4, dur=4.0)

    if custom_outro.exists():
        print(f"Using custom outro: {custom_outro}")
        normalize_asset_clip(custom_outro, outro_mp4)
    else:
        print("Rendering SurScope Outro animation...")
        build_outro(outro_mp4, dur=5.0)

    segs: list[Path] = [intro_mp4]
    for rank, title, artist, views in SONGS:
        ov_png = WORK_DIR / f"ov_{rank:02d}.png"
        seg_mp4 = WORK_DIR / f"seg_{rank:02d}.mp4"
        build_overlay(rank, title, artist, views, ov_png)
        render_segment(rank, clips[rank], ov_png, seg_mp4)
        segs.append(seg_mp4)
    segs.append(outro_mp4)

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

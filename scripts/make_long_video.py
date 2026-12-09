#!/usr/bin/env python3
"""Automated 5.5-Minute (1920x1080) Dynamic Haryanvi / Punjabi Top 20 YouTube Video Generator.

Alternates between Haryanvi and Punjabi scenes (or accepts --scene), fetches 20
trending/latest tracks from iTunes India Store, downloads 16s official music video
clips via yt-dlp, renders the exact SurScope Top 20 countdown layout + 4s Intro
+ 5s Like/Share/Subscribe Outro = 329 seconds (5 min 29 sec).

Also saves a JSON manifest of all 20 tracks + timestamps for YouTube descriptions.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import textwrap
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output" / "long_videos"

W, H = 1920, 1080
CLIP_DUR = 16  # 4s intro + 20 * 16s (320s) + 5s outro = 329s (5m 29s)
LIME = (193, 250, 52)
WHITE = (252, 252, 252)
MUTED = (210, 215, 212)


def load_font(size: int, style: str = "bold") -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    paths = {
        "impact": [
            "C:/Windows/Fonts/impact.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ],
        "bold": [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ],
        "reg": [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ],
    }
    for p in paths.get(style, paths["bold"]):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


DAILY_THEMES = [
    ("Haryanvi", "HARYANVI FRESH DROPS", ["Haryanvi song 2026", "Haryanvi new song", "Haryanvi hit"]),
    ("Punjabi", "PUNJABI HIP-HOP & TRAP", ["Punjabi hip hop", "Punjabi rap 2026", "Karan Aujla Shubh AP Dhillon"]),
    ("Haryanvi", "HARYANVI RAP & GYM BANGERS", ["Dhanda Nyoliwala Masoom Sharma", "Haryanvi rap", "Haryanvi gym song"]),
    ("Punjabi", "PUNJABI FOLK & MELODIES", ["Satinder Sartaaj Babbu Maan", "Punjabi romantic song", "Punjabi folk"]),
    ("Haryanvi", "HARYANVI VIRAL & DJ HITS", ["Renuka Panwar Sapna Choudhary", "Bintu Pabra Gulzaar Chhaniwala", "Haryanvi DJ song"]),
    ("Punjabi", "PUNJABI NEW RELEASES", ["Punjabi song 2026", "Diljit Dosanjh Arjan Dhillon", "Punjabi pop"]),
    ("Haryanvi", "RISING & HIDDEN GEMS", ["Sumit Parta Hammy Muzic", "new Haryanvi artist", "Haryanvi indie"]),
]


def fetch_top20_tracks(scene: str, queries: list[str] | None = None, skip_titles: set[str] | None = None) -> list[tuple[int, str, str, str]]:
    """Fetch 20 distinct, non-repeating tracks for the given theme from iTunes India Store."""
    if not queries:
        queries = (
            ["Haryanvi song", "Haryanvi rap 2026", "Haryanvi hit"]
            if scene.lower() == "haryanvi"
            else ["Punjabi song", "Punjabi hip hop 2026", "Punjabi hit"]
        )
    skip = {t.lower() for t in (skip_titles or set())}
    pool: list[dict] = []
    seen_titles: set[str] = set()
    for q in queries:
        url = f"https://itunes.apple.com/search?term={urllib.parse.quote(q)}&entity=song&country=IN&limit=50"
        req = urllib.request.Request(url, headers={"User-Agent": "SurScopeBot/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                results = json.loads(resp.read().decode("utf-8")).get("results", [])
        except Exception:
            results = []
        for r in results:
            title = (r.get("trackName") or "").split("(")[0].strip()
            artist = (r.get("artistName") or "").strip()
            rel = (r.get("releaseDate") or "")[:10]
            key = title.lower()
            if not title or not artist or len(title) > 36 or key in seen_titles or key in skip:
                continue
            seen_titles.add(key)
            pool.append({"title": title, "artist": artist, "rel": rel})
        if len(pool) >= 26:
            break

    # Fallback without skip filter if fewer than 20 unique tracks found
    if len(pool) < 20 and skip:
        return fetch_top20_tracks(scene, queries=queries, skip_titles=None)

    pool.sort(key=lambda x: x["rel"], reverse=True)
    top20 = pool[:20]
    countdown: list[tuple[int, str, str, str]] = []
    for idx, item in enumerate(reversed(top20)):
        rank = 20 - idx
        sub = f"Released {item['rel']}" if item["rel"] else f"{scene} Radar"
        countdown.append((rank, item["title"], item["artist"], sub))
    return countdown


def download_song_clip(item: tuple[int, str, str, str], scene: str, work_dir: Path) -> tuple[int, Path]:
    rank, title, artist, _ = item
    out_clip = work_dir / f"raw_{rank:02d}.mp4"
    if out_clip.exists() and out_clip.stat().st_size > 100_000:
        return rank, out_clip

    primary_artist = artist.split(",")[0].split("&")[0].strip()
    query = f"{title} {primary_artist} {scene} official music video"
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
        f"*0:30-0:{30 + CLIP_DUR}",
        "--force-keyframes-at-cuts",
        "-o",
        str(out_clip),
        f"ytsearch1:{query}",
    ]
    subprocess.run(cmd, check=True, timeout=75)
    return rank, out_clip


def build_overlay(rank: int, title: str, artist: str, sub: str, header_label: str, month_lbl: str, out_png: Path) -> None:
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    for x in range(1180):
        t = 1.0 - (x / 1180)
        d.line((x, 0, x, H), fill=(8, 9, 9, int(238 * (t ** 1.35))))
    for y in range(160):
        d.line((0, y, W, y), fill=(8, 9, 9, int(130 * (1 - y / 160))))
    for y in range(H - 150, H):
        d.line((0, y, W, y), fill=(8, 9, 9, int(150 * ((y - (H - 150)) / 150))))

    f_top = load_font(30, "bold")
    f_rank = load_font(172, "impact")
    f_title = load_font(104, "impact")
    f_artist = load_font(44, "bold")
    f_sub = load_font(26, "reg")
    f_next = load_font(30, "bold")

    d.text((64, 52), header_label, font=f_top, fill=WHITE + (255,))
    rt = f"{month_lbl}  ·  SURSCOPE"
    rb = d.textbbox((0, 0), rt, font=f_top)
    d.text((W - 64 - (rb[2] - rb[0]), 52), rt, font=f_top, fill=WHITE + (255,))

    d.text((64, 240), f"#{rank}", font=f_rank, fill=LIME + (255,))

    t_lines = textwrap.wrap(title.upper(), width=18)[:2]
    ty = 435
    for line in t_lines:
        d.text((66, ty + 3), line, font=f_title, fill=(0, 0, 0, 150))
        d.text((64, ty), line, font=f_title, fill=WHITE + (255,))
        ty += 110

    d.text((64, ty + 14), artist[:42], font=f_artist, fill=WHITE + (255,))
    d.text((64, ty + 72), sub, font=f_sub, fill=LIME + (255,))

    d.rounded_rectangle((64, H - 114, 624, H - 106), radius=4, fill=(255, 255, 255, 190))
    d.text((64, H - 88), f"00:{CLIP_DUR:02d} CLIP  ·  SURSCOPE", font=f_sub, fill=MUTED + (255,))

    next_txt = f"UP NEXT   #{rank - 1}" if rank > 1 else "TOP TRACK  ·  #1"
    nb = d.textbbox((0, 0), next_txt, font=f_next)
    d.text((W - 64 - (nb[2] - nb[0]), H - 96), next_txt, font=f_next, fill=WHITE + (255,))

    ov.save(out_png, format="PNG")


def render_segment(rank: int, clip: Path, ov_png: Path, out_seg: Path) -> None:
    fade_out = CLIP_DUR - 0.6
    cmd = [
        "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(clip),
        "-loop", "1", "-i", str(ov_png),
        "-filter_complex",
        (
            f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},eq=contrast=1.05:saturation=1.10,fps=30[bg];"
            f"[1:v]format=rgba,fade=t=in:st=0:d=0.35:alpha=1[ov];"
            f"[bg][ov]overlay=0:0:shortest=1,"
            f"drawbox=x=64:y={H - 114}:w='min(560,560*t/{CLIP_DUR})':h=8:color=#c1fa34:t=fill[v];"
            f"[0:a]afade=t=in:st=0:d=0.5,afade=t=out:st={fade_out:.1f}:d=0.6[a]"
        ),
        "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2", "-t", str(CLIP_DUR),
        str(out_seg),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def build_intro(scene: str, month_lbl: str, work_dir: Path, out_mp4: Path, dur: float = 4.0) -> None:
    custom_intro = ROOT / "assets" / "intro.mp4"
    if custom_intro.exists():
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(custom_intro),
                "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2", str(out_mp4),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        return
    fps = 30
    total_frames = int(dur * fps)
    frames_dir = work_dir / "intro_frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    f_brand, f_title, f_sub = load_font(64, "bold"), load_font(104, "impact"), load_font(34, "reg")

    for i in range(total_frames):
        t = i / fps
        im = Image.new("RGB", (W, H), (10, 11, 11))
        d = ImageDraw.Draw(im)
        ring_r = int(180 + (t / dur) * 260)
        ring_col = (48, 62, 22) if t < 3.2 else (25, 32, 14)
        d.ellipse((W // 2 - ring_r, H // 2 - 140 - ring_r, W // 2 + ring_r, H // 2 - 140 + ring_r), outline=ring_col, width=4)

        cx, cy = W // 2, H // 2 - 140
        for bx, base_h, col, phase in [(-78, 54, LIME, 0.0), (-26, 118, LIME, 1.1), (26, 84, WHITE, 2.2), (78, 140, LIME, 3.3)]:
            bh = int(base_h * (0.65 + 0.35 * abs(math.sin(t * 5.5 + phase))))
            d.rounded_rectangle((cx + bx - 16, cy - bh // 2, cx + bx + 16, cy + bh // 2), radius=16, fill=col)

        alpha = min(1.0, t / 0.8)
        w_col = (int(252 * alpha), int(252 * alpha), int(252 * alpha))
        l_col = (int(193 * alpha), int(250 * alpha), int(52 * alpha))
        m_col = (int(190 * alpha), int(196 * alpha), int(192 * alpha))
        d.text((W // 2, H // 2 - 15), "SURSCOPE", font=f_brand, fill=l_col, anchor="mm")
        d.text((W // 2, H // 2 + 88), f"{scene.upper()} TOP 20  ·  {month_lbl}", font=f_title, fill=w_col, anchor="mm")
        d.text((W // 2, H // 2 + 185), "Official Music Video Countdown  ·  5+ Min Special", font=f_sub, fill=m_col, anchor="mm")
        im.save(frames_dir / f"f_{i:04d}.png")

    subprocess.run(
        [
            "ffmpeg", "-y", "-framerate", str(fps), "-i", str(frames_dir / "f_%04d.png"),
            "-f", "lavfi", "-i", f"sine=frequency=220:duration=0.35,apad=whole_dur={dur}",
            "-filter_complex", "[1:a]volume=0.12,afade=t=out:st=0.15:d=0.25[a]",
            "-map", "0:v", "-map", "[a]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2", "-t", str(dur), str(out_mp4),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def build_outro(work_dir: Path, out_mp4: Path, dur: float = 5.0) -> None:
    custom_outro = ROOT / "assets" / "outro.mp4"
    if custom_outro.exists():
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(custom_outro),
                "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2", str(out_mp4),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        return
    fps = 30
    total_frames = int(dur * fps)
    frames_dir = work_dir / "outro_frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    f_thanks, f_sub, f_btn = load_font(78, "impact"), load_font(34, "reg"), load_font(36, "bold")

    for i in range(total_frames):
        t = i / fps
        im = Image.new("RGB", (W, H), (10, 11, 11))
        d = ImageDraw.Draw(im)
        cx, cy = W // 2, 240
        for bx, bh, col in [(-60, 44, LIME), (-20, 96, LIME), (20, 68, WHITE), (60, 116, LIME)]:
            d.rounded_rectangle((cx + bx - 12, cy - bh // 2, cx + bx + 12, cy + bh // 2), radius=12, fill=col)

        d.text((W // 2, 390), "THANKS FOR WATCHING", font=f_thanks, fill=WHITE, anchor="mm")
        d.text((W // 2, 465), "Which track was your #1? Drop it in the comments!", font=f_sub, fill=MUTED, anchor="mm")

        pulse = int((t * 1.4) % 3)
        for bx, label, idx in [(W // 2 - 420, "LIKE", 0), (W // 2, "SHARE", 1), (W // 2 + 420, "SUBSCRIBE", 2)]:
            active = idx == pulse
            scale = 1.0 + (0.06 * abs(math.sin(t * 6)) if active else 0.0)
            bw, bh = int(340 * scale), int(96 * scale)
            fill_col = (225, 29, 72) if (idx == 2 and active) else (LIME if active else (24, 28, 25))
            txt_col = WHITE if (idx == 2 and active) else ((12, 15, 10) if active else WHITE)
            border_col = LIME if not active else fill_col
            d.rounded_rectangle((bx - bw // 2, 620 - bh // 2, bx + bw // 2, 620 + bh // 2), radius=48, fill=fill_col, outline=border_col, width=3)
            d.text((bx, 620), label, font=f_btn, fill=txt_col, anchor="mm")

        d.text((W // 2, 820), "SURSCOPE.SITE  ·  215+ ARTISTS & LIVE MUSIC NEWS", font=f_sub, fill=LIME, anchor="mm")
        im.save(frames_dir / f"f_{i:04d}.png")

    subprocess.run(
        [
            "ffmpeg", "-y", "-framerate", str(fps), "-i", str(frames_dir / "f_%04d.png"),
            "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-t", str(dur), str(out_mp4),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def generate_daily_long_video(scene: str | None = None) -> tuple[Path, dict]:
    now = datetime.now(timezone.utc)
    theme_scene, theme_label, theme_queries = DAILY_THEMES[now.weekday() % len(DAILY_THEMES)]
    if scene:
        theme_scene = scene
        theme_label = f"{scene.upper()} TOP 20"
    month_lbl = now.strftime("%b %Y").upper()
    date_slug = now.strftime("%Y-%m-%d")

    hist_path = ROOT / "data" / "sent_history.json"
    hist = json.loads(hist_path.read_text(encoding="utf-8")) if hist_path.exists() else {}
    used_tracks = set(hist.get("used_long_tracks", []))

    work_dir = OUT_DIR / f"work_{theme_scene.lower()}_{date_slug}"
    work_dir.mkdir(parents=True, exist_ok=True)
    final_mp4 = OUT_DIR / f"{theme_scene.lower()}-top-20-{date_slug}-1080p.mp4"
    manifest_path = OUT_DIR / f"{theme_scene.lower()}-top-20-{date_slug}.json"

    tracks = fetch_top20_tracks(theme_scene, queries=theme_queries, skip_titles=used_tracks)
    clips: dict[int, Path] = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(download_song_clip, item, theme_scene, work_dir) for item in tracks]
        for fut in as_completed(futs):
            try:
                rank, path = fut.result()
                clips[rank] = path
            except Exception as exc:
                print(f"Clip download skipped: {exc}")

    valid_tracks = [t for t in tracks if t[0] in clips]
    intro_mp4 = work_dir / "00_intro.mp4"
    outro_mp4 = work_dir / "99_outro.mp4"
    build_intro(theme_label, month_lbl, work_dir, intro_mp4, dur=4.0)
    build_outro(work_dir, outro_mp4, dur=5.0)

    segs: list[Path] = [intro_mp4]
    chapters: list[dict] = [{"time": "0:00", "label": f"Intro — {theme_label}"}]
    sec_cursor = 4
    for rank, title, artist, sub in valid_tracks:
        ov_png = work_dir / f"ov_{rank:02d}.png"
        seg_mp4 = work_dir / f"seg_{rank:02d}.mp4"
        build_overlay(rank, title, artist, sub, theme_label, month_lbl, ov_png)
        render_segment(rank, clips[rank], ov_png, seg_mp4)
        segs.append(seg_mp4)
        chapters.append({"time": f"{sec_cursor // 60}:{sec_cursor % 60:02d}", "label": f"#{rank} {title} — {artist}"})
        sec_cursor += CLIP_DUR
    segs.append(outro_mp4)

    concat_txt = work_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{s.name}'" for s in segs) + "\n", encoding="utf-8")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", "-movflags", "+faststart", str(final_mp4)],
        check=True, cwd=str(work_dir), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    used_tracks.update(t[1].lower() for t in valid_tracks)
    hist["used_long_tracks"] = list(used_tracks)[-140:]
    hist_path.write_text(json.dumps(hist, indent=2, ensure_ascii=False), encoding="utf-8")

    manifest = {"scene": theme_scene, "theme": theme_label, "date": date_slug, "duration_sec": sec_cursor + 5, "chapters": chapters}
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return final_mp4, manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate 5.5-min 1080p Haryanvi/Punjabi Top 20 YouTube video.")
    parser.add_argument("--scene", default=None, choices=["Haryanvi", "Punjabi"], help="Scene to render")
    args = parser.parse_args()
    mp4, manifest = generate_daily_long_video(scene=args.scene)
    print(f"Created 5.5-min Long Video ({manifest['duration_sec']}s): {mp4}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

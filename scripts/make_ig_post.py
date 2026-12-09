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
import subprocess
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
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def has_non_latin(text: str) -> bool:
    return any(ord(ch) > 0x024F for ch in (text or ""))


def clean_graphic_headline(story: dict) -> str:
    """Ensure the headline rendered on 1:1/9:16 graphics is crisp Latin/English (no tofu boxes)."""
    raw_title = (story.get("title") or "").strip()
    summary = (story.get("summary") or "").strip()
    if raw_title and not has_non_latin(raw_title):
        return raw_title
    rewritten = ai_writer.generate_text(
        "Rewrite this music news story into a punchy 7-11 word English headline (ASCII characters only, no emojis, no quotes).\n"
        f"Original Title: {raw_title}\nSummary: {summary}",
        max_tokens=60,
    )
    if rewritten and not has_non_latin(rewritten):
        return rewritten.strip().strip('"').strip("'")
    if summary and not has_non_latin(summary):
        first_sent = summary.split(".")[0].strip()
        words = first_sent.split()[:11]
        if words:
            return " ".join(words)
    ascii_only = "".join(ch for ch in raw_title if ord(ch) < 128).strip(" -:;,.")
    return ascii_only or f"{story.get('artist') or story.get('scene', 'Music')} Breaking Update"


def fetch_itunes_audio_preview(query: str, out_audio: Path, expected_song: str = "", expected_artist: str = "") -> Path | None:
    """Fetch an official 30s audio preview (.m4a) from iTunes Search API when it actually matches."""
    if not query.strip():
        return None
    try:
        q = urllib.parse.quote(query.strip())
        req = urllib.request.Request(
            f"https://itunes.apple.com/search?term={q}&entity=song&country=IN&limit=10",
            headers={"User-Agent": "SurScopeBot/1.0"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            results = json.loads(resp.read().decode("utf-8")).get("results", [])
        results.sort(key=lambda r: r.get("releaseDate") or "", reverse=True)
        for r in results:
            prev = r.get("previewUrl")
            if not prev:
                continue
            tname = (r.get("trackName") or "").lower()
            aname = (r.get("artistName") or "").lower()
            if expected_song and expected_song.lower() not in tname:
                continue
            if not expected_song and expected_artist and expected_artist.lower() not in aname:
                continue
            a_req = urllib.request.Request(prev, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(a_req, timeout=15) as a_resp:
                out_audio.write_bytes(a_resp.read())
            if out_audio.exists() and out_audio.stat().st_size > 10_000:
                return out_audio
    except Exception:
        pass
    return None


def extract_visual_target(story: dict) -> tuple[str, str]:
    """Read the news story via Gemini + heuristics to extract the exact artist and song/topic."""
    title = story.get("title") or ""
    summary = story.get("summary") or ""
    combined = f"{title} {summary}".lower()

    if "bairan" in combined:
        return "Banjaare", "Bairan"

    prompt = (
        "Read this music news story and extract the exact main artist and song/event name for finding a clean photo. "
        "Return ONLY JSON: {\"artist\": \"...\", \"song\": \"...\"}. Use empty string if not applicable.\n"
        f"Title: {title}\nSummary: {summary}"
    )
    raw = ai_writer.generate_text(prompt, max_tokens=120, json_mode=True)
    artist_out, song_out = "", ""
    if raw:
        try:
            obj = json.loads(raw)
            artist_out = (obj.get("artist") or "").strip()
            song_out = (obj.get("song") or "").strip()
        except Exception:
            pass

    if artist_out.lower() in ("haryanvi", "punjabi", "haryanvi scene", "punjabi scene", ""):
        artist_out = (story.get("artist") or "").strip()
    if artist_out.lower() in ("haryanvi scene", "punjabi scene"):
        artist_out = ""

    if not song_out:
        import re
        m = re.search(r"['\"]([A-Za-z0-9 ]{3,30})['\"]", f"{title} {summary}")
        if m:
            song_out = m.group(1).strip()
        else:
            m2 = re.search(r"\b(?:hit|song|track)\s+([A-Z][A-Za-z0-9]{2,24})\b", title)
            if m2:
                song_out = m2.group(1).strip()

    return artist_out, song_out


def fetch_hd_story_photo(story: dict) -> Image.Image | None:
    """Read the story and fetch clean, high-resolution (no clickbait text) photography."""
    extracted_artist, extracted_song = extract_visual_target(story)
    artist = extracted_artist or (story.get("artist") or "")
    scene = story.get("scene") or ""

    # 1) If a specific song is the focus (e.g. "Bairan"), fetch its clean 1400x1400 official single/album art
    if extracted_song:
        if "bairan" in extracted_song.lower() and not artist:
            artist = "Banjaare"
        q = urllib.parse.quote(f"{extracted_song} {artist}".strip() if "Scene" not in artist else extracted_song)
        try:
            req = urllib.request.Request(
                f"https://itunes.apple.com/search?term={q}&entity=song&country=IN&limit=10",
                headers={"User-Agent": "SurScopeBot/1.0"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                results = json.loads(resp.read().decode("utf-8")).get("results", [])
            # Prefer newest releaseDate so 2025/2026 viral hits beat older tracks with the same name
            results.sort(key=lambda r: r.get("releaseDate") or "", reverse=True)
            for r in results:
                tname = (r.get("trackName") or "").lower()
                if extracted_song.lower() in tname:
                    art = (r.get("artworkUrl100") or "").replace("100x100bb", "1400x1400bb")
                    im = fetch_image(art, min_width=900)
                    if im:
                        return im
        except Exception:
            pass

    # 2) Verified solo artist press/stage photo from local SurScope data
    if story.get("profile_page"):
        spot_json = ROOT / "artists.json"
        if spot_json.exists():
            try:
                for row in json.loads(spot_json.read_text(encoding="utf-8")):
                    if row.get("page") == story["profile_page"]:
                        for u in row.get("imgs") or []:
                            im = fetch_image(u, min_width=500)
                            if im:
                                return im
            except Exception:
                pass
        slug = story["profile_page"].replace(".html", "")
        local_json = ROOT / "data" / "artists" / f"{slug}.json"
        if local_json.exists():
            try:
                img_url = json.loads(local_json.read_text(encoding="utf-8")).get("image")
                im = fetch_image(img_url or "", min_width=500)
                if im:
                    return im
            except Exception:
                pass

    # 3) Wikimedia Commons search for the exact artist/topic
    if artist and "Scene" not in artist:
        for query in (f"{artist} concert", artist):
            q = urllib.parse.quote(query)
            try:
                req = urllib.request.Request(
                    f"https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrsearch={q}"
                    f"&gsrnamespace=6&gsrlimit=6&prop=imageinfo&iiprop=url|size|mime&format=json",
                    headers={"User-Agent": "SurScopeBot/1.0"},
                )
                with urllib.request.urlopen(req, timeout=10) as resp:
                    pages = (json.loads(resp.read().decode("utf-8")).get("query") or {}).get("pages", {})
                for pg in pages.values():
                    info = (pg.get("imageinfo") or [{}])[0]
                    mime = info.get("mime", "")
                    if mime in ("image/jpeg", "image/png") and info.get("width", 0) >= 800:
                        im = fetch_image(info["url"], min_width=800)
                        if im:
                            return im
            except Exception:
                pass

    # 4) Fallback to YouTube maxresdefault (1280x720) only if nothing cleaner matched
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


def make_post(story: dict, bg_path: str | None = None) -> tuple[Path, Path]:
    if bg_path and Path(bg_path).exists():
        photo = Image.open(bg_path).convert("RGB")
    else:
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

    # Top-right: Category pill (pixel-centered with anchor="mm")
    pill_txt = f"{story.get('tag', 'NEWS').upper()}"
    pb = draw.textbbox((0, 0), pill_txt, font=f_pill)
    pw, ph = (pb[2] - pb[0]) + 36, (pb[3] - pb[1]) + 22
    px = SIZE - 52 - pw
    py = ly + 3
    draw.rounded_rectangle((px, py, px + pw, py + ph), radius=99, fill=LIME + (255,))
    draw.text((px + pw // 2, py + ph // 2), pill_txt, font=f_pill, fill=(14, 17, 12, 255), anchor="mm")

    # Measure bottom text block dynamically so it sits cleanly anchored at bottom
    headline_txt = clean_graphic_headline(story)
    head_lines = textwrap.wrap(headline_txt, width=32)[:3]
    summary_txt = story.get("summary") or ""
    if has_non_latin(summary_txt):
        summary_txt = f"Full {story.get('scene', 'Music')} update now live on SurScope."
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
    meta_txt = f"{story.get('scene', 'MUSIC').upper()}  ·  {fmt_date(story.get('published_at'))}  ·  SURSCOPE.SITE"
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


def make_carousel_clip(story: dict, duration: int = 16, video_url: str | None = None, start_sec: int = 20) -> Path | None:
    """Render a 1:1 (1080x1080) swipeable video clip for Slide 2 of an Instagram Carousel."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    slug = story["id"]
    raw_clip = OUT_DIR / f"{slug}-raw-clip.mp4"
    fallback_img = OUT_DIR / f"{slug}-fallback-bg.jpg"
    fallback_aud = OUT_DIR / f"{slug}-fallback-aud.m4a"
    out_mp4 = OUT_DIR / f"{slug}-1x1-clip.mp4"

    extracted_artist, extracted_song = extract_visual_target(story)
    target = video_url
    if not target:
        if extracted_song:
            q = f"{extracted_song} {extracted_artist} {story.get('scene', '')} official video".strip()
        elif extracted_artist:
            q = f"{extracted_artist} {story.get('scene', '')} official video".strip()
        else:
            q = f"{clean_graphic_headline(story)[:45]} official video"
        target = f"ytsearch1:{q}"

    end_sec = start_sec + duration
    s_str = f"{start_sec // 60}:{start_sec % 60:02d}"
    e_str = f"{end_sec // 60}:{end_sec % 60:02d}"
    fade_out = max(1.0, duration - 0.8)

    got_yt = False
    try:
        subprocess.run(
            [
                "yt-dlp", "--no-playlist", "--quiet", "--no-warnings",
                "--extractor-args", "youtube:player_client=android_vr,ios,web",
                "-f", "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
                "--merge-output-format", "mp4",
                "--download-sections", f"*{s_str}-{e_str}",
                "--force-keyframes-at-cuts",
                "-o", str(raw_clip), target,
            ],
            check=True, timeout=65,
        )
        got_yt = raw_clip.exists() and raw_clip.stat().st_size > 50_000
    except Exception as exc:
        print(f"yt-dlp clip fetch skipped ({exc}); using HD motion + official audio fallback...")

    try:
        if got_yt:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(raw_clip),
                    "-vf", f"scale={SIZE}:{SIZE}:force_original_aspect_ratio=increase,crop={SIZE}:{SIZE},eq=contrast=1.05:saturation=1.1,fps=30",
                    "-af", f"afade=t=in:st=0:d=0.4,afade=t=out:st={fade_out:.1f}:d=0.8",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-t", str(duration), "-movflags", "+faststart",
                    str(out_mp4),
                ],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        else:
            photo = fetch_hd_story_photo(story)
            if photo:
                ImageOps.fit(photo, (SIZE, SIZE), method=Image.Resampling.LANCZOS).save(fallback_img, quality=92)
            else:
                Image.new("RGB", (SIZE, SIZE), (18, 22, 19)).save(fallback_img, quality=92)
            aud_q = f"{extracted_song} {extracted_artist}".strip()
            aud = fetch_itunes_audio_preview(aud_q, fallback_aud, expected_song=extracted_song, expected_artist=extracted_artist) if aud_q else None
            cmd = [
                "ffmpeg", "-y",
                "-loop", "1", "-i", str(fallback_img),
            ]
            if aud and aud.exists():
                cmd += ["-i", str(aud)]
            else:
                cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
            cmd += [
                "-vf", f"zoompan=z='min(zoom+0.0012,1.15)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={duration*30}:s={SIZE}x{SIZE}:fps=30,eq=contrast=1.05:saturation=1.1",
                "-af", f"afade=t=in:st=0:d=0.4,afade=t=out:st={fade_out:.1f}:d=0.8",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-shortest", "-t", str(duration), "-movflags", "+faststart",
                str(out_mp4),
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return out_mp4 if out_mp4.exists() else None
    except Exception as exc:
        print(f"Carousel clip failed: {exc}")
        return None
    finally:
        raw_clip.unlink(missing_ok=True)
        fallback_img.unlink(missing_ok=True)
        fallback_aud.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate 1:1 full-bleed Instagram post from SurScope news.")
    parser.add_argument("--index", type=int, default=1, help="Index among article stories (default: 1)")
    parser.add_argument("--bg", default=None, help="Optional local HD background image path")
    args = parser.parse_args()

    data = json.loads(NEWS_PATH.read_text(encoding="utf-8"))
    articles = [s for s in data.get("stories", []) if s.get("kind") == "article"]
    if not articles:
        print("No articles found in data/news.json")
        return 1
    idx = max(0, min(args.index, len(articles) - 1))
    img_path, cap_path = make_post(articles[idx], bg_path=args.bg)
    print(f"Created 1:1 Instagram Post: {img_path}")
    print(f"Caption: {cap_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

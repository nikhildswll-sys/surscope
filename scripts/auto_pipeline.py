#!/usr/bin/env python3
"""Master 30-minute automation pipeline for SurScope.

1. Discovers new Haryanvi & Punjabi artists + full profiles + #money Revenue Models
2. Updates industry news & artist drops (data/news.json)
3. When --deliver is passed:
   - Picks next unsent story -> generates 1:1 IG Post + Caption -> sends to Telegram
   - Generates 9:16 Reel + Caption -> sends to Telegram
   - Once per day -> generates 1080p Long Video + YouTube Title/Desc/Tags -> sends to Telegram
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HISTORY_PATH = ROOT / "data" / "sent_history.json"
sys.path.insert(0, str(ROOT / "scripts"))

import add_revenue_models  # noqa: E402
import ai_writer  # noqa: E402
import discover_artists  # noqa: E402
import fetch_news  # noqa: E402
import make_ig_post  # noqa: E402
import make_long_video  # noqa: E402
import make_short  # noqa: E402
import send_to_phone  # noqa: E402


def load_history() -> dict:
    if HISTORY_PATH.exists():
        try:
            return json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {"sent_story_ids": [], "sent_topics": [], "last_long_video_date": ""}


STOP_WORDS = {
    "with", "from", "that", "this", "have", "been", "will", "into", "over", "after",
    "about", "their", "they", "what", "when", "where", "which", "while", "more", "than",
    "haryanvi", "punjabi", "music", "song", "songs", "singer", "artist", "news", "latest",
    "video", "official", "audio", "surscope", "story", "update", "industry", "scene",
}


def topic_tokens(story: dict) -> set[str]:
    text = f"{story.get('title', '')} {story.get('summary', '')} {story.get('artist', '')}".lower()
    words = set(re.findall(r"[a-z]{4,}", text))
    return words - STOP_WORDS


def is_duplicate_topic(story: dict, seen_token_sets: list[set[str]]) -> bool:
    cand = topic_tokens(story)
    if not cand:
        return False
    for prev in seen_token_sets:
        overlap = cand & prev
        if len(overlap) >= 3 or (len(overlap) >= 2 and any(k in overlap for k in ("russia", "sarpanch", "jail", "prison", "arrest", "ban", "controversy"))):
            return True
    return False


def save_history(hist: dict) -> None:
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_PATH.write_text(json.dumps(hist, indent=2, ensure_ascii=False), encoding="utf-8")


def send_file_to_tg(file_path: Path, caption: str) -> None:
    env = send_to_phone.load_env()
    bot_token = env.get("TG_BOT_TOKEN")
    chat_id = env.get("TG_CHAT_ID")
    api_id = env.get("TG_API_ID")
    api_hash = env.get("TG_API_HASH")
    if not bot_token or not chat_id:
        print("Telegram credentials missing; skipping delivery.")
        return
    if api_id and api_hash:
        try:
            import asyncio
            asyncio.run(send_to_phone.send_via_mtproto(file_path, caption[:1024], int(api_id), api_hash, bot_token, chat_id))
            return
        except Exception as exc:
            print(f"MTProto failed ({exc}), trying Bot API...")
    send_to_phone.send_via_bot_api(file_path, caption[:1024], bot_token, chat_id)


def send_text_to_tg(text: str) -> None:
    import urllib.parse
    import urllib.request

    env = send_to_phone.load_env()
    bot_token = env.get("TG_BOT_TOKEN")
    chat_id = env.get("TG_CHAT_ID")
    if not bot_token or not chat_id:
        return
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": text[:4096]}).encode("utf-8")
    req = urllib.request.Request(f"https://api.telegram.org/bot{bot_token}/sendMessage", data=data, method="POST")
    with urllib.request.urlopen(req, timeout=20):
        pass


def deliver_content(stories: list[dict], force_long: bool = False) -> None:
    hist = load_history()
    sent_ids = set(hist.get("sent_story_ids", []))
    seen_topics = [set(t) for t in hist.get("sent_topics", []) if isinstance(t, list)]
    for s in stories:
        if s.get("id") in sent_ids:
            seen_topics.append(topic_tokens(s))

    articles = [s for s in stories if s.get("kind") == "article"] or stories
    target = next(
        (s for s in articles if s["id"] not in sent_ids and not is_duplicate_topic(s, seen_topics)),
        None,
    )
    if not target:
        target = next((s for s in articles if s["id"] not in sent_ids), articles[0] if articles else None)
    if not target:
        return

    # 1) 1:1 Instagram Carousel Pack (Slide 1: 1:1 Post + Slide 2: 1:1 Video Clip) + Caption
    try:
        ig_img, ig_cap_path = make_ig_post.make_post(target)
        ig_cap = ig_cap_path.read_text(encoding="utf-8")
        send_file_to_tg(ig_img, f"📸 INSTAGRAM CAROUSEL SLIDE 1 (1:1 POST)\n\n{ig_cap}")
        ig_clip = make_ig_post.make_carousel_clip(target, duration=16)
        if ig_clip and ig_clip.exists():
            send_file_to_tg(ig_clip, f"🎞️ INSTAGRAM CAROUSEL SLIDE 2 (1:1 SWIPE CLIP)\n\n{make_ig_post.clean_graphic_headline(target)}")
    except Exception as exc:
        print(f"IG post delivery failed: {exc}")

    # 2) 9:16 Reel / Short + Caption
    try:
        reel_mp4 = make_short.make_short(target, duration=20)
        headline_en = make_ig_post.clean_graphic_headline(target)
        reel_cap = ai_writer.generate_text(
            f"Write a short catchy Instagram Reel & YouTube Shorts caption with 6 hashtags for:\n{headline_en}\n{target.get('summary','')}",
            max_tokens=220,
        ) or f"{headline_en}\n\n#SurScope #{target.get('scene','Music')}Music #Reels #Shorts"
        send_file_to_tg(reel_mp4, f"🎬 REEL / SHORT (9:16)\n\n{reel_cap}")
    except Exception as exc:
        print(f"Reel delivery failed: {exc}")

    sent_ids.add(target["id"])
    hist["sent_story_ids"] = list(sent_ids)[-100:]
    seen_topics.append(topic_tokens(target))
    hist["sent_topics"] = [sorted(t) for t in seen_topics[-40:]]

    # 3) Daily 5.5-min 1080p Top 20 Long Video + YouTube Title, Description & Tags
    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if force_long or hist.get("last_long_video_date") != today_utc:
        try:
            long_mp4, manifest = make_long_video.generate_daily_long_video()
            chapters_txt = "\n".join(f"{c['time']} {c['label']}" for c in manifest.get("chapters", []))
            scene = manifest.get("scene", "Haryanvi")
            yt_meta = ai_writer.generate_text(
                f"Generate YouTube SEO metadata for a 5.5-minute 1080p {scene} Top 20 Countdown video.\n"
                "Format clearly with:\nTITLE: ...\nDESCRIPTION: (3 lines intro + keep these exact timestamps + Fair Use credit disclaimer)\n"
                f"TIMESTAMPS:\n{chapters_txt}\nTAGS: (18 comma-separated tags)",
                max_tokens=700,
            ) or (
                f"TITLE: {scene} Top 20 Songs | Latest Countdown ({manifest['date']}) | SurScope\n\n"
                f"DESCRIPTION:\nThe biggest {scene} tracks right now ranked in our 5+ minute SurScope countdown.\n\n"
                f"Chapters:\n{chapters_txt}\n\nAll clips credited to their respective artists & labels under Fair Use.\n\n"
                f"TAGS: {scene} Top 20, {scene} Songs 2026, SurScope, New {scene} Songs, Top 20 Music Countdown"
            )
            send_file_to_tg(long_mp4, f"🎥 DAILY 5.5-MIN 1080p {scene.upper()} TOP 20 (Metadata in next message)")
            send_text_to_tg(f"📝 YOUTUBE UPLOAD METADATA\n\n{yt_meta}")
            hist["last_long_video_date"] = today_utc
        except Exception as exc:
            print(f"Daily long video delivery failed: {exc}")

    save_history(hist)


def main() -> int:
    parser = argparse.ArgumentParser(description="SurScope 30-min automation pipeline.")
    parser.add_argument("--deliver", action="store_true", help="Also generate & send Post, Reel, and daily Long Video to Telegram")
    parser.add_argument("--force-long", action="store_true", help="Force sending daily Long Video now")
    args = parser.parse_args()

    print("=== [1/3] Discovering new Haryanvi & Punjabi artists ===")
    discover_artists.main()

    print("=== [2/3] Verifying #money Revenue Models ===")
    add_revenue_models.main()

    print("=== [3/3] Updating industry news & artist drops ===")
    payload = fetch_news.build_news()
    fetch_news.NEWS_OUT.parent.mkdir(parents=True, exist_ok=True)
    fetch_news.NEWS_OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {payload['count']} stories to {fetch_news.NEWS_OUT}")

    if args.deliver:
        print("=== [4/4] Delivering Post, Reel & Daily Long Video to Telegram ===")
        deliver_content(payload.get("stories", []), force_long=args.force_long)

    return 0


if __name__ == "__main__":
    sys.exit(main())

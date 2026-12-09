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
    return {"sent_story_ids": [], "last_long_video_date": ""}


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
    articles = [s for s in stories if s.get("kind") == "article"] or stories
    target = next((s for s in articles if s["id"] not in sent_ids), articles[0] if articles else None)
    if not target:
        return

    # 1) 1:1 Instagram Post + Caption
    try:
        ig_img, ig_cap_path = make_ig_post.make_post(target)
        ig_cap = ig_cap_path.read_text(encoding="utf-8")
        send_file_to_tg(ig_img, f"📸 INSTAGRAM 1:1 POST\n\n{ig_cap}")
    except Exception as exc:
        print(f"IG post delivery failed: {exc}")

    # 2) 9:16 Reel / Short + Caption
    try:
        reel_mp4 = make_short.make_short(target, duration=20)
        reel_cap = ai_writer.generate_text(
            f"Write a short catchy Instagram Reel & YouTube Shorts caption with 6 hashtags for:\n{target['title']}\n{target.get('summary','')}",
            max_tokens=220,
        ) or f"{target['title']}\n\n#SurScope #{target.get('scene','Music')}Music #Reels #Shorts"
        send_file_to_tg(reel_mp4, f"🎬 REEL / SHORT (9:16)\n\n{reel_cap}")
    except Exception as exc:
        print(f"Reel delivery failed: {exc}")

    sent_ids.add(target["id"])
    hist["sent_story_ids"] = list(sent_ids)[-100:]

    # 3) Daily 1080p Long Video + YouTube Title, Description & Tags
    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if force_long or hist.get("last_long_video_date") != today_utc:
        try:
            long_mp4 = ROOT / "output" / "long_videos" / "dhanda-nyoliwala-deep-dive-1080p.mp4"
            if not long_mp4.exists():
                make_long_video.main()
            if long_mp4.exists():
                yt_meta = ai_writer.generate_text(
                    "Generate YouTube metadata for a 1080p music documentary video about Dhanda Nyoliwala's 2026 rise (Bipolar, Full Set, No Favours). "
                    "Format clearly with:\nTITLE: ...\nDESCRIPTION: (3-4 lines + timestamps 0:00 Intro, 0:15 Roots, 0:30 Numbers + Fair Use disclaimer)\nTAGS: (15 comma-separated tags)",
                    max_tokens=450,
                ) or (
                    "TITLE: How Dhanda Nyoliwala Took Over Haryanvi Rap in 2026 | SurScope\n"
                    "DESCRIPTION: Breaking down Dhanda Nyoliwala's 2026 run across Bipolar, Full Set, and No Favours.\n"
                    "TAGS: Dhanda Nyoliwala, Haryanvi Rap, Full Set, Bipolar, SurScope, Haryanvi Songs 2026"
                )
                send_file_to_tg(long_mp4, "🎥 DAILY 1080p YOUTUBE LONG VIDEO (Metadata in next message)")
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

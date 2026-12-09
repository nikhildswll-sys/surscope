#!/usr/bin/env python3
"""Send SurScope Reels, Long Videos, and Instagram Posts directly to your phone via Telegram.

Supports:
  - MTProto via Telethon (up to 2 GB files) when TG_API_ID & TG_API_HASH are set
  - Standard Bot API fallback (up to 50 MB files) when only TG_BOT_TOKEN & TG_CHAT_ID are set

Usage:
  python scripts/send_to_phone.py output/reels/dhanda-full-set-music-reel.mp4 --caption "Dhanda Nyoliwala - Full Set"
"""

from __future__ import annotations

import argparse
import asyncio
import mimetypes
import os
import sys
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env() -> dict[str, str]:
    env = dict(os.environ)
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env.setdefault(k.strip(), v.strip())
    return env


async def send_via_mtproto(file_path: Path, caption: str, api_id: int, api_hash: str, bot_token: str, chat_id: int | str) -> None:
    from telethon import TelegramClient  # type: ignore

    session_path = ROOT / "output" / "surscope_bot"
    session_path.parent.mkdir(parents=True, exist_ok=True)
    client = TelegramClient(str(session_path), api_id, api_hash)
    await client.start(bot_token=bot_token)
    last_pct = [-1]

    def on_progress(sent: int, total: int) -> None:
        pct = int(sent * 100 / max(1, total))
        if pct >= last_pct[0] + 20 or pct == 100:
            last_pct[0] = pct
            print(f"Uploading via MTProto: {pct}%", flush=True)

    try:
        target = int(chat_id) if str(chat_id).lstrip("-").isdigit() else chat_id
        await client.send_file(
            target,
            str(file_path),
            caption=caption,
            supports_streaming=True,
            part_size_kb=512,
            progress_callback=on_progress,
        )
        print(f"Sent via MTProto (up to 2GB supported): {file_path.name}")
    finally:
        await client.disconnect()


def send_via_bot_api(file_path: Path, caption: str, bot_token: str, chat_id: str) -> None:
    is_video = file_path.suffix.lower() in {".mp4", ".mov", ".mkv"}
    endpoint = "sendVideo" if is_video else "sendPhoto" if file_path.suffix.lower() in {".png", ".jpg", ".jpeg"} else "sendDocument"
    field = "video" if is_video else "photo" if endpoint == "sendPhoto" else "document"

    boundary = f"----SurScope{uuid.uuid4().hex}"
    mime = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
    parts: list[bytes] = []

    for k, v in (("chat_id", str(chat_id)), ("caption", caption), ("supports_streaming", "true")):
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf-8"))

    parts.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{file_path.name}\"\r\n"
        f"Content-Type: {mime}\r\n\r\n".encode("utf-8")
    )
    parts.append(file_path.read_bytes())
    parts.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)

    url = f"https://api.telegram.org/bot{bot_token}/{endpoint}"
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        print(f"Sent via Telegram Bot API ({resp.status}): {file_path.name}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Send generated media to phone via Telegram (MTProto / Bot API).")
    parser.add_argument("file", help="Path to MP4/PNG/JPG file")
    parser.add_argument("--caption", default="SurScope Auto-Render", help="Caption text")
    args = parser.parse_args()

    fp = Path(args.file)
    if not fp.exists():
        print(f"File not found: {fp}")
        return 1

    env = load_env()
    bot_token = env.get("TG_BOT_TOKEN")
    chat_id = env.get("TG_CHAT_ID")
    api_id = env.get("TG_API_ID")
    api_hash = env.get("TG_API_HASH")

    if not bot_token or not chat_id:
        print("Missing TG_BOT_TOKEN or TG_CHAT_ID in .env or environment.")
        return 1

    if api_id and api_hash:
        try:
            asyncio.run(send_via_mtproto(fp, args.caption, int(api_id), api_hash, bot_token, chat_id))
            return 0
        except ImportError:
            print("Telethon not installed (run: pip install telethon); falling back to Bot API.")

    size_mb = fp.stat().st_size / (1024 * 1024)
    if size_mb > 49.5:
        print(f"File is {size_mb:.1f} MB (>50 MB Bot API limit). Install telethon + set TG_API_ID & TG_API_HASH for MTProto.")
        return 1

    send_via_bot_api(fp, args.caption, bot_token, chat_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())

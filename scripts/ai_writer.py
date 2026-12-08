#!/usr/bin/env python3
"""Lightweight Gemini REST helper for SurScope (zero external dependencies).

Reads GEMINI_API_KEY from environment or local .env (gitignored).
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS = ("gemini-3.5-flash-lite", "gemini-3.5-flash")


def get_api_key() -> str | None:
    key = os.environ.get("GEMINI_API_KEY")
    if key:
        return key.strip()
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("GEMINI_API_KEY="):
                return line.split("=", 1)[1].strip()
    return None


def generate_text(prompt: str, max_tokens: int = 220) -> str | None:
    """Call Gemini generateContent REST API; returns None on error/missing key."""
    key = get_api_key()
    if not key:
        return None

    payload = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.4, "maxOutputTokens": max(256, max_tokens)},
        }
    ).encode("utf-8")

    for model in MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            candidates = data.get("candidates") or []
            if candidates:
                parts = candidates[0].get("content", {}).get("parts") or []
                text = "".join(p.get("text", "") for p in parts).strip()
                if text:
                    return text
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError):
            continue
    return None


def rewrite_news_batch(items: list[dict]) -> list[dict]:
    """Generate crisp, original 2-line SurScope news summaries for a batch of items."""
    if not items or not get_api_key():
        return items

    brief_list = [
        {
            "id": it["id"],
            "title": it["title"],
            "artist": it["artist"],
            "scene": it["scene"],
            "kind": it["kind"],
            "source": it["source"],
            "views": it.get("views"),
            "raw_summary": it.get("summary", ""),
        }
        for it in items
    ]
    prompt = (
        "You are an editor for SurScope, an Indian music news & research publication covering Punjabi and Haryanvi music. "
        "For each item in the JSON array below, write a crisp, factual, original 1-2 sentence news summary (max 32 words) "
        "based ONLY on the provided facts (do not invent dates, numbers, or claims). "
        "Return ONLY a valid JSON object mapping each item's `id` to its rewritten summary string.\n\n"
        + json.dumps(brief_list, ensure_ascii=False)
    )
    raw = generate_text(prompt, max_tokens=1600)
    if not raw:
        return items

    # Strip optional markdown code fences
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        mapping = json.loads(raw)
    except json.JSONDecodeError:
        return items

    if isinstance(mapping, dict):
        for it in items:
            if isinstance(mapping.get(it["id"]), str) and mapping[it["id"]].strip():
                it["summary"] = mapping[it["id"]].strip()
    return items


if __name__ == "__main__":
    out = generate_text("Reply with exactly: GEMINI_OK", max_tokens=20)
    print("Gemini test:", out or "FAILED")

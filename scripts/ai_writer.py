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


def generate_text(prompt: str, max_tokens: int = 220, json_mode: bool = False) -> str | None:
    """Call Gemini generateContent REST API; returns None on error/missing key."""
    key = get_api_key()
    if not key:
        return None

    gen_cfg: dict = {"temperature": 0.4, "maxOutputTokens": max(256, max_tokens)}
    if json_mode:
        gen_cfg["responseMimeType"] = "application/json"

    payload = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": gen_cfg,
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


def _rewrite_chunk(items: list[dict]) -> None:
    brief_list = [
        {
            "id": it["id"],
            "title": it["title"],
            "artist": it["artist"],
            "scene": it["scene"],
            "kind": it["kind"],
            "views": it.get("views"),
        }
        for it in items
    ]
    prompt = (
        "You are a senior music journalist at SurScope (covering Punjabi and Haryanvi music). "
        "For each item in the JSON array below, write an ORIGINAL SurScope news report so readers stay on SurScope. "
        "Return a JSON object mapping `id` -> {\"summary\": \"...\", \"category\": \"...\", \"paragraphs\": [\"p1\", \"p2\", \"p3\"]}.\n"
        "Rules:\n"
        "- `summary`: 1-2 crisp sentences (20-30 words) for the news card.\n"
        "- `category`: Pick ONE of: Charts & Viral, Concerts & Tours, New Release, Industry, Spotlight.\n"
        "- `paragraphs`: Array of 3 journalistic paragraphs (total ~90-120 words) expanding on the headline and Punjabi/Haryanvi music context.\n"
        "Return ONLY valid JSON.\n\n"
        + json.dumps(brief_list, ensure_ascii=False)
    )
    raw = generate_text(prompt, max_tokens=3200, json_mode=True)
    if not raw:
        return

    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        mapping = json.loads(raw)
    except json.JSONDecodeError:
        return

    if isinstance(mapping, dict):
        for it in items:
            val = mapping.get(it["id"])
            if isinstance(val, dict):
                if isinstance(val.get("summary"), str) and val["summary"].strip():
                    it["summary"] = val["summary"].strip()
                if isinstance(val.get("category"), str) and val["category"].strip():
                    it["tag"] = val["category"].strip()
                if isinstance(val.get("paragraphs"), list) and val["paragraphs"]:
                    it["article_paragraphs"] = [str(p).strip() for p in val["paragraphs"] if str(p).strip()]
            elif isinstance(val, str) and val.strip():
                it["summary"] = val.strip()


def rewrite_news_batch(items: list[dict]) -> list[dict]:
    """Generate crisp summaries, categories, and full 3-paragraph SurScope news articles in small chunks."""
    if not items or not get_api_key():
        return items
    for i in range(0, len(items), 4):
        _rewrite_chunk(items[i : i + 4])
    # Retry any article that still lacks paragraphs individually
    for it in items:
        if it.get("kind") == "article" and not it.get("article_paragraphs"):
            _rewrite_chunk([it])
    return items


if __name__ == "__main__":
    out = generate_text("Reply with exactly: GEMINI_OK", max_tokens=20)
    print("Gemini test:", out or "FAILED")

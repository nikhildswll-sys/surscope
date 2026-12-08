#!/usr/bin/env python3
"""Master 30-minute automation pipeline for SurScope.

Runs:
  1. discover_artists.py  (finds new Haryanvi & Punjabi artists + full profiles + #money)
  2. add_revenue_models.py (guarantees every artist page has #money)
  3. fetch_news.py         (updates industry news + artist posts/releases via Gemini)
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import add_revenue_models  # noqa: E402
import discover_artists  # noqa: E402
import fetch_news  # noqa: E402


def main() -> int:
    print("=== [1/3] Discovering new Haryanvi & Punjabi artists ===")
    discover_artists.main()

    print("=== [2/3] Verifying #money Revenue Models ===")
    add_revenue_models.main()

    print("=== [3/3] Updating industry news & artist drops ===")
    payload = fetch_news.build_news()
    fetch_news.NEWS_OUT.parent.mkdir(parents=True, exist_ok=True)
    fetch_news.NEWS_OUT.write_text(
        __import__("json").dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Wrote {payload['count']} stories to {fetch_news.NEWS_OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

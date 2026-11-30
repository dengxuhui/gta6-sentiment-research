"""Search trending GTA 6 videos on YouTube using yt-dlp for stratified sampling."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

QUERIES: list[tuple[str, str]] = [
    ("GTA 6 review 2026", "review"),
    ("GTA 6 30fps performance Digital Foundry PS5", "tech_perf"),
    ("GTA 6 Metacritic user score controversy", "controversy"),
    ("GTA 6 gameplay details open world", "official_gameplay"),
    ("GTA 6 honest opinion worth it", "review"),
]


def yt_search(query: str, limit: int = 12) -> list[dict[str, Any]]:
    cmd = [
        "yt-dlp",
        f"ytsearch{limit}:{query}",
        "--dump-json",
        "--flat-playlist",
        "--no-warnings",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    items: list[dict[str, Any]] = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            items.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return items


def main() -> None:
    videos: dict[str, dict[str, Any]] = {}
    for query, cat in QUERIES:
        results = yt_search(query, limit=12)
        print(f"[YouTube] query={query!r} -> {len(results)} results")
        for item in results:
            vid = item.get("id")
            if not vid:
                continue
            if vid not in videos:
                videos[vid] = {
                    "platform": "youtube",
                    "video_id": vid,
                    "title": item.get("title", ""),
                    "author": item.get("channel") or item.get("uploader") or "",
                    "play": int(item.get("view_count") or 0),
                    "duration": item.get("duration"),
                    "url": f"https://www.youtube.com/watch?v={vid}",
                    "category_hint": cat,
                    "matched_queries": [query],
                }
            else:
                videos[vid]["matched_queries"].append(query)

    sorted_videos = sorted(videos.values(), key=lambda x: x["play"], reverse=True)
    out_path = RAW_DIR / "youtube_candidates.json"
    out_path.write_text(json.dumps(sorted_videos, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {len(sorted_videos)} unique YouTube candidate videos to {out_path}")
    for i, v in enumerate(sorted_videos[:25], 1):
        print(f"{i:2d}. [{v['category_hint']:17s}] {v['video_id']} | views={v['play']:>9d} | {v['author']} - {v['title']}")


if __name__ == "__main__":
    main()

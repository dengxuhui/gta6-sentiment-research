"""Collect post-launch GTA 6 gameplay-sharing videos from YouTube using yt-dlp search + YouTube Data API v3."""

from __future__ import annotations

import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "data" / "gameplay"
OUT_DIR.mkdir(parents=True, exist_ok=True)

LAUNCH_CUTOFF = datetime(2026, 11, 17, 0, 0, 0, tzinfo=timezone.utc)

QUERIES: list[tuple[str, str]] = [
    ("GTA 6 money glitch 2026", "money_glitch"),
    ("GTA 6 how to make money fast guide", "money_glitch"),
    ("GTA 6 best glitch exploit", "money_glitch"),
    ("GTA 6 mission guide walkthrough tips", "mission_walkthrough"),
    ("GTA 6 heist guide best approach", "mission_walkthrough"),
    ("GTA 6 all endings choices guide", "mission_walkthrough"),
    ("GTA 6 secret missions strangers freaks", "hidden_secrets"),
    ("GTA 6 easter eggs secrets found", "hidden_secrets"),
    ("GTA 6 hidden locations mysteries", "hidden_secrets"),
    ("GTA 6 secret weapons locations free", "gear_vehicles"),
    ("GTA 6 secret cars rare vehicles free", "gear_vehicles"),
    ("GTA 6 best car customization tuning", "gear_vehicles"),
    ("GTA 6 tips and tricks things to do first", "tips_mechanics"),
    ("GTA 6 hidden mechanics details you didnt know", "tips_mechanics"),
    ("GTA 6 best settings controller graphics", "tips_mechanics"),
    ("GTA 6 all collectibles locations guide 100%", "collectibles_100"),
    ("GTA 6 mythbusters testing physics details", "sandbox_experiments"),
    ("GTA 6 5 star wanted level police escape", "sandbox_experiments"),
]


def parse_iso8601_duration(dur: str) -> int:
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", dur or "")
    if not m:
        return 0
    h, mn, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mn * 60 + s


def yt_search(query: str, seed_theme: str, limit: int = 25) -> tuple[str, str, list[dict[str, Any]]]:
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
    return query, seed_theme, items


def enrich_via_youtube_api(video_ids: list[str], api_key: str) -> dict[str, dict[str, Any]]:
    details: dict[str, dict[str, Any]] = {}
    client = httpx.Client(timeout=20.0)
    for i in range(0, len(video_ids), 50):
        batch = video_ids[i : i + 50]
        resp = client.get(
            "https://www.googleapis.com/youtube/v3/videos",
            params={
                "part": "snippet,statistics,contentDetails",
                "id": ",".join(batch),
                "key": api_key,
            },
        )
        resp.raise_for_status()
        for item in resp.json().get("items", []):
            details[item["id"]] = item
    return details


def main() -> None:
    api_key = os.getenv("YOUTUBE_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("YOUTUBE_API_KEY is missing in .env")

    candidates: dict[str, dict[str, Any]] = {}

    with ThreadPoolExecutor(max_workers=5) as ex:
        futures = [ex.submit(yt_search, q, theme, 25) for q, theme in QUERIES]
        for fut in as_completed(futures):
            query, seed_theme, items = fut.result()
            new_cnt = 0
            for it in items:
                vid = it.get("id")
                if not vid or len(vid) != 11:
                    continue
                if vid not in candidates:
                    candidates[vid] = {
                        "video_id": vid,
                        "seed_themes": [seed_theme],
                        "matched_queries": [query],
                    }
                    new_cnt += 1
                else:
                    if seed_theme not in candidates[vid]["seed_themes"]:
                        candidates[vid]["seed_themes"].append(seed_theme)
                    if query not in candidates[vid]["matched_queries"]:
                        candidates[vid]["matched_queries"].append(query)
            print(f"[YT] {query!r} -> {len(items)} hits, +{new_cnt} new")

    print(f"\nEnriching {len(candidates)} unique YouTube videos via YouTube Data API v3...")
    details = enrich_via_youtube_api(list(candidates.keys()), api_key)

    all_videos: list[dict[str, Any]] = []
    post_launch: list[dict[str, Any]] = []

    for vid, meta in candidates.items():
        it = details.get(vid)
        if not it:
            continue
        sn = it.get("snippet", {})
        st = it.get("statistics", {})
        cd = it.get("contentDetails", {})
        pub_str = sn.get("publishedAt", "")
        try:
            pub_dt = datetime.fromisoformat(pub_str.replace("Z", "+00:00"))
        except Exception:
            pub_dt = datetime(1970, 1, 1, tzinfo=timezone.utc)

        rec = {
            "platform": "youtube",
            "video_id": vid,
            "title": sn.get("title", ""),
            "description": sn.get("description", ""),
            "author": sn.get("channelTitle", ""),
            "channel_id": sn.get("channelId", ""),
            "views": int(st.get("viewCount", 0) or 0),
            "likes": int(st.get("likeCount", 0) or 0),
            "comments": int(st.get("commentCount", 0) or 0),
            "pubdate": int(pub_dt.timestamp()),
            "published_at": pub_str,
            "duration_sec": parse_iso8601_duration(cd.get("duration", "")),
            "tags": sn.get("tags", []) or [],
            "default_audio_language": sn.get("defaultAudioLanguage", "") or sn.get("defaultLanguage", ""),
            "url": f"https://www.youtube.com/watch?v={vid}",
            "seed_themes": meta["seed_themes"],
            "matched_queries": meta["matched_queries"],
        }
        all_videos.append(rec)
        if pub_dt >= LAUNCH_CUTOFF:
            post_launch.append(rec)

    post_launch.sort(key=lambda x: (x["views"], x["likes"]), reverse=True)

    (OUT_DIR / "youtube_gameplay_raw.json").write_text(
        json.dumps(all_videos, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (OUT_DIR / "youtube_gameplay_postlaunch.json").write_text(
        json.dumps(post_launch, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"\nTotal unique YouTube videos enriched: {len(all_videos)}")
    print(f"Post-launch (>= 2026-11-17) YouTube videos: {len(post_launch)}")
    print("\nTop 20 YouTube post-launch gameplay videos:")
    for i, v in enumerate(post_launch[:20], 1):
        print(f"{i:2d}. {v['video_id']} | views={v['views']:>9d} | likes={v['likes']:>6d} | {v['author']} | {v['title']}")


if __name__ == "__main__":
    main()

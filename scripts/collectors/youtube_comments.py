"""Collect top comments from selected YouTube videos.

Supports two sanctioned methods (configured via .env):
1. YOUTUBE_API_KEY (official YouTube Data API v3 — fastest & cleanest)
2. YOUTUBE_COOKIES_BROWSER (e.g. 'chrome', 'safari', 'firefox') or YOUTUBE_COOKIES_FILE via yt-dlp
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parents[2]
SELECTED_PATH = ROOT / "data" / "processed" / "selected_videos.json"
OUT_DIR = ROOT / "data" / "raw" / "youtube_comments"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def fetch_via_api(client: httpx.Client, video_id: str, api_key: str, max_comments: int = 2200) -> list[dict[str, Any]]:
    collected: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    page_token: str | None = None

    while len(collected) < max_comments:
        params: dict[str, Any] = {
            "part": "snippet,replies",
            "videoId": video_id,
            "order": "relevance",
            "maxResults": 100,
            "textFormat": "plainText",
            "key": api_key,
        }
        if page_token:
            params["pageToken"] = page_token

        resp = client.get("https://www.googleapis.com/youtube/v3/commentThreads", params=params)
        resp.raise_for_status()
        data = resp.json()
        for item in data.get("items", []):
            top = item["snippet"]["topLevelComment"]
            top_id = str(top["id"])
            if top_id not in seen_ids:
                seen_ids.add(top_id)
                snip = top["snippet"]
                pub = snip.get("publishedAt", "")
                ctime = int(datetime.fromisoformat(pub.replace("Z", "+00:00")).timestamp()) if pub else 0
                collected.append(
                    {
                        "comment_id": top_id,
                        "parent_id": None,
                        "is_sub_reply": False,
                        "author_id_raw": snip.get("authorChannelId", {}).get("value", "") or snip.get("authorDisplayName", ""),
                        "text": snip.get("textDisplay", ""),
                        "like_count": int(snip.get("likeCount", 0) or 0),
                        "reply_count": int(item["snippet"].get("totalReplyCount", 0) or 0),
                        "ctime": ctime,
                        "location": "",
                    }
                )
            # Include inline sub-replies returned at zero extra quota cost
            for rep in (item.get("replies") or {}).get("comments") or []:
                rep_id = str(rep["id"])
                if rep_id in seen_ids:
                    continue
                seen_ids.add(rep_id)
                rsnip = rep["snippet"]
                rpub = rsnip.get("publishedAt", "")
                rctime = int(datetime.fromisoformat(rpub.replace("Z", "+00:00")).timestamp()) if rpub else 0
                collected.append(
                    {
                        "comment_id": rep_id,
                        "parent_id": top_id,
                        "is_sub_reply": True,
                        "author_id_raw": rsnip.get("authorChannelId", {}).get("value", "") or rsnip.get("authorDisplayName", ""),
                        "text": rsnip.get("textDisplay", ""),
                        "like_count": int(rsnip.get("likeCount", 0) or 0),
                        "reply_count": 0,
                        "ctime": rctime,
                        "location": "",
                    }
                )
        page_token = data.get("nextPageToken")
        if not page_token:
            break
        time.sleep(0.2)

    return collected[:max_comments]


def fetch_via_ytdlp(video_id: str, max_comments: int = 300, browser: str = "", cookies_file: str = "") -> list[dict[str, Any]]:
    cmd = [
        "yt-dlp",
        f"https://www.youtube.com/watch?v={video_id}",
        "--skip-download",
        "--write-comments",
        "--extractor-args",
        f"youtube:max_comments={max_comments},{max_comments},0,0;comment_sort=top",
        "--dump-single-json",
        "--no-warnings",
    ]
    if cookies_file:
        cmd.extend(["--cookies", cookies_file])
    elif browser:
        cmd.extend(["--cookies-from-browser", browser])

    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip()[:400])

    data = json.loads(proc.stdout)
    collected: list[dict[str, Any]] = []
    for c in data.get("comments") or []:
        collected.append(
            {
                "comment_id": str(c.get("id", "")),
                "parent_id": None if c.get("parent") in (None, "root") else str(c.get("parent")),
                "is_sub_reply": c.get("parent") not in (None, "root"),
                "author_id_raw": str(c.get("author_id") or c.get("author") or ""),
                "text": c.get("text", ""),
                "like_count": int(c.get("like_count") or 0),
                "reply_count": 0,
                "ctime": int(c.get("timestamp") or 0),
                "location": "",
            }
        )
    return collected


def main() -> None:
    api_key = os.getenv("YOUTUBE_API_KEY", "").strip()
    browser = os.getenv("YOUTUBE_COOKIES_BROWSER", "").strip()
    cookies_file = os.getenv("YOUTUBE_COOKIES_FILE", "").strip()

    if not api_key and not browser and not cookies_file:
        raise SystemExit(
            "ERROR: Configure YOUTUBE_API_KEY (recommended) or YOUTUBE_COOKIES_BROWSER / YOUTUBE_COOKIES_FILE in .env."
        )

    videos = [v for v in json.loads(SELECTED_PATH.read_text(encoding="utf-8")) if v["platform"] == "youtube"]
    max_per_video = int(os.getenv("YOUTUBE_MAX_COMMENTS_PER_VIDEO", "2200"))
    client = httpx.Client(timeout=20.0)

    total = 0
    for idx, v in enumerate(videos, 1):
        vid = v["video_id"]
        out_file = OUT_DIR / f"{vid}.json"
        if out_file.exists():
            existing = json.loads(out_file.read_text(encoding="utf-8"))
            print(f"[{idx:2d}/{len(videos)}] {vid} already collected ({len(existing)} comments), skipping", flush=True)
            total += len(existing)
            continue

        try:
            if api_key:
                comments = fetch_via_api(client, vid, api_key, max_comments=max_per_video)
            else:
                comments = fetch_via_ytdlp(vid, max_comments=max_per_video, browser=browser, cookies_file=cookies_file)
        except Exception as e:
            print(f"[{idx:2d}/{len(videos)}] WARN {vid}: {e}", flush=True)
            continue

        out_file.write_text(json.dumps(comments, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[{idx:2d}/{len(videos)}] {vid} ({v['category']}) -> {len(comments)} comments | {v['title'][:45]}", flush=True)
        total += len(comments)
        time.sleep(0.5)

    print(f"Done! Total YouTube comments collected: {total}", flush=True)


if __name__ == "__main__":
    main()

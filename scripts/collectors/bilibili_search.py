"""Search trending GTA 6 videos on Bilibili across multiple query angles for stratified sampling."""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.bilibili.com/",
}

QUERIES: list[tuple[str, str]] = [
    ("GTA6 评测", "review"),
    ("GTA6 评价 风评", "controversy"),
    ("GTA6 实机 细节", "official_gameplay"),
    ("GTA6 30帧 性能 画质", "tech_perf"),
    ("GTA6 争议 差评 M站", "controversy"),
    ("GTA6 电台 彩蛋 整活", "clips_memes"),
]


def strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text or "").strip()


def get_client() -> httpx.Client:
    headers = dict(HEADERS)
    cookie = os.getenv("BILIBILI_COOKIE", "").strip()
    if cookie:
        headers["Cookie"] = cookie
    client = httpx.Client(headers=headers, timeout=20.0, follow_redirects=True)
    if not cookie:
        # Warm up buvid3/buvid4 cookies from homepage
        client.get("https://www.bilibili.com/")
    return client


def search_bilibili(client: httpx.Client, keyword: str, order: str = "click", page: int = 1) -> list[dict[str, Any]]:
    url = "https://api.bilibili.com/x/web-interface/search/type"
    params = {
        "search_type": "video",
        "keyword": keyword,
        "order": order,  # click=most viewed, dm=most danmaku, stow=most favorited, pubdate=newest
        "page": page,
        "page_size": 20,
    }
    resp = client.get(url, params=params)
    resp.raise_for_status()
    payload = resp.json()
    if payload.get("code") != 0:
        raise RuntimeError(f"Bilibili search failed for {keyword!r}: code={payload.get('code')} msg={payload.get('message')}")
    return payload.get("data", {}).get("result", []) or []


def main() -> None:
    client = get_client()
    videos: dict[str, dict[str, Any]] = {}

    # Also query with pubdate/totalrank to capture recent Nov 2026 launch videos
    for keyword, default_cat in QUERIES:
        for order in ("totalrank", "click"):
            try:
                results = search_bilibili(client, keyword, order=order, page=1)
                print(f"[Bilibili] query={keyword!r} order={order} -> {len(results)} results")
            except Exception as e:
                print(f"[Bilibili] WARN query={keyword!r} order={order}: {e}")
                time.sleep(2.0)
                continue

            for item in results:
                bvid = item.get("bvid")
                if not bvid:
                    continue
                pubdate = int(item.get("pubdate", 0) or 0)
                # Keep videos published in 2026 (especially launch period, timestamp >= 2026-01-01 = 1767225600)
                # Still record all, we can filter/inspect after
                if bvid not in videos:
                    videos[bvid] = {
                        "platform": "bilibili",
                        "video_id": bvid,
                        "aid": item.get("aid"),
                        "title": strip_html(item.get("title", "")),
                        "author": item.get("author", ""),
                        "mid": item.get("mid"),
                        "play": int(item.get("play", 0) or 0),
                        "review_count": int(item.get("review", 0) or 0),
                        "favorites": int(item.get("favorites", 0) or 0),
                        "pubdate": pubdate,
                        "duration": item.get("duration", ""),
                        "url": f"https://www.bilibili.com/video/{bvid}",
                        "category_hint": default_cat,
                        "matched_queries": [f"{keyword}:{order}"],
                    }
                else:
                    videos[bvid]["matched_queries"].append(f"{keyword}:{order}")
            time.sleep(1.0)

    out_path = RAW_DIR / "bilibili_candidates.json"
    sorted_videos = sorted(videos.values(), key=lambda x: (x["pubdate"] >= 1793491200, x["review_count"], x["play"]), reverse=True)
    out_path.write_text(json.dumps(sorted_videos, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {len(sorted_videos)} unique Bilibili candidate videos to {out_path}")

    # Print top 25 from Nov 2026 (pubdate >= 2026-11-01 = 1793491200)
    nov_videos = [v for v in sorted_videos if v["pubdate"] >= 1793491200]
    print(f"\nTop Nov 2026 Bilibili candidates ({len(nov_videos)} total):")
    for i, v in enumerate(nov_videos[:25], 1):
        print(f"{i:2d}. [{v['category_hint']:17s}] {v['video_id']} | play={v['play']:>8d} | comments={v['review_count']:>6d} | {v['author']} - {v['title']}")


if __name__ == "__main__":
    main()

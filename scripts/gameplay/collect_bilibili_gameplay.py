"""Collect post-launch GTA 6 gameplay-sharing videos from Bilibili across all major gameplay themes."""

from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "data" / "gameplay"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# 2026-11-17 00:00:00 UTC (just before GTA 6 Nov 19, 2026 launch)
LAUNCH_CUTOFF_TS = int(datetime(2026, 11, 17, 0, 0, 0, tzinfo=timezone.utc).timestamp())

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.bilibili.com/",
}

# (query, seed_theme, sort_orders)
QUERIES: list[tuple[str, str, tuple[str, ...]]] = [
    ("GTA6 刷钱", "money_glitch", ("totalrank", "click", "stow")),
    ("GTA6 赚钱 攻略", "money_glitch", ("totalrank", "stow")),
    ("GTA6 BUG 邪道", "money_glitch", ("totalrank", "click")),
    ("GTA6 流程攻略", "mission_walkthrough", ("totalrank", "click")),
    ("GTA6 关卡 怎么过", "mission_walkthrough", ("totalrank", "click")),
    ("GTA6 劫案 抢劫 攻略", "mission_walkthrough", ("totalrank", "click")),
    ("GTA6 结局 分支 选择", "mission_walkthrough", ("totalrank", "click")),
    ("GTA6 隐藏任务", "hidden_secrets", ("totalrank", "click", "stow")),
    ("GTA6 支线 陌生人 随机事件", "hidden_secrets", ("totalrank", "click")),
    ("GTA6 彩蛋 秘密", "hidden_secrets", ("totalrank", "click")),
    ("GTA6 隐藏地点 探索", "hidden_secrets", ("totalrank", "click")),
    ("GTA6 隐藏载具 跑车 免费", "gear_vehicles", ("totalrank", "stow")),
    ("GTA6 武器 装备 隐藏", "gear_vehicles", ("totalrank", "stow")),
    ("GTA6 新手 攻略 技巧", "tips_mechanics", ("totalrank", "click", "stow")),
    ("GTA6 隐藏技巧 机制 操作", "tips_mechanics", ("totalrank", "stow")),
    ("GTA6 设置 画面 操作", "tips_mechanics", ("totalrank", "stow")),
    ("GTA6 全收集 白金 成就", "collectibles_100", ("totalrank", "stow")),
    ("GTA6 细节 实测 物理", "sandbox_experiments", ("totalrank", "click")),
    ("GTA6 玩法 整活 自由度", "sandbox_experiments", ("totalrank", "click")),
    ("GTA6 通缉 警察 五星", "sandbox_experiments", ("totalrank", "click")),
]


def strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text or "").strip()


def make_client() -> httpx.Client:
    client = httpx.Client(headers=HEADERS, timeout=18.0, follow_redirects=True)
    # Warm up buvid3/buvid4 cookies from homepage
    client.get("https://www.bilibili.com/")
    return client


def search_page(client: httpx.Client, keyword: str, order: str, page: int = 1) -> list[dict[str, Any]]:
    resp = client.get(
        "https://api.bilibili.com/x/web-interface/search/type",
        params={
            "search_type": "video",
            "keyword": keyword,
            "order": order,
            "page": page,
            "page_size": 25,
        },
    )
    if resp.status_code != 200:
        raise RuntimeError(f"HTTP {resp.status_code}")
    payload = resp.json()
    if payload.get("code") != 0:
        raise RuntimeError(f"code={payload.get('code')} msg={payload.get('message')}")
    return payload.get("data", {}).get("result", []) or []


def main() -> None:
    client = make_client()
    videos: dict[str, dict[str, Any]] = {}

    for keyword, seed_theme, orders in QUERIES:
        for order in orders:
            try:
                results = search_page(client, keyword, order=order, page=1)
                new_cnt = 0
                for item in results:
                    bvid = item.get("bvid")
                    if not bvid:
                        continue
                    pubdate = int(item.get("pubdate", 0) or 0)
                    title = strip_html(item.get("title", ""))
                    if bvid not in videos:
                        videos[bvid] = {
                            "platform": "bilibili",
                            "video_id": bvid,
                            "aid": item.get("aid"),
                            "title": title,
                            "description": strip_html(item.get("description", "")),
                            "author": item.get("author", ""),
                            "mid": item.get("mid"),
                            "views": int(item.get("play", 0) or 0),
                            "likes": int(item.get("like", 0) or 0),
                            "favorites": int(item.get("favorites", 0) or 0),
                            "comments": int(item.get("review", 0) or 0),
                            "danmaku": int(item.get("video_review", 0) or 0),
                            "pubdate": pubdate,
                            "published_at": datetime.fromtimestamp(pubdate, tz=timezone.utc).isoformat() if pubdate else "",
                            "duration_str": item.get("duration", ""),
                            "tag_str": item.get("tag", ""),
                            "url": f"https://www.bilibili.com/video/{bvid}",
                            "seed_themes": [seed_theme],
                            "matched_queries": [f"{keyword}:{order}"],
                        }
                        new_cnt += 1
                    else:
                        if seed_theme not in videos[bvid]["seed_themes"]:
                            videos[bvid]["seed_themes"].append(seed_theme)
                        qtag = f"{keyword}:{order}"
                        if qtag not in videos[bvid]["matched_queries"]:
                            videos[bvid]["matched_queries"].append(qtag)
                print(f"[Bili] {keyword!r} ({order}) -> {len(results)} hits, +{new_cnt} new")
            except Exception as exc:
                print(f"[Bili] WARN {keyword!r} ({order}): {exc}")
                time.sleep(1.5)
            time.sleep(0.45)

    all_videos = list(videos.values())
    post_launch = [v for v in all_videos if v["pubdate"] >= LAUNCH_CUTOFF_TS]
    post_launch.sort(key=lambda x: (x["views"], x["favorites"]), reverse=True)

    raw_path = OUT_DIR / "bilibili_gameplay_raw.json"
    raw_path.write_text(json.dumps(all_videos, ensure_ascii=False, indent=2), encoding="utf-8")

    post_path = OUT_DIR / "bilibili_gameplay_postlaunch.json"
    post_path.write_text(json.dumps(post_launch, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\nTotal unique Bilibili videos: {len(all_videos)}")
    print(f"Post-launch (>= 2026-11-17) Bilibili videos: {len(post_launch)}")
    print("\nTop 20 Bilibili post-launch gameplay videos:")
    for i, v in enumerate(post_launch[:20], 1):
        print(f"{i:2d}. {v['video_id']} | views={v['views']:>8d} | fav={v['favorites']:>6d} | {v['author']} | {v['title']}")


if __name__ == "__main__":
    main()

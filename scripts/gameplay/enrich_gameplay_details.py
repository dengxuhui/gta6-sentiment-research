"""Enrich collected Bilibili & YouTube GTA 6 gameplay videos with full descriptions,
chapters/pages, exact stats (coins/shares), and top viewer/pinned comments for deep content verification.
"""

from __future__ import annotations

import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data" / "gameplay"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.bilibili.com/",
}


def is_gta6(v: dict[str, Any]) -> bool:
    txt = (
        v.get("title", "")
        + " "
        + v.get("description", "")
        + " "
        + str(v.get("tag_str", ""))
        + " "
        + " ".join(v.get("tags", []))
    ).lower()
    return bool(
        re.search(
            r"gta\s*6|gta\s*vi\b|侠盗猎车手?\s*6|给他爱\s*6|grand theft auto\s*(6|vi)\b|莱昂尼达|雷奥奈达|露西娅|杰森",
            txt,
        )
    )


def select_stratified_top(videos: list[dict[str, Any]], per_theme: int = 16, overall: int = 40) -> list[str]:
    selected: list[str] = []
    seen: set[str] = set()

    # Overall top by views
    for v in sorted(videos, key=lambda x: x.get("views", 0), reverse=True)[:overall]:
        vid = v["video_id"]
        if vid not in seen:
            seen.add(vid)
            selected.append(vid)

    # Top by favorites (Bilibili) or likes (YouTube) per theme
    themes = sorted({t for v in videos for t in v.get("seed_themes", [])})
    for t in themes:
        sub = [v for v in videos if t in v.get("seed_themes", [])]
        sub_views = sorted(sub, key=lambda x: x.get("views", 0), reverse=True)[:per_theme]
        sub_eng = sorted(sub, key=lambda x: x.get("favorites", x.get("likes", 0)), reverse=True)[: per_theme // 2]
        for v in sub_views + sub_eng:
            vid = v["video_id"]
            if vid not in seen:
                seen.add(vid)
                selected.append(vid)
    return selected


def enrich_bilibili() -> None:
    bili_all = json.load(open(DATA_DIR / "bilibili_gameplay_postlaunch.json", encoding="utf-8"))
    bili = [v for v in bili_all if is_gta6(v)]

    # Top ~220 for full view metadata, top ~100 for top comments
    detail_ids = set(select_stratified_top(bili, per_theme=28, overall=70))
    comment_ids = set(select_stratified_top(bili, per_theme=12, overall=35))
    print(f"[Bili] Filtered GTA6: {len(bili)} | enriching view details: {len(detail_ids)} | fetching top comments: {len(comment_ids)}")

    client = httpx.Client(headers=HEADERS, timeout=15.0, follow_redirects=True)
    client.get("https://www.bilibili.com/")

    enriched_count = 0
    comment_count = 0

    for v in bili:
        bvid = v["video_id"]
        if bvid in detail_ids:
            try:
                r = client.get("https://api.bilibili.com/x/web-interface/view", params={"bvid": bvid})
                if r.status_code == 200:
                    payload = r.json()
                    if payload.get("code") == 0:
                        d = payload["data"]
                        st = d.get("stat", {})
                        v["description"] = d.get("desc", "") or v.get("description", "")
                        v["views"] = int(st.get("view", v["views"]) or v["views"])
                        v["likes"] = int(st.get("like", v["likes"]) or v["likes"])
                        v["favorites"] = int(st.get("favorite", v["favorites"]) or v["favorites"])
                        v["coins"] = int(st.get("coin", 0) or 0)
                        v["shares"] = int(st.get("share", 0) or 0)
                        v["comments"] = int(st.get("reply", v["comments"]) or v["comments"])
                        v["danmaku"] = int(st.get("danmaku", v["danmaku"]) or v["danmaku"])
                        v["duration_sec"] = int(d.get("duration", 0) or 0)
                        v["tname"] = d.get("tname", "")
                        v["pages"] = [
                            {"page": p.get("page"), "part": p.get("part", ""), "duration": p.get("duration", 0)}
                            for p in (d.get("pages") or [])[:40]
                        ]
                        v["aid"] = d.get("aid", v.get("aid"))
                        v["detail_enriched"] = True
                        enriched_count += 1
            except Exception as e:
                print(f"[Bili] view err {bvid}: {e}")
            time.sleep(0.22)

        if bvid in comment_ids and v.get("aid"):
            try:
                cr = client.get(
                    "https://api.bilibili.com/x/v2/reply",
                    params={"type": 1, "oid": v["aid"], "sort": 2, "ps": 10, "pn": 1},
                )
                if cr.status_code == 200:
                    cp = cr.json()
                    if cp.get("code") == 0:
                        data = cp.get("data") or {}
                        top_comments = []
                        # Pinned / upper top comment
                        upper_top = (data.get("upper") or {}).get("top")
                        if upper_top:
                            top_comments.append(
                                {
                                    "pinned": True,
                                    "author": (upper_top.get("member") or {}).get("uname", ""),
                                    "likes": upper_top.get("like", 0),
                                    "text": (upper_top.get("content") or {}).get("message", ""),
                                }
                            )
                        for rep in (data.get("hots") or data.get("replies") or [])[:8]:
                            top_comments.append(
                                {
                                    "pinned": False,
                                    "author": (rep.get("member") or {}).get("uname", ""),
                                    "likes": rep.get("like", 0),
                                    "text": (rep.get("content") or {}).get("message", ""),
                                }
                            )
                        v["top_comments"] = top_comments
                        comment_count += 1
            except Exception as e:
                print(f"[Bili] comment err {bvid}: {e}")
            time.sleep(0.22)

    out_path = DATA_DIR / "bilibili_gameplay_enriched.json"
    out_path.write_text(json.dumps(bili, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[Bili] Saved {len(bili)} videos -> {out_path} (details={enriched_count}, comments={comment_count})")


def fetch_yt_comments(vid: str, api_key: str) -> tuple[str, list[dict[str, Any]]]:
    try:
        r = httpx.get(
            "https://www.googleapis.com/youtube/v3/commentThreads",
            params={
                "part": "snippet",
                "videoId": vid,
                "order": "relevance",
                "maxResults": 8,
                "textFormat": "plainText",
                "key": api_key,
            },
            timeout=15.0,
        )
        if r.status_code != 200:
            return vid, []
        items = r.json().get("items", [])
        out = []
        for it in items:
            sn = it["snippet"]["topLevelComment"]["snippet"]
            out.append(
                {
                    "author": sn.get("authorDisplayName", ""),
                    "likes": int(sn.get("likeCount", 0) or 0),
                    "text": sn.get("textDisplay", "")[:500],
                }
            )
        return vid, out
    except Exception:
        return vid, []


def enrich_youtube() -> None:
    api_key = os.getenv("YOUTUBE_API_KEY", "").strip()
    yt_all = json.load(open(DATA_DIR / "youtube_gameplay_postlaunch.json", encoding="utf-8"))
    yt = [v for v in yt_all if is_gta6(v)]

    comment_ids = select_stratified_top(yt, per_theme=12, overall=35)
    print(f"[YT] Filtered GTA6: {len(yt)} | fetching top comments for: {len(comment_ids)} videos")

    comments_map: dict[str, list[dict[str, Any]]] = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(fetch_yt_comments, vid, api_key) for vid in comment_ids]
        for fut in as_completed(futs):
            vid, comms = fut.result()
            if comms:
                comments_map[vid] = comms

    ts_line_re = re.compile(r"^\s*(\d{1,2}:\d{2}(?::\d{2})?)\s*[-–—|]?\s*(.+)$")
    for v in yt:
        if v["video_id"] in comments_map:
            v["top_comments"] = comments_map[v["video_id"]]
        # Extract chapters from description
        chapters = []
        for line in (v.get("description") or "").splitlines():
            m = ts_line_re.match(line.strip())
            if m:
                chapters.append({"time": m.group(1), "label": m.group(2).strip()[:120]})
        v["chapters"] = chapters[:60]

    out_path = DATA_DIR / "youtube_gameplay_enriched.json"
    out_path.write_text(json.dumps(yt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[YT] Saved {len(yt)} videos -> {out_path} "
        f"(comments_fetched={len(comments_map)}, with_chapters={sum(1 for v in yt if v.get('chapters'))})"
    )


def main() -> None:
    enrich_youtube()
    enrich_bilibili()


if __name__ == "__main__":
    main()

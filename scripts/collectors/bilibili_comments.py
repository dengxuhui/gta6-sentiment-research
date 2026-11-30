"""Collect top comments and sub-replies from selected Bilibili videos.

Requires BILIBILI_COOKIE in .env (e.g. SESSDATA=...) for pagination beyond the
unauthenticated 3-comment preview limit.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.parse
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parents[2]
SELECTED_PATH = ROOT / "data" / "processed" / "selected_videos.json"
OUT_DIR = ROOT / "data" / "raw" / "bilibili_comments"
OUT_DIR.mkdir(parents=True, exist_ok=True)

MIXIN_KEY_ENC_TAB = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35,
    27, 43, 5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13,
    37, 48, 7, 16, 24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4,
    22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36, 20, 34, 44, 52,
]


def get_mixin_key(orig: str) -> str:
    return "".join(orig[i] for i in MIXIN_KEY_ENC_TAB)[:32]


def sign_wbi(params: dict[str, Any], img_key: str, sub_key: str) -> dict[str, Any]:
    mixin_key = get_mixin_key(img_key + sub_key)
    signed = dict(params)
    signed["wts"] = round(time.time())
    signed = dict(sorted(signed.items()))
    filtered = {
        k: "".join(ch for ch in str(v) if ch not in "!'()*")
        for k, v in signed.items()
    }
    query = urllib.parse.urlencode(filtered, quote_via=urllib.parse.quote)
    signed["w_rid"] = hashlib.md5((query + mixin_key).encode("utf-8")).hexdigest()
    return signed


def get_wbi_keys(client: httpx.Client) -> tuple[str, str]:
    resp = client.get("https://api.bilibili.com/x/web-interface/nav")
    resp.raise_for_status()
    data = resp.json()["data"]
    img_url = data["wbi_img"]["img_url"]
    sub_url = data["wbi_img"]["sub_url"]
    return img_url.rsplit("/", 1)[1].split(".")[0], sub_url.rsplit("/", 1)[1].split(".")[0]


def fetch_video_comments(
    client: httpx.Client,
    aid: int,
    img_key: str,
    sub_key: str,
    max_comments: int = 1800,
) -> list[dict[str, Any]]:
    collected: list[dict[str, Any]] = []
    seen_rpids: set[int] = set()
    pagination_str = json.dumps({"offset": ""}, separators=(",", ":"))

    page = 0
    max_pages = max(80, max_comments // 15)
    while len(collected) < max_comments and page < max_pages:
        page += 1
        params = sign_wbi(
            {
                "oid": aid,
                "type": 1,
                "mode": 3,  # 3 = hot comments
                "pagination_str": pagination_str,
                "plat": 1,
                "web_location": 1315875,
            },
            img_key,
            sub_key,
        )
        try:
            resp = client.get("https://api.bilibili.com/x/v2/reply/wbi/main", params=params)
            resp.raise_for_status()
            payload = resp.json()
        except Exception as e:
            print(f"  [WARN] aid={aid} page={page} request error: {e}")
            time.sleep(2.0)
            continue

        if payload.get("code") != 0:
            print(f"  [WARN] aid={aid} page={page} code={payload.get('code')} msg={payload.get('message')}")
            if payload.get("code") in (-412, -509):
                time.sleep(5.0)
            break

        data = payload.get("data") or {}
        replies = data.get("replies") or []
        if not replies:
            break

        for r in replies:
            rpid = int(r["rpid"])
            if rpid in seen_rpids:
                continue
            seen_rpids.add(rpid)
            collected.append(extract_reply(r, is_sub=False))
            # Include top preview sub-replies
            for sub in r.get("replies") or []:
                sub_rpid = int(sub["rpid"])
                if sub_rpid not in seen_rpids:
                    seen_rpids.add(sub_rpid)
                    collected.append(extract_reply(sub, is_sub=True, parent_rpid=rpid))

        cursor = data.get("cursor") or {}
        next_offset = (cursor.get("pagination_reply") or {}).get("next_offset")
        if cursor.get("is_end") or not next_offset:
            break
        pagination_str = json.dumps({"offset": next_offset}, separators=(",", ":"))
        time.sleep(0.55)

    return collected


def extract_reply(r: dict[str, Any], is_sub: bool, parent_rpid: int | None = None) -> dict[str, Any]:
    member = r.get("member") or {}
    reply_control = r.get("reply_control") or {}
    level_info = member.get("level_info") or {}
    vip = member.get("vip") or {}
    return {
        "comment_id": str(r["rpid"]),
        "parent_id": str(parent_rpid) if parent_rpid else None,
        "is_sub_reply": is_sub,
        "author_id_raw": str(member.get("mid", "")),
        "author_level": int(level_info.get("current_level", 0) or 0),
        "author_is_vip": bool(vip.get("vipStatus", 0)),
        "text": (r.get("content") or {}).get("message", ""),
        "like_count": int(r.get("like", 0) or 0),
        "reply_count": int(r.get("rcount", 0) or 0),
        "ctime": int(r.get("ctime", 0) or 0),
        "location": (reply_control.get("location") or "").replace("IP属地：", "").strip(),
    }


def main() -> None:
    cookie = os.getenv("BILIBILI_COOKIE", "").strip()
    if not cookie:
        raise SystemExit(
            "ERROR: BILIBILI_COOKIE is empty in .env. "
            "Bilibili restricts unauthenticated comment pagination to 3 comments. "
            "Please add BILIBILI_COOKIE='SESSDATA=...' to .env and re-run."
        )

    # Normalize whitespace-separated cookie pairs (e.g. "SESSDATA=x bili_jct=y") into "; "-separated
    normalized_cookie = re.sub(r"\s+(?=[A-Za-z0-9_]+=)", "; ", cookie)

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Referer": "https://www.bilibili.com/",
    }
    client = httpx.Client(headers=headers, timeout=20.0, follow_redirects=True)
    for part in normalized_cookie.split(";"):
        part = part.strip()
        if "=" in part:
            k, v = part.split("=", 1)
            client.cookies.set(k.strip(), v.strip(), domain=".bilibili.com")

    if "buvid3" not in client.cookies:
        spi = client.get("https://api.bilibili.com/x/frontend/finger/spi").json()
        if spi.get("code") == 0:
            client.cookies.set("buvid3", spi["data"]["b_3"], domain=".bilibili.com")
            client.cookies.set("buvid4", spi["data"]["b_4"], domain=".bilibili.com")

    img_key, sub_key = get_wbi_keys(client)

    videos = [v for v in json.loads(SELECTED_PATH.read_text(encoding="utf-8")) if v["platform"] == "bilibili"]
    default_max = int(os.getenv("BILIBILI_MAX_COMMENTS_PER_VIDEO", "1800"))

    total = 0
    for idx, v in enumerate(videos, 1):
        bvid = v["video_id"]
        out_file = OUT_DIR / f"{bvid}.json"
        review_cnt = int(v.get("review_count") or 0)
        # Scale target per video proportionally: mega-videos up to 3000, mid 1800, smaller 1200
        target = min(3000, default_max + 1200) if review_cnt >= 8000 else default_max
        if out_file.exists():
            existing = json.loads(out_file.read_text(encoding="utf-8"))
            if len(existing) >= min(target * 0.6, max(100, review_cnt * 0.5)):
                print(f"[{idx:2d}/{len(videos)}] {bvid} already collected ({len(existing)} comments), skipping", flush=True)
                total += len(existing)
                continue

        aid = v.get("aid")
        if not aid:
            view = client.get(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}").json()
            aid = view["data"]["aid"]

        comments = fetch_video_comments(client, int(aid), img_key, sub_key, max_comments=target)
        out_file.write_text(json.dumps(comments, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[{idx:2d}/{len(videos)}] {bvid} ({v['category']}) -> {len(comments)} comments | {v['title'][:40]}", flush=True)
        total += len(comments)
        time.sleep(1.0)

    print(f"Done! Total Bilibili comments collected: {total}", flush=True)


if __name__ == "__main__":
    main()

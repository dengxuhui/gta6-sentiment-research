"""Collect top comments and sub-replies from selected Bilibili videos.

Requires BILIBILI_COOKIE in .env (e.g. SESSDATA=...) for pagination beyond the
unauthenticated 3-comment preview limit.
"""

from __future__ import annotations

import hashlib
import json
import os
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
    query = urllib.parse.urlencode(filtered)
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
    max_comments: int = 300,
) -> list[dict[str, Any]]:
    collected: list[dict[str, Any]] = []
    seen_rpids: set[int] = set()
    pagination_str = json.dumps({"offset": ""})

    page = 0
    while len(collected) < max_comments and page < 25:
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
        resp = client.get("https://api.bilibili.com/x/v2/reply/wbi/main", params=params)
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("code") != 0:
            print(f"  [WARN] aid={aid} page={page} code={payload.get('code')} msg={payload.get('message')}")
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
        pagination_str = json.dumps({"offset": next_offset})
        time.sleep(0.8)

    return collected


def extract_reply(r: dict[str, Any], is_sub: bool, parent_rpid: int | None = None) -> dict[str, Any]:
    member = r.get("member") or {}
    reply_control = r.get("reply_control") or {}
    return {
        "comment_id": str(r["rpid"]),
        "parent_id": str(parent_rpid) if parent_rpid else None,
        "is_sub_reply": is_sub,
        "author_id_raw": str(member.get("mid", "")),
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

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Referer": "https://www.bilibili.com/",
        "Cookie": cookie,
    }
    client = httpx.Client(headers=headers, timeout=20.0, follow_redirects=True)
    img_key, sub_key = get_wbi_keys(client)

    videos = [v for v in json.loads(SELECTED_PATH.read_text(encoding="utf-8")) if v["platform"] == "bilibili"]
    max_per_video = int(os.getenv("BILIBILI_MAX_COMMENTS_PER_VIDEO", "300"))

    total = 0
    for idx, v in enumerate(videos, 1):
        bvid = v["video_id"]
        out_file = OUT_DIR / f"{bvid}.json"
        if out_file.exists():
            existing = json.loads(out_file.read_text(encoding="utf-8"))
            print(f"[{idx:2d}/{len(videos)}] {bvid} already collected ({len(existing)} comments), skipping")
            total += len(existing)
            continue

        aid = v.get("aid")
        if not aid:
            view = client.get(f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}").json()
            aid = view["data"]["aid"]

        comments = fetch_video_comments(client, int(aid), img_key, sub_key, max_comments=max_per_video)
        out_file.write_text(json.dumps(comments, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[{idx:2d}/{len(videos)}] {bvid} ({v['category']}) -> {len(comments)} comments | {v['title'][:40]}")
        total += len(comments)
        time.sleep(1.2)

    print(f"Done! Total Bilibili comments collected: {total}")


if __name__ == "__main__":
    main()

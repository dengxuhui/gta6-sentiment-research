"""Clean, deduplicate, and anonymize raw Bilibili and YouTube comment datasets.

Reads raw JSON files from data/raw/bilibili_comments/ and data/raw/youtube_comments/,
joins them with video metadata from data/processed/selected_videos.json, removes
empty/noise/duplicate entries, hashes author IDs (preserving cross-video author
linkage for repeat-commenter analysis without exposing raw UIDs), and writes:
  - data/processed/comments_clean.jsonl
  - data/sample/comments_sample_2000.jsonl (stratified public sample)
"""

from __future__ import annotations

import hashlib
import json
import random
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SELECTED_PATH = ROOT / "data" / "processed" / "selected_videos.json"
BILI_DIR = ROOT / "data" / "raw" / "bilibili_comments"
YT_DIR = ROOT / "data" / "raw" / "youtube_comments"
OUT_CLEAN = ROOT / "data" / "processed" / "comments_clean.jsonl"
OUT_SAMPLE = ROOT / "data" / "sample" / "comments_sample_2000.jsonl"

# Salt for deterministic one-way author hashing (non-reversible anonymization)
HASH_SALT = "gta6-sentiment-research-2026-anon-v1"

# Bilibili custom emoji tokens like [doge], [笑哭], [热词系列_xxx]
BILI_EMOJI_RE = re.compile(r"\[[^\]]{1,20}\]")
REPLY_PREFIX_RE = re.compile(r"^回复\s*@[^:：]{1,30}[:：]\s*")
WHITESPACE_RE = re.compile(r"\s+")
# Pure punctuation / emoji / single-char noise check
MEANINGFUL_RE = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")


def anon_author(platform: str, raw_id: str) -> str:
    if not raw_id:
        return f"{platform}_anon"
    digest = hashlib.sha256(f"{HASH_SALT}:{platform}:{raw_id}".encode("utf-8")).hexdigest()[:12]
    return f"{platform}_{digest}"


def clean_text(raw: str) -> str:
    text = raw.replace("\r\n", "\n").replace("\r", "\n").strip()
    text = REPLY_PREFIX_RE.sub("", text).strip()
    text = WHITESPACE_RE.sub(" ", text).strip()
    return text


def is_meaningful(text: str) -> bool:
    if not text:
        return False
    stripped = BILI_EMOJI_RE.sub("", text).strip()
    if len(stripped) < 2:
        return False
    if not MEANINGFUL_RE.search(stripped):
        return False
    return True


def load_platform_comments(
    videos: list[dict[str, Any]],
    raw_dir: Path,
    platform: str,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    stats = {"raw_total": 0, "dup_dropped": 0, "noise_dropped": 0, "kept": 0}

    for v in videos:
        vid = v["video_id"]
        fp = raw_dir / f"{vid}.json"
        if not fp.exists():
            continue
        raw_items = json.loads(fp.read_text(encoding="utf-8"))
        stats["raw_total"] += len(raw_items)

        for item in raw_items:
            cid = f"{platform}_{item.get('comment_id', '')}"
            if cid in seen_ids:
                stats["dup_dropped"] += 1
                continue
            seen_ids.add(cid)

            text = clean_text(str(item.get("text", "")))
            if not is_meaningful(text):
                stats["noise_dropped"] += 1
                continue

            rows.append(
                {
                    "comment_id": cid,
                    "parent_id": f"{platform}_{item['parent_id']}" if item.get("parent_id") else None,
                    "is_sub_reply": bool(item.get("is_sub_reply", False)),
                    "platform": platform,
                    "region_lang": v.get("region_lang", "zh" if platform == "bilibili" else "en"),
                    "video_id": vid,
                    "video_category": v["category"],
                    "video_title": v["title"],
                    "video_author": v.get("author", ""),
                    "author_hash": anon_author(platform, str(item.get("author_id_raw", ""))),
                    "author_level": int(item.get("author_level") or 0) if platform == "bilibili" else None,
                    "author_is_vip": bool(item.get("author_is_vip", False)) if platform == "bilibili" else None,
                    "text": text,
                    "text_len": len(text),
                    "like_count": max(0, int(item.get("like_count") or 0)),
                    "reply_count": max(0, int(item.get("reply_count") or 0)),
                    "ctime": int(item.get("ctime") or 0),
                    "location": str(item.get("location") or "").strip(),
                }
            )
            stats["kept"] += 1

    return rows, stats


def main() -> None:
    selected = json.loads(SELECTED_PATH.read_text(encoding="utf-8"))
    b_vids = [v for v in selected if v["platform"] == "bilibili"]
    y_vids = [v for v in selected if v["platform"] == "youtube"]

    b_rows, b_stats = load_platform_comments(b_vids, BILI_DIR, "bilibili")
    y_rows, y_stats = load_platform_comments(y_vids, YT_DIR, "youtube")

    all_rows = b_rows + y_rows
    OUT_CLEAN.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CLEAN.open("w", encoding="utf-8") as f:
        for r in all_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # Build a deterministic 2,000-row public sample (1,000 Bilibili + 1,000 YouTube)
    rng = random.Random(42)
    sample_b = rng.sample(b_rows, min(1000, len(b_rows)))
    sample_y = rng.sample(y_rows, min(1000, len(y_rows)))
    sample_rows = sample_b + sample_y
    OUT_SAMPLE.parent.mkdir(parents=True, exist_ok=True)
    with OUT_SAMPLE.open("w", encoding="utf-8") as f:
        for r in sample_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print("=== CLEAN & DEDUP SUMMARY ===")
    print("Bilibili:", b_stats)
    print("YouTube :", y_stats)
    print(f"Total kept: {len(all_rows):,} -> {OUT_CLEAN}")
    print(f"Public sample: {len(sample_rows):,} -> {OUT_SAMPLE}")


if __name__ == "__main__":
    main()

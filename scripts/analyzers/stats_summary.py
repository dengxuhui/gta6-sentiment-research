"""Compute comprehensive quantitative statistics for the GTA 6 reception study.

Produces data/processed/analysis_summary.json covering both:
  Part A: "What are they fighting over?" (Sentiment, Volume vs Like-Weighted,
          7 Controversy Topics, Video Category Breakdown, Daily Timeline)
  Part B: "Who is fighting?" (Player Identity, Cross-Video Heavy Debaters vs
          One-off Users, Bilibili Account Level & VIP, Top IP Locations,
          Bilibili vs YouTube Cross-Platform Comparison, Top-Liked Quotes)
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
IN_TAGGED = ROOT / "data" / "processed" / "comments_tagged.jsonl"
IN_ZHIHU = ROOT / "data" / "raw" / "zhihu_gta6_corpus.json"
OUT_SUMMARY = ROOT / "data" / "processed" / "analysis_summary.json"

SENTIMENTS = ["positive", "mixed", "neutral", "negative"]
TOPICS = [
    "open_world_craft",
    "tech_perf_30fps",
    "story_characters_dei",
    "gameplay_pacing",
    "media_vs_player_score",
    "platform_price_pc",
    "community_meta_war",
]


def sentiment_dist(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    # Use like_count + 1 so every comment has base weight 1 and likes amplify endorsement
    total_w = sum(r["like_count"] + 1 for r in rows)
    total_likes = sum(r["like_count"] for r in rows)
    vol = Counter(r["sentiment"] for r in rows)
    wt: Counter[str] = Counter()
    for r in rows:
        wt[r["sentiment"]] += r["like_count"] + 1

    non_neu_n = vol["positive"] + vol["negative"] + vol["mixed"]
    non_neu_w = wt["positive"] + wt["negative"] + wt["mixed"]

    return {
        "count": n,
        "total_likes": total_likes,
        "volume_counts": {s: vol[s] for s in SENTIMENTS},
        "volume_pct": {s: round(vol[s] / n * 100, 2) if n else 0.0 for s in SENTIMENTS},
        "weighted_pct": {s: round(wt[s] / total_w * 100, 2) if total_w else 0.0 for s in SENTIMENTS},
        "opinionated_pos_rate_vol": round(vol["positive"] / non_neu_n * 100, 2) if non_neu_n else 0.0,
        "opinionated_neg_rate_vol": round(vol["negative"] / non_neu_n * 100, 2) if non_neu_n else 0.0,
        "opinionated_pos_rate_wt": round(wt["positive"] / non_neu_w * 100, 2) if non_neu_w else 0.0,
        "opinionated_neg_rate_wt": round(wt["negative"] / non_neu_w * 100, 2) if non_neu_w else 0.0,
    }


def group_sentiment(rows: list[dict[str, Any]], key: str) -> dict[str, Any]:
    buckets: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        val = r.get(key)
        if val is not None and val != "":
            buckets[str(val)].append(r)
    return {k: sentiment_dist(v) for k, v in sorted(buckets.items(), key=lambda x: -len(x[1]))}


def topic_stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    res: dict[str, Any] = {}
    for t in TOPICS:
        sub = [r for r in rows if t in r["topics"]]
        d = sentiment_dist(sub)
        d["mention_rate_pct"] = round(len(sub) / n * 100, 2) if n else 0.0
        d["avg_replies"] = round(sum(r["reply_count"] for r in sub) / len(sub), 2) if sub else 0.0
        res[t] = d
    return res


def daily_timeline(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_day: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        ts = r.get("ctime", 0)
        if ts < 1763000000:  # ignore invalid/ancient timestamps
            continue
        day = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
        if "2026-11-18" <= day <= "2026-11-30":
            by_day[day].append(r)
    out = []
    for day in sorted(by_day.keys()):
        d = sentiment_dist(by_day[day])
        d["date"] = day
        out.append(d)
    return out


def top_quotes(rows: list[dict[str, Any]], limit: int = 5) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for plat in ["bilibili", "youtube"]:
        p_rows = [r for r in rows if r["platform"] == plat and not r["is_sub_reply"]]
        out[plat] = {}
        for sent in ["positive", "negative", "mixed"]:
            cand = [r for r in p_rows if r["sentiment"] == sent and 15 <= r["text_len"] <= 280]
            cand.sort(key=lambda x: -x["like_count"])
            out[plat][sent] = [
                {
                    "text": c["text"],
                    "like_count": c["like_count"],
                    "video_title": c["video_title"],
                    "video_category": c["video_category"],
                    "topics": c["topics"],
                    "location": c["location"],
                }
                for c in cand[:limit]
            ]
    return out


def main() -> None:
    rows = [json.loads(line) for line in IN_TAGGED.read_text(encoding="utf-8").splitlines() if line.strip()]
    b_rows = [r for r in rows if r["platform"] == "bilibili"]
    y_rows = [r for r in rows if r["platform"] == "youtube"]

    # Unique author stats
    b_authors = {r["author_hash"] for r in b_rows if not r["author_hash"].endswith("_anon")}
    y_authors = {r["author_hash"] for r in y_rows if not r["author_hash"].endswith("_anon")}

    # Bilibili IP top 15
    b_loc_all = group_sentiment(b_rows, "location")
    b_loc_top15 = dict(list(b_loc_all.items())[:15])

    # Zhihu summary if present
    zhihu_meta: dict[str, Any] = {}
    if IN_ZHIHU.exists():
        z_items = json.loads(IN_ZHIHU.read_text(encoding="utf-8"))
        zhihu_meta = {
            "item_count": len(z_items),
            "total_upvotes": sum(x.get("vote_up_count", 0) for x in z_items),
            "total_comments": sum(x.get("comment_count", 0) for x in z_items),
            "top_answers": [
                {
                    "title": x["title"],
                    "vote_up_count": x["vote_up_count"],
                    "comment_count": x["comment_count"],
                    "url": x["url"],
                    "summary_preview": x["summary"][:220],
                }
                for x in z_items[:10]
            ],
        }

    summary = {
        "overview": {
            "total_comments": len(rows),
            "bilibili_comments": len(b_rows),
            "youtube_comments": len(y_rows),
            "bilibili_unique_authors": len(b_authors),
            "youtube_unique_authors": len(y_authors),
            "overall_sentiment": sentiment_dist(rows),
            "bilibili_sentiment": sentiment_dist(b_rows),
            "youtube_sentiment": sentiment_dist(y_rows),
        },
        "by_video_category": {
            "overall": group_sentiment(rows, "video_category"),
            "bilibili": group_sentiment(b_rows, "video_category"),
            "youtube": group_sentiment(y_rows, "video_category"),
        },
        "by_topic": {
            "overall": topic_stats(rows),
            "bilibili": topic_stats(b_rows),
            "youtube": topic_stats(y_rows),
        },
        "timeline_daily": {
            "overall": daily_timeline(rows),
            "bilibili": daily_timeline(b_rows),
            "youtube": daily_timeline(y_rows),
        },
        "who_is_fighting": {
            "by_player_identity_overall": group_sentiment(rows, "player_identity"),
            "by_player_identity_bilibili": group_sentiment(b_rows, "player_identity"),
            "by_player_identity_youtube": group_sentiment(y_rows, "player_identity"),
            "by_author_activity_overall": group_sentiment(rows, "author_activity_tier"),
            "by_author_activity_bilibili": group_sentiment(b_rows, "author_activity_tier"),
            "by_author_activity_youtube": group_sentiment(y_rows, "author_activity_tier"),
            "by_bili_level_tier": group_sentiment(b_rows, "bili_level_tier"),
            "by_bili_vip": group_sentiment(b_rows, "author_is_vip"),
            "by_reply_type_bilibili": group_sentiment(b_rows, "is_sub_reply"),
            "by_reply_type_youtube": group_sentiment(y_rows, "is_sub_reply"),
            "bilibili_top15_locations": b_loc_top15,
        },
        "top_quotes": top_quotes(rows, limit=6),
        "zhihu_reference": zhihu_meta,
    }

    OUT_SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved analysis summary -> {OUT_SUMMARY}")
    ov = summary["overview"]
    print(f"Total: {ov['total_comments']:,} (Bilibili {ov['bilibili_comments']:,} | YouTube {ov['youtube_comments']:,})")
    print("Bilibili Sentiment (Vol %):", ov["bilibili_sentiment"]["volume_pct"])
    print("Bilibili Sentiment (Wt  %):", ov["bilibili_sentiment"]["weighted_pct"])
    print("YouTube  Sentiment (Vol %):", ov["youtube_sentiment"]["volume_pct"])
    print("YouTube  Sentiment (Wt  %):", ov["youtube_sentiment"]["weighted_pct"])


if __name__ == "__main__":
    main()

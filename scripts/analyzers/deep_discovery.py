"""Exploratory bottom-up deep discovery analysis on the full GTA 6 comment corpus.

Discovers unexpected patterns across:
  1. Cross-game reference frame (RDR2, GTA5, GTA4, TLOU2, Cyberpunk 2077, BG3, Zelda, Wukong, etc.)
  2. Global country / language cultural spheres (ZH, EN, ES, DE, KO, JA, PT)
  3. China regional & Overseas Chinese IP comparison (Bilibili IP locations)
  4. Daily topic relay (how the dominant controversy shifted Nov 18 -> Nov 30)
  5. Behavioral forensics (Comment length vs sentiment; Flame-war magnet index)
  6. High-frequency concrete entities & memes

Outputs:
  - data/processed/deep_discovery.json
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
IN_TAGGED = ROOT / "data" / "processed" / "comments_tagged.jsonl"
OUT_DISCOVERY = ROOT / "data" / "processed" / "deep_discovery.json"

GAME_BENCHMARKS: dict[str, re.Pattern[str]] = {
    "GTA 5": re.compile(r"(gta\s*5|gta\s*v\b|五代|给他爱5)", re.I),
    "RDR2 (荒野大镖客2)": re.compile(r"(rdr\s*2|red dead|大表哥|荒野大镖客)", re.I),
    "GTA 4": re.compile(r"(gta\s*4|gta\s*iv\b|四代)", re.I),
    "TLOU2 (最后生还者2)": re.compile(r"(tlou\s*2|last of us|美末|最后生还者)", re.I),
    "Cyberpunk 2077": re.compile(r"(cyberpunk|2077|赛博朋克)", re.I),
    "GTA SA / VC (经典老作)": re.compile(r"(san andreas|vice city|圣安地列斯|罪恶都市|gta\s*sa\b)", re.I),
    "Baldur's Gate 3": re.compile(r"(bg\s*3|baldur|博德之门)", re.I),
    "Zelda BOTW/TOTK": re.compile(r"(zelda|botw|totk|塞尔达|野炊|旷野之息|王国之泪)", re.I),
    "Elden Ring (老头环)": re.compile(r"(elden ring|老头环|艾尔登法环)", re.I),
    "Black Myth: Wukong": re.compile(r"(wukong|黑神话|黑猴|悟空)", re.I),
    "Watch Dogs (看门狗)": re.compile(r"(watch dogs|看门狗)", re.I),
    "Starfield (星空)": re.compile(r"(starfield|星空)", re.I),
}

OVERSEAS_CN_IPS = {
    "美国", "日本", "澳大利亚", "英国", "加拿大", "新加坡", "德国", "韩国",
    "法国", "马来西亚", "新西兰", "中国香港", "中国台湾", "中国澳门",
}
TIER1_CN_IPS = {"北京", "上海", "广东", "浙江", "江苏"}

CONCRETE_MEMES_CN = [
    "露西娅", "露西亚", "杰森", "龟男", "30帧", "60帧", "大表哥", "美末2",
    "M站", "IGN", "DEI", "政治正确", "林子祥", "大葱哥", "PC版", "PS5",
    "搬桌子", "刷墙", "男友模拟器", "打工模拟器", "走路模拟器", "云玩家",
    "实机", "电台", "女权", "女拳", "赛博朋克", "黑神话", "拉玛", "崔佛",
]
CONCRETE_MEMES_EN = [
    "30fps", "30 fps", "60fps", "60 fps", "lucia", "jason", "rdr2", "gta 5",
    "gta 4", "metacritic", "ign", "woke", "dei", "pc", "ps5", "ps5 pro",
    "xbox", "tlou2", "cyberpunk", "trevor", "radio", "story", "ending",
    "physics", "npc", "review bomb", "masterpiece", "overrated", "refund",
    "rockstar",
]


def op_rates(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    pos = sum(1 for r in rows if r["sentiment"] == "positive")
    neg = sum(1 for r in rows if r["sentiment"] == "negative")
    mix = sum(1 for r in rows if r["sentiment"] == "mixed")
    op = pos + neg + mix

    w_pos = sum(r["like_count"] + 1 for r in rows if r["sentiment"] == "positive")
    w_neg = sum(r["like_count"] + 1 for r in rows if r["sentiment"] == "negative")
    w_mix = sum(r["like_count"] + 1 for r in rows if r["sentiment"] == "mixed")
    w_op = w_pos + w_neg + w_mix

    avg_rep = round(sum(r["reply_count"] for r in rows) / n, 2) if n else 0.0
    avg_like = round(sum(r["like_count"] for r in rows) / n, 2) if n else 0.0
    return {
        "count": n,
        "opinionated_count": op,
        "op_pos_vol": round(pos / op * 100, 2) if op else 0.0,
        "op_neg_vol": round(neg / op * 100, 2) if op else 0.0,
        "op_mix_vol": round(mix / op * 100, 2) if op else 0.0,
        "op_pos_wt": round(w_pos / w_op * 100, 2) if w_op else 0.0,
        "op_neg_wt": round(w_neg / w_op * 100, 2) if w_op else 0.0,
        "avg_replies": avg_rep,
        "avg_likes": avg_like,
    }


def main() -> None:
    rows = [json.loads(line) for line in IN_TAGGED.read_text(encoding="utf-8").splitlines() if line.strip()]
    b_rows = [r for r in rows if r["platform"] == "bilibili"]
    y_rows = [r for r in rows if r["platform"] == "youtube"]
    y_en = [r for r in y_rows if r.get("region_lang", "en") == "en"]

    # 1. Cross-game comparison matrix
    game_comp: dict[str, Any] = {}
    for gname, pat in GAME_BENCHMARKS.items():
        b_match = [r for r in b_rows if pat.search(r["text"])]
        y_match = [r for r in y_en if pat.search(r["text"])]
        game_comp[gname] = {
            "total": len(b_match) + len(y_match),
            "bilibili": op_rates(b_match),
            "youtube_en": op_rates(y_match),
        }

    # 2. Global 7-region / language comparison
    by_region: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        lang = r.get("region_lang") or ("zh" if r["platform"] == "bilibili" else "en")
        by_region[lang].append(r)

    region_stats: dict[str, Any] = {}
    for lang, sub in sorted(by_region.items(), key=lambda x: -len(x[1])):
        d = op_rates(sub)
        # Top-liked sample comments for qualitative inspection
        top_c = sorted([r for r in sub if not r["is_sub_reply"] and r["text_len"] >= 12], key=lambda x: -x["like_count"])[:3]
        d["top_samples"] = [{"likes": c["like_count"], "sentiment": c["sentiment"], "text": c["text"][:140]} for c in top_c]
        region_stats[lang] = d

    # 3. China Regional & Overseas Chinese IP comparison (Bilibili)
    cn_groups: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in b_rows:
        loc = r.get("location", "")
        if not loc:
            continue
        if loc in OVERSEAS_CN_IPS:
            cn_groups["海外及港澳台华人IP"].append(r)
        elif loc in TIER1_CN_IPS:
            cn_groups["国内一线/沿海强省(北上广浙苏)"].append(r)
        else:
            cn_groups["国内其他省份"].append(r)
    cn_geo_stats = {k: op_rates(v) for k, v in cn_groups.items()}

    # Also top overseas IPs individually
    overseas_detail: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in b_rows:
        loc = r.get("location", "")
        if loc in OVERSEAS_CN_IPS:
            overseas_detail[loc].append(r)
    overseas_top = {k: op_rates(v) for k, v in sorted(overseas_detail.items(), key=lambda x: -len(x[1]))[:10]}

    # 4. Daily Topic Relay (Nov 18 -> Nov 30)
    topics_list = [
        "story_characters_dei",
        "tech_perf_30fps",
        "gameplay_pacing",
        "open_world_craft",
        "media_vs_player_score",
        "platform_price_pc",
        "community_meta_war",
    ]
    day_buckets: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        ts = r.get("ctime", 0)
        if ts < 1763000000:
            continue
        day = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
        if "2026-11-18" <= day <= "2026-11-30":
            day_buckets[day].append(r)

    topic_relay = []
    for day in sorted(day_buckets.keys()):
        sub = day_buckets[day]
        n = len(sub)
        entry: dict[str, Any] = {"date": day, "total": n}
        for t in topics_list:
            cnt = sum(1 for r in sub if t in r["topics"])
            entry[t] = round(cnt / n * 100, 2) if n else 0.0
        topic_relay.append(entry)

    # 5. Comment Length vs Sentiment
    def len_bucket(n: int) -> str:
        if n < 15:
            return "short_<15"
        if n < 50:
            return "medium_15_49"
        if n < 150:
            return "long_50_149"
        return "essay_150+"

    len_stats: dict[str, Any] = {}
    for plat, p_rows in [("bilibili", b_rows), ("youtube_en", y_en)]:
        buckets: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in p_rows:
            buckets[len_bucket(r["text_len"])].append(r)
        len_stats[plat] = {k: op_rates(buckets[k]) for k in ["short_<15", "medium_15_49", "long_50_149", "essay_150+"]}

    # 6. Flame-War Magnet Index (avg reply_count on top-level comments by topic)
    flame_magnet: dict[str, Any] = {}
    for plat, p_rows in [("bilibili", b_rows), ("youtube_en", y_en)]:
        top_level = [r for r in p_rows if not r["is_sub_reply"]]
        flame_magnet[plat] = {}
        for t in topics_list:
            sub = [r for r in top_level if t in r["topics"]]
            flame_magnet[plat][t] = {
                "count": len(sub),
                "avg_replies": round(sum(r["reply_count"] for r in sub) / len(sub), 2) if sub else 0.0,
                "avg_likes": round(sum(r["like_count"] for r in sub) / len(sub), 2) if sub else 0.0,
            }

    # 7. Concrete Entities / Memes Frequency
    cn_meme_cnt = {m: sum(1 for r in b_rows if m.lower() in r["text"].lower()) for m in CONCRETE_MEMES_CN}
    en_meme_cnt = {m: sum(1 for r in y_en if m in r["text"].lower()) for m in CONCRETE_MEMES_EN}

    result = {
        "corpus_size": {"total": len(rows), "bilibili": len(b_rows), "youtube": len(y_rows), "youtube_en": len(y_en)},
        "game_comparisons": dict(sorted(game_comp.items(), key=lambda x: -x[1]["total"])),
        "global_regions": region_stats,
        "china_geo_tiers": cn_geo_stats,
        "china_overseas_ips": overseas_top,
        "daily_topic_relay": topic_relay,
        "length_vs_sentiment": len_stats,
        "flame_war_magnet": flame_magnet,
        "top_memes_cn": dict(sorted(cn_meme_cnt.items(), key=lambda x: -x[1])),
        "top_memes_en": dict(sorted(en_meme_cnt.items(), key=lambda x: -x[1])),
    }

    OUT_DISCOVERY.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved deep discovery -> {OUT_DISCOVERY}")
    print("\n=== GLOBAL REGIONS ===")
    for k, d in region_stats.items():
        print(f"  {k:4s}: n={d['count']:6,} | op_pos={d['op_pos_vol']:5.1f}% op_neg={d['op_neg_vol']:5.1f}% | wt_pos={d['op_pos_wt']:5.1f}% wt_neg={d['op_neg_wt']:5.1f}%")
    print("\n=== CHINA GEO TIERS (BILIBILI) ===")
    for k, d in cn_geo_stats.items():
        print(f"  {k:24s}: n={d['count']:6,} | op_pos={d['op_pos_vol']:5.1f}% op_neg={d['op_neg_vol']:5.1f}%")
    print("\n=== TOP COMPARED GAMES ===")
    for g, d in list(result["game_comparisons"].items())[:8]:
        print(f"  {g:22s}: total={d['total']:5,} | Bili={d['bilibili']['count']:4,} (neg={d['bilibili']['op_neg_vol']:4.1f}%) | YT={d['youtube_en']['count']:4,} (neg={d['youtube_en']['op_neg_vol']:4.1f}%)")


if __name__ == "__main__":
    main()

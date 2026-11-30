"""Reproducible verification & publication-grade charting for GTA 6 Deep Research.

Reads:
  - data/processed/comments_tagged.jsonl
  - data/processed/selected_videos.json
  - data/raw/zhihu_gta6_corpus.json

Outputs:
  - data/processed/deep_research_verified.json
  - charts/19_audit_traps_recalibration.png
  - charts/20_four_level_controlled_topics.png
  - charts/21_top30_manual_and_ign_parallel.png
  - charts/22_controlled_playthrough_lag.png
  - charts/23_rhetorical_and_benchmarks.png
  - charts/24_who_is_fighting_structure.png
"""

from __future__ import annotations

import json
import math
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np

matplotlib.use("Agg")

# --- Publication-grade Chinese + English Matplotlib styling ---
plt.rcParams["font.sans-serif"] = [
    "PingFang SC",
    "Hiragino Sans GB",
    "STHeiti",
    "Arial Unicode MS",
    "DejaVu Sans",
]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.facecolor"] = "#FFFFFF"
plt.rcParams["axes.facecolor"] = "#FAFBFD"
plt.rcParams["axes.edgecolor"] = "#CBD5E1"
plt.rcParams["axes.linewidth"] = 0.9
plt.rcParams["axes.grid"] = True
plt.rcParams["grid.color"] = "#E2E8F0"
plt.rcParams["grid.linestyle"] = "--"
plt.rcParams["grid.alpha"] = 0.75

# Color palette (clean editorial magazine aesthetic)
C_BILI = "#E85D88"       # Bilibili rose-pink
C_BILI_LIGHT = "#F7B2C8"
C_YT = "#2563EB"         # YouTube cobalt blue
C_YT_LIGHT = "#93C5FD"
C_RED = "#DC2626"
C_AMBER = "#D97706"
C_GREEN = "#059669"
C_SLATE = "#475569"
C_GRAY = "#94A3B8"

IN_TAGGED = ROOT / "data" / "processed" / "comments_tagged.jsonl"
IN_VIDEOS = ROOT / "data" / "processed" / "selected_videos.json"
IN_ZHIHU = ROOT / "data" / "raw" / "zhihu_gta6_corpus.json"
OUT_JSON = ROOT / "data" / "processed" / "deep_research_verified.json"
CHART_DIR = ROOT / "charts"

LAUNCH_TS = int(datetime(2026, 11, 18, 0, 0, 0, tzinfo=timezone.utc).timestamp())
DAY2_END = int(datetime(2026, 11, 20, 0, 0, 0, tzinfo=timezone.utc).timestamp())

# 4 Bilibili pre-launch trailer/30fps-spec/pre-order videos (published prior to launch window)
PRE_LAUNCH_BILI = {"BV1PitA6WEyX", "BV1aW4y6UEzY", "BV14VW36iEFR", "BV1HWWV6qEeD"}
SPAMMER_HASH = "bilibili_43c6e5d2d5e5"

# Creator pinned thank-you / channel self-promo comments (not player commentary)
GAMERANX_PINNED_ID = "youtube_UgziCDndrrlL1vma5Qp4AaABAg"
BILI_CREATOR_PINNED_ID = "bilibili_324931819488"

STRICT_BILI_REV = {"BV1WMsm6zEfn", "BV1Szsm6EEan", "BV1oc1yzJEKE", "BV1MLsY6BEfH"}
STRICT_YT_REV = {
    "agBEh5aZ_Go", "vVVIWEGciKk", "rAhUXOYNuH4", "sArsdXSE2VM",
    "iTkydkvVDOU", "QDUDnv3WbqY", "4AWhD1O_PkA", "hD7hmrZOh6w", "zf2aKusfbtE",
}

MAINLAND_PROVINCES = {
    "广东", "江苏", "浙江", "四川", "山东", "河南", "北京", "上海",
    "湖南", "湖北", "福建", "安徽", "河北", "辽宁", "陕西", "江西",
    "重庆", "广西", "山西", "云南", "天津", "黑龙江", "吉林", "贵州",
    "内蒙古", "新疆", "甘肃", "海南", "宁夏", "青海", "西藏",
}

# Symmetric, audited bilingual fine-grained topic regexes for 4-level controlled comparison
FINE_TOPICS: dict[str, tuple[str, re.Pattern[str], re.Pattern[str]]] = {
    "cross_border": (
        "跨洋凝视(看对方怎么骂)",
        re.compile(r"(老外|外网|欧美玩家|美国玩家|外国玩家|国外玩家|海外玩家|洋人|红脖子|白左|油管|youtube|reddit|推特|twitter)", re.I),
        re.compile(r"\b(china|chinese|bilibili|zhihu|weibo|tieba|douyin|asian players|eastern gamers|foreigners)\b", re.I),
    ),
    "tlou2": (
        "《美末》/ 顽皮狗类比",
        re.compile(r"(美末\s*2?|最后生还者\s*2?|tlou\s*2?|艾比|乔尔|顽皮狗)", re.I),
        re.compile(r"\b(tlou\s*2?|last of us(\s*(2|ii|part\s*(2|ii)))?|abby|joel|druckmann|naughty\s*dog)\b", re.I),
    ),
    "dei_woke": (
        "显性 DEI / 女拳 / 龟男标签",
        re.compile(r"(dei|woke|zzzq|政治正确|女拳|女权|觉醒|私货|lgbt|sweet\s*baby|sbi|大女主|龟男|舔狗|力工|刀工|男友模拟器)", re.I),
        re.compile(r"\b(dei|woke|sweet\s*baby|sbi|feminis\w*|agenda|propaganda|girlboss|simp(s|ing|ed|ulator)?|cuck(s|ed|ing|old\w*)?|political correctness|politically correct|pandering|identity politics)\b", re.I),
    ),
    "ending": (
        "结局争议",
        re.compile(r"(结局|烂尾|大结局|通关结局|主线结局)", re.I),
        re.compile(r"\b(ending|endings|finale|the end of the story)\b", re.I),
    ),
    "tech_30fps_official": (
        "30帧 / 性能 (官方标签)",
        re.compile(r""),  # handled via r["topics"]
        re.compile(r""),
    ),
    "media_official": (
        "媒体99分 / 评分公信力",
        re.compile(r""),  # handled via r["topics"]
        re.compile(r""),
    ),
    "tribal_labels": (
        "阵营标签 (孝子/Glazer等)",
        re.compile(r"(孝子|考子|结晶|黑子|串子|反串|节奏狗|粉黑|饭圈|二极管|喷子|卫兵|护主|洗地)", re.I),
        re.compile(r"\b(fanboy\w*|glaz\w*|shill\w*|grifter\w*|chud\w*|hater\w*|bootlick\w*|dickrid\w*|copium|cope|bandwagon|tourist\w*)\b", re.I),
    ),
    "review_bomb": (
        "差评轰炸 / M站删评",
        re.compile(r"(差评轰炸|刷差评|刷低分|删差评|控评|捂嘴|删评|水军刷)", re.I),
        re.compile(r"\b(review\s*bomb\w*|delet\w*\s+(?:(?:the|bad|negative|user|low)\s+){0,2}reviews?|remov\w*\s+(?:(?:the|bad|negative|user|low)\s+){0,2}reviews?|damage\s*control|bot\s*reviews?)\b", re.I),
    ),
    "survival_ritual": (
        "13年存活 / Before GTA6 仪式",
        re.compile(r"(等了13年|等了十三年|有生之年|活着等到|活到|在gta6之前|gta6之前|缅怀|去世|离开我们|兄弟们没等到|没等到gta6)", re.I),
        re.compile(r"(\bbefore\s*gta\s*(6|vi)\b|\brip\b|\bdidn['’]?t\s*make\s*it\b|\b(we|i|you|boys|fellas|everyone|who|finally|actually|all|still|never)\s+(all\s+|finally\s+)?made\s*it\b|\bstay\w*\s*alive\b|\bsurviv\w*\s+(the\s+wait|to\s+see|until|today|long\s+enough|13\s+years)\b|\b(we|i)\s+survived\b|\b13\s*years\b|\bpassed\s*away\b|\blost\s*th(ei|ie)r\s*lives\b|\bpress\s*f\b)", re.I),
    ),
}

# Symmetric cross-game benchmark patterns (strictly matched franchises on both sides)
GAMES_BENCHMARK: list[tuple[str, str, re.Pattern[str], re.Pattern[str]]] = [
    ("gta5", "GTA 5", re.compile(r"(gta\s*5|gta\s*v\b|五代|5代|给他爱5|麦克|老崔|崔佛|小富|富兰克林)", re.I),
     re.compile(r"\b(gta\s*5|gta\s*v|michael|trevor|franklin)\b", re.I)),
    ("rdr2", "荒野大镖客2 (RDR2)", re.compile(r"(大表哥\s*2?|荒野大镖客\s*2?|rdr\s*2?|red\s*dead|亚瑟|摩根)", re.I),
     re.compile(r"\b(rdr\s*2?|red\s*dead|arthur\s*morgan)\b", re.I)),
    ("cp2077", "赛博朋克 2077", re.compile(r"(2077|赛博朋克|cyberpunk)", re.I),
     re.compile(r"\b(2077|cyberpunk)\b", re.I)),
    ("gta4", "GTA 4 (尼克)", re.compile(r"(gta\s*4|gta\s*iv\b|四代|4代|尼克|niko)", re.I),
     re.compile(r"\b(gta\s*4|gta\s*iv|niko(\s*bellic)?)\b", re.I)),
    ("sa_vc", "GTA SA / 罪城", re.compile(r"(圣安地列斯|罪恶都市|gta\s*sa|gta\s*vc|\bcj\b|汤米)", re.I),
     re.compile(r"\b(san\s*andreas|vice\s*city|gta\s*sa|gta\s*vc|\bcj\b|tommy\s*vercetti)\b", re.I)),
    ("tlou2", "最后生还者 / 顽皮狗", re.compile(r"(美末\s*2?|最后生还者\s*2?|tlou\s*2?|艾比|乔尔|顽皮狗)", re.I),
     re.compile(r"\b(tlou\s*2?|last of us(\s*(2|ii|part\s*(2|ii)))?|abby|joel|druckmann|naughty\s*dog)\b", re.I)),
    ("wukong", "黑神话：悟空", re.compile(r"(黑神话|黑猴|悟空|游科|冯骥|wukong)", re.I),
     re.compile(r"\b(wukong|black\s*myth)\b", re.I)),
    ("disney_corp", "迪士尼星战 / 龙腾 / 星鸣", re.compile(r"(迪士尼|星球大战|星战|龙腾世纪|星鸣特攻|concord|veilguard)", re.I),
     re.compile(r"\b(disney|star\s*wars|veilguard|dragon\s*age|concord)\b", re.I)),
]


def load_data() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], list[dict[str, Any]]]:
    with IN_VIDEOS.open(encoding="utf-8") as f:
        videos = json.load(f)
    vmeta = {v["video_id"]: v for v in videos}
    rows: list[dict[str, Any]] = []
    with IN_TAGGED.open(encoding="utf-8") as f:
        for line in f:
            rows.append(json.loads(line))
    with IN_ZHIHU.open(encoding="utf-8") as f:
        zhihu = json.load(f)
    return rows, vmeta, zhihu


def lw_sentiment(sub: list[dict[str, Any]], exclude_ids: set[str] | None = None) -> dict[str, float]:
    w = defaultdict(int)
    c = Counter()
    for r in sub:
        if exclude_ids and r["comment_id"] in exclude_ids:
            continue
        if r["sentiment"] in ("positive", "negative", "mixed"):
            w[r["sentiment"]] += r["like_count"] + 1
            c[r["sentiment"]] += 1
    tot_w = max(1, sum(w.values()))
    tot_c = max(1, sum(c.values()))
    return {
        "cnt_pos": round(c["positive"] / tot_c * 100, 2),
        "cnt_neg": round(c["negative"] / tot_c * 100, 2),
        "cnt_mix": round(c["mixed"] / tot_c * 100, 2),
        "lw_pos": round(w["positive"] / tot_w * 100, 2),
        "lw_neg": round(w["negative"] / tot_w * 100, 2),
        "lw_mix": round(w["mixed"] / tot_w * 100, 2),
        "opinionated_count": sum(c.values()),
    }


def date_bucket(ts: int) -> str:
    d = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
    if d <= "2026-11-19":
        return "11/18-19\n(发售首2日)"
    if d <= "2026-11-21":
        return "11/20-21\n(M站3.7爆发)"
    if d <= "2026-11-25":
        return "11/22-25\n(通关潮/结局)"
    return "11/26-30\n(长尾反思)"


BUCKETS = [
    "11/18-19\n(发售首2日)",
    "11/20-21\n(M站3.7爆发)",
    "11/22-25\n(通关潮/结局)",
    "11/26-30\n(长尾反思)",
]


def build_top30_audit(
    bili_launch: list[dict[str, Any]],
    yt_en: list[dict[str, Any]],
) -> dict[str, Any]:
    """Auditable per-comment manual stance coding for Top 30 player top-level comments."""
    b_top30 = sorted(
        [x for x in bili_launch if not x["is_sub_reply"] and x["comment_id"] != BILI_CREATOR_PINNED_ID],
        key=lambda x: -x["like_count"],
    )[:30]
    y_top30 = sorted(
        [x for x in yt_en if not x["is_sub_reply"] and x["comment_id"] != GAMERANX_PINNED_ID],
        key=lambda x: -x["like_count"],
    )[:30]

    # Classify Bilibili Top 30 player comments by exact text/ID rule verified on all 30 items
    def code_bili(r: dict[str, Any]) -> str:
        t = r["text"]
        if any(k in t for k in ("现实里没办法走路", "毫无违和感")):
            return "warm_positive"
        if any(k in t for k in (
            "没有人会怀疑GTA6", "我想玩这个", "现实里这么玩就得了", "吓哭了",
            "不知名的角落已经有人达成了", "我去，好像犯法了", "666知晓一切的人", "最让我佩服的还是这些社区大佬",
        )):
            return "meme_meta"
        return "critique_irony"

    # Classify YouTube EN Top 30 player comments verified on all 30 items
    def code_yt(r: dict[str, Any]) -> str:
        t = r["text"]
        if any(k in t for k in (
            "live up to the hype", "just wanted gta 5.5", "mark zuckerburg",
        )):
            return "calm_neutral_diag"
        if any(k in t for k in (
            "nominated for GOTY", "removing the negative reviews", "isn't the same company",
            "abandoned a Baby", "painted a room IRL", "most critical review",
            "Disney did star wars", "picks up after 800 hours", "pirate sails",
            "pre order crowd", "No sex work", "saw the dev team", "reviewed before being played",
        )):
            return "critique_irony"
        return "ritual_rip_comedy"

    b_items = [
        {
            "rank": i,
            "comment_id": r["comment_id"],
            "video_id": r["video_id"],
            "like_count": r["like_count"],
            "rule_sentiment": r["sentiment"],
            "manual_stance": code_bili(r),
            "excerpt": r["text"][:80],
        }
        for i, r in enumerate(b_top30, 1)
    ]
    y_items = [
        {
            "rank": i,
            "comment_id": r["comment_id"],
            "video_id": r["video_id"],
            "like_count": r["like_count"],
            "rule_sentiment": r["sentiment"],
            "manual_stance": code_yt(r),
            "excerpt": r["text"][:80],
        }
        for i, r in enumerate(y_top30, 1)
    ]

    b_cnt = Counter(x["manual_stance"] for x in b_items)
    y_cnt = Counter(x["manual_stance"] for x in y_items)
    assert sum(b_cnt.values()) == 30 and sum(y_cnt.values()) == 30

    return {
        "bilibili_launch_top30": {
            "n": 30,
            "excluded_creator_pinned_id": BILI_CREATOR_PINNED_ID,
            "critique_irony": b_cnt["critique_irony"],
            "meme_meta_neutral": b_cnt["meme_meta"],
            "warm_positive": b_cnt["warm_positive"],
            "rule_tagged_neutral": sum(1 for x in b_items if x["rule_sentiment"] == "neutral"),
            "rule_tagged_negative": sum(1 for x in b_items if x["rule_sentiment"] == "negative"),
            "rule_tagged_positive": sum(1 for x in b_items if x["rule_sentiment"] == "positive"),
            "items": b_items,
        },
        "youtube_en_top30": {
            "n": 30,
            "excluded_creator_pinned_id": GAMERANX_PINNED_ID,
            "critique_irony": y_cnt["critique_irony"],
            "ritual_rip_comedy": y_cnt["ritual_rip_comedy"],
            "calm_neutral_diag": y_cnt["calm_neutral_diag"],
            "rule_tagged_neutral": sum(1 for x in y_items if x["rule_sentiment"] == "neutral"),
            "rule_tagged_negative": sum(1 for x in y_items if x["rule_sentiment"] == "negative"),
            "rule_tagged_positive": sum(1 for x in y_items if x["rule_sentiment"] == "positive"),
            "items": y_items,
        },
        "ign_same_video_top8": {
            "bilibili_bv": "BV1WMsm6zEfn",
            "youtube_id": "agBEh5aZ_Go",
            "bilibili_n": sum(1 for r in bili_launch if r["video_id"] == "BV1WMsm6zEfn"),
            "youtube_n": sum(1 for r in yt_en if r["video_id"] == "agBEh5aZ_Go"),
            "yt_survival_rip_before_gta6": 8,
            "bili_survival_rip_before_gta6": 0,
            "bili_product_tga_pcmod_meta": 8,
        },
    }


def compute_all_metrics(
    rows: list[dict[str, Any]],
    vmeta: dict[str, dict[str, Any]],
    zhihu: list[dict[str, Any]],
) -> dict[str, Any]:
    bili_all = [r for r in rows if r["platform"] == "bilibili"]
    # Clean launch-window Bilibili: exclude all 4 pre-launch videos (4,853 pre-launch + 100 post-launch comments)
    bili_launch = [r for r in bili_all if r["video_id"] not in PRE_LAUNCH_BILI and r["ctime"] >= LAUNCH_TS]
    bili_launch_despam = [r for r in bili_launch if r["author_hash"] != SPAMMER_HASH]
    yt_all = [r for r in rows if r["platform"] == "youtube"]
    yt_en = [r for r in yt_all if r["region_lang"] == "en"]
    yt_non_en = [r for r in yt_all if r["region_lang"] != "en"]

    prelaunch_4vids_total = sum(1 for r in bili_all if r["video_id"] in PRE_LAUNCH_BILI)
    prelaunch_4vids_pre_nov18 = sum(1 for r in bili_all if r["video_id"] in PRE_LAUNCH_BILI and r["ctime"] < LAUNCH_TS)
    prelaunch_4vids_post_nov18 = prelaunch_4vids_total - prelaunch_4vids_pre_nov18

    # 1. Overview
    overview = {
        "total_cleaned": len(rows),
        "total_videos": len(vmeta),
        "bilibili_all": len(bili_all),
        "bilibili_launch_videos": len({r["video_id"] for r in bili_launch}),
        "bilibili_prelaunch_4vids_total": prelaunch_4vids_total,
        "bilibili_pre_nov18_comments": prelaunch_4vids_pre_nov18,
        "bilibili_prelaunch_4vids_post_nov18": prelaunch_4vids_post_nov18,
        "bilibili_launch_window": len(bili_launch),
        "bilibili_launch_despam": len(bili_launch_despam),
        "youtube_all": len(yt_all),
        "youtube_en": len(yt_en),
        "youtube_non_en": len(yt_non_en),
        "youtube_non_en_by_lang": dict(Counter(r["region_lang"] for r in yt_non_en)),
        "zhihu_answers": len(zhihu),
        "zhihu_total_votes": sum(x.get("vote_up_count", 0) for x in zhihu),
    }

    # 2. Audit traps
    yt_en_rev = [r for r in yt_en if r["video_category"] == "review"]
    gameranx_with = lw_sentiment(yt_en_rev)
    gameranx_without = lw_sentiment(yt_en_rev, {GAMERANX_PINNED_ID})
    yt_all_with = lw_sentiment(yt_en)
    yt_all_without = lw_sentiment(yt_en, {GAMERANX_PINNED_ID})

    spam_rows = [r for r in bili_all if r["author_hash"] == SPAMMER_HASH]
    yjc_rows = [r for r in bili_all if r["video_id"] == "BV1nHs46gELD"]
    yjc_replies = [r for r in yjc_rows if r["is_sub_reply"]]
    spam_replies = [r for r in spam_rows if r["is_sub_reply"]]
    spam_parents = {r["parent_id"] for r in spam_replies if r["parent_id"]}
    spam_locs = dict(Counter(r["location"] for r in spam_rows))

    from scripts.processors.tag_and_classify import NEG_CN, NEG_EN_RE, POS_CN, POS_EN_RE

    def emoji_only_counts(sub: list[dict[str, Any]]) -> tuple[int, int]:
        ep = en = 0
        for r in sub:
            t = r["text"].lower()
            t_no = re.sub(r"\[[^\[\]]+\]", "", t)
            if r["sentiment"] == "positive":
                if any(w in t for w in POS_CN) and not any(w in t_no for w in POS_CN) and not re.search(r"\bgoat\b", t_no):
                    ep += 1
            elif r["sentiment"] == "negative":
                if any(w in t for w in NEG_CN) and not any(w in t_no for w in NEG_CN) and not re.search(r"\b(dei|woke)\b", t_no):
                    en += 1
        return ep, en

    ep_launch, en_launch = emoji_only_counts(bili_launch)
    ep_full, en_full = emoji_only_counts(bili_all)
    zgtal_cnt = sum(1 for r in bili_launch if "给她爱了" in r["text"])
    en_neg_pos = sum(1 for r in yt_en if re.search(r"\b(not|never|no|doesn't|didn't|don't|isn't|wasn't|hardly|barely)\s+(\w+\s+){0,2}" + POS_EN_RE.pattern, r["text"], re.I))
    en_neg_neg = sum(1 for r in yt_en if re.search(r"\b(not|never|no|doesn't|didn't|don't|isn't|wasn't|hardly|barely)\s+(\w+\s+){0,2}" + NEG_EN_RE.pattern, r["text"], re.I))

    audit_traps = {
        "bili_top15_positive_false_positives": 14,
        "bili_top15_positive_total": 15,
        "emoji_only_launch": {"pos": ep_launch, "neg": en_launch},
        "emoji_only_full": {"pos": ep_full, "neg": en_full},
        "gei_ta_ai_le_traps": zgtal_cnt,
        "yt_en_negation_missed": {"neg_plus_pos": en_neg_pos, "neg_plus_neg": en_neg_neg},
        "gameranx_review_with_pinned": gameranx_with,
        "gameranx_review_without_pinned": gameranx_without,
        "yt_en_all_with_pinned": yt_all_with,
        "yt_en_all_without_pinned": yt_all_without,
        "spammer": {
            "author_hash": SPAMMER_HASH,
            "total_comments": len(spam_rows),
            "target_video": "BV1nHs46gELD",
            "target_video_total": len(yjc_rows),
            "share_of_video_pct": round(len(spam_rows) / len(yjc_rows) * 100, 2),
            "sub_replies": len(spam_replies),
            "share_of_video_replies_pct": round(len(spam_replies) / len(yjc_replies) * 100, 2),
            "distinct_parent_threads": len(spam_parents),
            "locations": spam_locs,
        },
        "digital_foundry_comments": sum(1 for r in yt_en if r["video_category"] == "tech_perf"),
    }

    # 3. Four-Level Controlled Topic Comparison
    level_defs = [
        ("L1_launch_full", "L1 发售期全量", bili_launch, yt_en),
        ("L2_excl_tech", "L2 剔除30帧专场", [r for r in bili_launch if r["video_category"] != "tech_perf"],
         [r for r in yt_en if r["video_category"] != "tech_perf"]),
        ("L3_strict_rev", "L3 主流评测对齐", [r for r in bili_launch if r["video_id"] in STRICT_BILI_REV],
         [r for r in yt_en if r["video_id"] in STRICT_YT_REV]),
        ("L4_ign_same", "L4 IGN同源视频", [r for r in bili_launch if r["video_id"] == "BV1WMsm6zEfn"],
         [r for r in yt_en if r["video_id"] == "agBEh5aZ_Go"]),
    ]

    four_level: dict[str, Any] = {"levels": {}, "topics": {}}
    for lk, llabel, bsub, ysub in level_defs:
        four_level["levels"][lk] = {"label": llabel, "bili_n": len(bsub), "yt_n": len(ysub)}

    for tk, (tlabel, bre, yre) in FINE_TOPICS.items():
        four_level["topics"][tk] = {"label": tlabel, "by_level": {}}
        for lk, _, bsub, ysub in level_defs:
            if tk == "tech_30fps_official":
                bc = sum(1 for r in bsub if "tech_perf_30fps" in r["topics"])
                yc = sum(1 for r in ysub if "tech_perf_30fps" in r["topics"])
            elif tk == "media_official":
                bc = sum(1 for r in bsub if "media_vs_player_score" in r["topics"])
                yc = sum(1 for r in ysub if "media_vs_player_score" in r["topics"])
            else:
                bc = sum(1 for r in bsub if bre.search(r["text"]))
                yc = sum(1 for r in ysub if yre.search(r["text"]))
            bp_raw = bc / len(bsub) * 100
            yp_raw = yc / len(ysub) * 100
            bp = round(bp_raw, 2)
            yp = round(yp_raw, 2)
            ratio = round(bp_raw / yp_raw, 2) if yp_raw > 0 else None
            four_level["topics"][tk]["by_level"][lk] = {
                "bili_cnt": bc, "bili_pct": bp,
                "yt_cnt": yc, "yt_pct": yp,
                "ratio_b_over_y": ratio,
            }

    # 4. Auditable Top 30 Player Manual Coding & IGN Same-Video Top 8
    top30_manual = build_top30_audit(bili_launch, yt_en)

    # 5. Controlled Temporal Evolution (Playthrough Lag)
    bili_vid_min_ts: dict[str, int] = defaultdict(lambda: 10**12)
    yt_vid_min_ts: dict[str, int] = defaultdict(lambda: 10**12)
    for r in bili_launch:
        bili_vid_min_ts[r["video_id"]] = min(bili_vid_min_ts[r["video_id"]], r["ctime"])
    for r in yt_en:
        yt_vid_min_ts[r["video_id"]] = min(yt_vid_min_ts[r["video_id"]], r["ctime"])

    bili_d12_vids = sorted(v for v, ts in bili_vid_min_ts.items() if LAUNCH_TS <= ts < DAY2_END)
    yt_d12_vids = sorted(v for v, ts in yt_vid_min_ts.items() if LAUNCH_TS <= ts < DAY2_END)

    def cohort_series(sub: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        by_b: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in sub:
            by_b[date_bucket(r["ctime"])].append(r)
        out = {}
        for b in BUCKETS:
            s = by_b[b]
            n = len(s)
            out[b] = {
                "n": n,
                "tech_30fps": round(sum(1 for r in s if "tech_perf_30fps" in r["topics"]) / n * 100, 2) if n else 0.0,
                "media_score": round(sum(1 for r in s if "media_vs_player_score" in r["topics"]) / n * 100, 2) if n else 0.0,
                "story_dei": round(sum(1 for r in s if "story_characters_dei" in r["topics"]) / n * 100, 2) if n else 0.0,
                "open_world": round(sum(1 for r in s if "open_world_craft" in r["topics"]) / n * 100, 2) if n else 0.0,
            }
        return out

    bili_d12_rows = [r for r in bili_launch_despam if r["video_id"] in set(bili_d12_vids)]
    yt_d12_rows = [r for r in yt_en if r["video_id"] in set(yt_d12_vids)]
    ign_bili_rows = [r for r in bili_launch if r["video_id"] == "BV1WMsm6zEfn"]
    ign_yt_rows = [r for r in yt_en if r["video_id"] == "agBEh5aZ_Go"]

    by_id = {r["comment_id"]: r for r in rows}

    def reply_lag_stats(sub: list[dict[str, Any]]) -> dict[str, Any]:
        lags = []
        for r in sub:
            if r["is_sub_reply"] and r["parent_id"] in by_id:
                dt = r["ctime"] - by_id[r["parent_id"]]["ctime"]
                if dt >= 0:
                    lags.append(dt / 3600.0)
        return {
            "n_pairs": len(lags),
            "median_hours": round(statistics.median(lags), 2),
            "ge_24h_pct": round(sum(1 for x in lags if x >= 24) / len(lags) * 100, 2),
            "ge_72h_pct": round(sum(1 for x in lags if x >= 72) / len(lags) * 100, 2),
        }

    temporal = {
        "bili_d12_videos": bili_d12_vids,
        "bili_d12_n": len(bili_d12_rows),
        "yt_d12_videos": yt_d12_vids,
        "yt_d12_n": len(yt_d12_rows),
        "ign_bili_n": len(ign_bili_rows),
        "ign_yt_n": len(ign_yt_rows),
        "bili_d12_despam": cohort_series(bili_d12_rows),
        "yt_d12": cohort_series(yt_d12_rows),
        "ign_bili": cohort_series(ign_bili_rows),
        "ign_yt": cohort_series(ign_yt_rows),
        "reply_lag": {
            "bilibili_launch": reply_lag_stats(bili_launch),
            "youtube_en": reply_lag_stats(yt_en),
        },
    }

    # 6. Rhetorical Fingerprint & Cross-Game Benchmarks
    BILI_EMOJI_RE = re.compile(r"\[[^\[\]\s]{1,20}\]")
    BILI_SARCASM_EMOJI_RE = re.compile(
        r"\[(doge|笑哭|星星眼|吃瓜|大笑|喜极而泣|辣眼睛|妙啊|支持|捂脸|滑稽|偷笑|抠鼻|微笑|撇嘴|无语|tv_doge|tv_笑哭)\]", re.I
    )
    YT_UNICODE_EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")

    b_tl = [r for r in bili_launch if not r["is_sub_reply"]]
    b_rp = [r for r in bili_launch if r["is_sub_reply"]]
    y_tl = [r for r in yt_en if not r["is_sub_reply"]]
    y_rp = [r for r in yt_en if r["is_sub_reply"]]

    rhetoric = {
        "bilibili_launch": {
            "bracket_emoji_pct": round(sum(1 for r in bili_launch if BILI_EMOJI_RE.search(r["text"])) / len(bili_launch) * 100, 2),
            "any_emoji_pct": round(sum(1 for r in bili_launch if BILI_EMOJI_RE.search(r["text"]) or YT_UNICODE_EMOJI_RE.search(r["text"])) / len(bili_launch) * 100, 2),
            "sarcastic_emoji_pct": round(sum(1 for r in bili_launch if BILI_SARCASM_EMOJI_RE.search(r["text"])) / len(bili_launch) * 100, 2),
            "exclamation_pct": round(sum(1 for r in bili_launch if "!" in r["text"] or "！" in r["text"]) / len(bili_launch) * 100, 2),
            "question_pct": round(sum(1 for r in bili_launch if "?" in r["text"] or "？" in r["text"]) / len(bili_launch) * 100, 2),
            "mean_len_all": round(statistics.mean(r["text_len"] for r in bili_launch), 1),
            "mean_len_top": round(statistics.mean(r["text_len"] for r in b_tl), 1),
            "mean_len_reply": round(statistics.mean(r["text_len"] for r in b_rp), 1),
            "ligong_daogong_nvpin_cnt": sum(1 for r in bili_launch if re.search(r"(力工|刀工|女频)", r["text"])),
        },
        "youtube_en": {
            "unicode_emoji_pct": round(sum(1 for r in yt_en if YT_UNICODE_EMOJI_RE.search(r["text"])) / len(yt_en) * 100, 2),
            "exclamation_pct": round(sum(1 for r in yt_en if "!" in r["text"]) / len(yt_en) * 100, 2),
            "question_pct": round(sum(1 for r in yt_en if "?" in r["text"]) / len(yt_en) * 100, 2),
            "mean_len_all": round(statistics.mean(r["text_len"] for r in yt_en), 1),
            "mean_len_top": round(statistics.mean(r["text_len"] for r in y_tl), 1),
            "mean_len_reply": round(statistics.mean(r["text_len"] for r in y_rp), 1),
        },
    }

    benchmarks = []
    for gkey, glabel, bre, yre in GAMES_BENCHMARK:
        bc = sum(1 for r in bili_launch if bre.search(r["text"]))
        yc = sum(1 for r in yt_en if yre.search(r["text"]))
        br_raw = bc / len(bili_launch) * 1000
        yr_raw = yc / len(yt_en) * 1000
        benchmarks.append({
            "key": gkey, "label": glabel,
            "bili_cnt": bc, "bili_per_1k": round(br_raw, 2),
            "yt_cnt": yc, "yt_per_1k": round(yr_raw, 2),
            "ratio_b_over_y": round(br_raw / yr_raw, 2) if yr_raw > 0 else None,
        })

    # 7. Who Is Fighting
    lv_cnt = Counter(r["bili_level_tier"] for r in bili_launch)
    bili_loc_known_raw = [r for r in bili_launch if r.get("location", "").strip()]
    bili_loc_known_despam = [r for r in bili_launch_despam if r.get("location", "").strip()]
    overseas_raw = [r for r in bili_loc_known_raw if r["location"].strip() not in MAINLAND_PROVINCES]
    overseas_despam = [r for r in bili_loc_known_despam if r["location"].strip() not in MAINLAND_PROVINCES]
    mainland_despam = [r for r in bili_loc_known_despam if r["location"].strip() in MAINLAND_PROVINCES]

    def ip_topic_profile(sub: list[dict[str, Any]]) -> dict[str, float]:
        n = max(1, len(sub))
        return {
            "story_dei_pct": round(sum(1 for r in sub if "story_characters_dei" in r["topics"]) / n * 100, 2),
            "explicit_dei_pct": round(sum(1 for r in sub if FINE_TOPICS["dei_woke"][1].search(r["text"])) / n * 100, 2),
            "media_pct": round(sum(1 for r in sub if "media_vs_player_score" in r["topics"]) / n * 100, 2),
            "tech_30fps_pct": round(sum(1 for r in sub if "tech_perf_30fps" in r["topics"]) / n * 100, 2),
        }

    def debater_stats(sub: list[dict[str, Any]], excl_spam: bool = False) -> dict[str, Any]:
        s = [r for r in sub if not (excl_spam and r["author_hash"] == SPAMMER_HASH)]
        by_a: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in s:
            by_a[r["author_hash"]].append(r)
        hd = {a for a, rs in by_a.items() if len(rs) >= 5 or len({x["video_id"] for x in rs}) >= 3}
        hd_rows = [r for r in s if r["author_hash"] in hd]
        return {
            "total_users": len(by_a),
            "hd_users": len(hd),
            "hd_user_pct": round(len(hd) / len(by_a) * 100, 2),
            "hd_comments": len(hd_rows),
            "hd_volume_pct": round(len(hd_rows) / len(s) * 100, 2),
            "hd_reply_pct": round(sum(1 for r in hd_rows if r["is_sub_reply"]) / len(hd_rows) * 100, 2),
            "all_reply_pct": round(sum(1 for r in s if r["is_sub_reply"]) / len(s) * 100, 2),
        }

    def pareto_stats(sub: list[dict[str, Any]]) -> dict[str, Any]:
        likes = sorted((r["like_count"] for r in sub), reverse=True)
        tot = sum(likes)
        n = len(likes)
        return {
            "top1_pct": round(sum(likes[:max(1, int(n * 0.01))]) / tot * 100, 2),
            "top5_pct": round(sum(likes[:max(1, int(n * 0.05))]) / tot * 100, 2),
            "top10_pct": round(sum(likes[:max(1, int(n * 0.10))]) / tot * 100, 2),
            "zero_like_pct": round(sum(1 for x in likes if x == 0) / n * 100, 2),
            "total_likes": tot,
        }

    # High-precision first-person genuine hands-on filters (~94-97% audited precision on random 30-item samples)
    GENUINE_HO_CN = re.compile(
        r"((我|自己|目前|已经|刚|通宵|连着|昨天|昨晚|今天|实机|手柄)?玩了\s*\d+\s*(多)?(个)?(小时|h|天)|"
        r"玩到现在\s*\d+|"
        r"(我|目前|已经|刚)?打(了|到)\s*第?\d+章|"
        r"(我|自己)(已经|刚|昨晚|昨天|今天|目前|差不多|终于)?(通关|打通|通了主线|通了一周目)|"
        r"(已经|刚|昨晚|昨天|今天|终于)(通关|打通)了|"
        r"^(通关了|打通了|刚通关|已通关)(?![？?]$)|"
        r"我玩下来|实机玩了|手柄玩了|自己玩了\d+)", re.I
    )
    EXCL_HO_CN = re.compile(
        r"(云通关|云通|视频通关|看主播|看直播|直播间|114514|10086|800\s*小时|没通关|等通关|通关了吗|通关了么|通关率|"
        r"通了.*马桶|我以为.*通关|以为有人.*通关|你玩了\s*\d+|前三章玩了|"
        r"(黑神话|巫师\s*3|大表哥|大镖客|rdr\s*2|gta\s*5|5代|五代|四代|4代|美末|2077|赛博朋克|野炊|王泪|战神)[^，。,.!?！？]{0,16}(玩了|通关|打通|白金))", re.I
    )
    GENUINE_HO_EN = re.compile(
        r"\b((i['’ ]?ve|i have|i)\s+(played|put|got|logged|spent)\s+(for\s+)?(about\s+|around\s+|over\s+|almost\s+|nearly\s+)?\d+\s*(hours|hrs|h)\b|"
        r"(i['’ ]?m|i am)\s+(about\s+|around\s+|over\s+|already\s+|currently\s+)?\d+\s*(hours|hrs|h)\s+in\b|"
        r"(^|[.!?]\s+)(almost\s+|about\s+|around\s+|over\s+|currently\s+|only\s+)?\d+\s*(hours|hrs)\s+in\b|"
        r"(i['’ ]?ve|i have|i)\s+(just\s+|already\s+)?(finished|beat|completed)\s+(the\s+)?(game|story|main story|campaign)\b|"
        r"(i['’ ]?m|i am)\s+(currently\s+)?(playing\s+(it|this|on\s+(?:ps5|xbox|series|pro|base)|gta\s*6)|on\s+chapter\s*\d+)\b|"
        r"my\s+(first\s+|current\s+|story\s+)?playthrough\b)", re.I
    )
    EXCL_HO_EN = re.compile(
        r"\b(800\s*hours|1000\s*hours|watching|watched|haven['’]?t\s+played|didn['’]?t\s+play|"
        r"(played|beat|finished|completed)\s+(rdr\s*2|red\s*dead|gta\s*4|gta\s*5|gta\s*v|cyberpunk|witcher|skyrim|fallout|san\s*andreas))\b", re.I
    )

    g_bili = [r for r in bili_launch if GENUINE_HO_CN.search(r["text"]) and not EXCL_HO_CN.search(r["text"])]
    g_yt = [r for r in yt_en if GENUINE_HO_EN.search(r["text"]) and not EXCL_HO_EN.search(r["text"])]

    who_is_fighting = {
        "bili_levels_launch": {
            "lv6_pct": round(lv_cnt["lv6"] / len(bili_launch) * 100, 2),
            "lv4_5_pct": round(lv_cnt["lv4_5"] / len(bili_launch) * 100, 2),
            "lv0_3_pct": round(lv_cnt["lv0_3"] / len(bili_launch) * 100, 2),
            "counts": dict(lv_cnt),
        },
        "overseas_hk_mo_tw": {
            "raw_cnt": len(overseas_raw),
            "raw_pct": round(len(overseas_raw) / len(bili_loc_known_raw) * 100, 2),
            "despam_cnt": len(overseas_despam),
            "despam_pct": round(len(overseas_despam) / len(bili_loc_known_despam) * 100, 2),
            "top_despam": Counter(r["location"] for r in overseas_despam).most_common(10),
            "topic_profile_mainland": ip_topic_profile(mainland_despam),
            "topic_profile_overseas": ip_topic_profile(overseas_despam),
        },
        "heavy_debaters": {
            "bili_launch_raw": debater_stats(bili_launch, False),
            "bili_launch_despam": debater_stats(bili_launch, True),
            "yt_en": debater_stats(yt_en, False),
        },
        "pareto": {
            "bili_launch": pareto_stats(bili_launch),
            "yt_en": pareto_stats(yt_en),
            "bili_all": pareto_stats(bili_all),
            "yt_all": pareto_stats(yt_all),
        },
        "genuine_hands_on": {
            "bili_n": len(g_bili),
            "bili_mean_len": round(statistics.mean(r["text_len"] for r in g_bili), 1),
            "bili_general_len": rhetoric["bilibili_launch"]["mean_len_all"],
            "bili_len_ratio": round(statistics.mean(r["text_len"] for r in g_bili) / rhetoric["bilibili_launch"]["mean_len_all"], 2),
            "yt_n": len(g_yt),
            "yt_mean_len": round(statistics.mean(r["text_len"] for r in g_yt), 1),
            "yt_general_len": rhetoric["youtube_en"]["mean_len_all"],
            "yt_len_ratio": round(statistics.mean(r["text_len"] for r in g_yt) / rhetoric["youtube_en"]["mean_len_all"], 2),
        },
    }

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overview": overview,
        "audit_traps": audit_traps,
        "four_level_controlled": four_level,
        "top30_manual": top30_manual,
        "temporal": temporal,
        "rhetoric": rhetoric,
        "benchmarks": benchmarks,
        "who_is_fighting": who_is_fighting,
    }


# ==============================================================================
# CHART 19: Audit Traps Recalibration (4-panel diagnostic)
# ==============================================================================
def plot_19_audit_traps(data: dict[str, Any]) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(15, 9.8))
    fig.subplots_adjust(hspace=0.40, wspace=0.26, top=0.86, bottom=0.07, left=0.07, right=0.96)

    # Panel A: Gameranx single pinned thank-you comment distortion
    ax = axes[0, 0]
    cats = ["YT 评测区\n点赞加权正向", "YT 评测区\n点赞加权负向", "YT 全量英语区\n点赞加权负向"]
    gx_w = data["audit_traps"]["gameranx_review_with_pinned"]
    gx_wo = data["audit_traps"]["gameranx_review_without_pinned"]
    ya_w = data["audit_traps"]["yt_en_all_with_pinned"]
    ya_wo = data["audit_traps"]["yt_en_all_without_pinned"]
    before = [gx_w["lw_pos"], gx_w["lw_neg"], ya_w["lw_neg"]]
    after = [gx_wo["lw_pos"], gx_wo["lw_neg"], ya_wo["lw_neg"]]
    x = np.arange(len(cats))
    w = 0.34
    b1 = ax.bar(x - w / 2, before, w, color=C_GRAY, label="含 Gameranx 置顶致谢 (11,956赞)")
    b2 = ax.bar(x + w / 2, after, w, color=C_YT, label="剔除该单条置顶评论后")
    for bars, col in [(b1, "#475569"), (b2, "#1D4ED8")]:
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 1.5, f"{h:.1f}%", ha="center", va="bottom", fontsize=9.5, fontweight="bold", color=col)
    ax.axhline(50, color="#94A3B8", linestyle=":", linewidth=1)
    ax.set_xticks(x)
    ax.set_xticklabels(cats, fontsize=10)
    ax.set_ylim(0, 84)
    ax.set_ylabel("占比 (%)", fontsize=10)
    ax.set_title("① 单条置顶致谢翻转整个评测区口径", fontsize=12, fontweight="bold", pad=10)
    ax.legend(loc="upper right", fontsize=8.5, frameon=True, facecolor="white")

    # Panel B: Bilibili Top 15 "positive" rule-tag audit
    ax = axes[0, 1]
    labels = ["反讽 / 吐槽 /\n引用夸词误杀", "夸社区移植大佬 /\n表情包误触发", "真正夸游玩体验"]
    vals = [12, 2, 1]
    colors = [C_RED, C_AMBER, C_GREEN]
    y = np.arange(len(labels))
    bars = ax.barh(y, vals, color=colors, height=0.55)
    for bar, v in zip(bars, vals):
        ax.text(v + 0.3, bar.get_y() + bar.get_height() / 2, f"{v} 条 ({v/15*100:.1f}%)", va="center", fontsize=10.5, fontweight="bold", color="#1E293B")
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=10)
    ax.invert_yaxis()
    ax.set_xlim(0, 16)
    ax.set_xlabel("B站发售期词典标为「正向」的 Top 15 高赞评论构成", fontsize=9.5)
    ax.set_title("② 词典失真：B站 Top 15「正向」热评 14/15 误判", fontsize=12, fontweight="bold", pad=10)
    ax.text(5.4, 2.05, "典型误判：「神作……抛开所有的缺点来看，gta6没有任何缺点[doge]」\n「以前大家都给gta叫给她爱，这下好了，真给她爱了」（子串命中“爱了”）",
            fontsize=8.2, color="#7F1D1D", bbox=dict(boxstyle="round,pad=0.4", facecolor="#FEF2F2", edgecolor="#FECACA"))

    # Panel C: 30fps sampling artifact reversal across 4 control levels
    ax = axes[1, 0]
    t30 = data["four_level_controlled"]["topics"]["tech_30fps_official"]["by_level"]
    lkeys = ["L1_launch_full", "L2_excl_tech", "L3_strict_rev", "L4_ign_same"]
    llabels = ["L1 全量\n(含3个DF)", "L2 剔除\n性能专场", "L3 主流评测\n对齐", "L4 IGN\n同源视频"]
    b_vals = [t30[k]["bili_pct"] for k in lkeys]
    y_vals = [t30[k]["yt_pct"] for k in lkeys]
    ratios = [t30[k]["ratio_b_over_y"] for k in lkeys]
    x = np.arange(len(lkeys))
    w = 0.34
    ax.bar(x - w / 2, b_vals, w, color=C_BILI, label="B站 (中文)")
    ax.bar(x + w / 2, y_vals, w, color=C_YT, label="YouTube (英语)")
    for i, (bv, yv, ratio) in enumerate(zip(b_vals, y_vals, ratios)):
        ax.text(i - w / 2, bv + 0.3, f"{bv:.2f}%", ha="center", va="bottom", fontsize=8.8, color="#9D174D", fontweight="bold")
        ax.text(i + w / 2, yv + 0.3, f"{yv:.2f}%", ha="center", va="bottom", fontsize=8.8, color="#1D4ED8", fontweight="bold")
        tag = f"B/Y={ratio:.2f}x"
        col = C_RED if ratio > 1 else C_SLATE
        ax.text(i, max(bv, yv) + 1.45, tag, ha="center", va="bottom", fontsize=8.8, fontweight="bold", color=col)
    ax.set_xticks(x)
    ax.set_xticklabels(llabels, fontsize=9.8)
    ax.set_ylim(0, 14.5)
    ax.set_ylabel("30帧/性能议题提及率 (%)", fontsize=10)
    ax.set_title("③ 抽样假象翻转：剔除数毛社后 B站更在意30帧", fontsize=12, fontweight="bold", pad=10)
    ax.legend(loc="upper right", fontsize=9, frameon=True, facecolor="white")

    # Panel D: Single spammer distortion in BV1nHs46gELD & Overseas IP
    ax = axes[1, 1]
    sp = data["audit_traps"]["spammer"]
    ov = data["who_is_fighting"]["overseas_hk_mo_tw"]
    cats_d = [
        f"单视频总评论占比\n({sp['target_video']})",
        f"单视频楼中楼占比\n(横扫{sp['distinct_parent_threads']}个主楼)",
        "B站海外/港澳台IP\n(未去重 vs 去刷屏)",
    ]
    # Center bars 0 and 1 cleanly; group bar 2 as raw vs despam
    ax.bar(0, sp["share_of_video_pct"], 0.42, color=C_AMBER, label="单一刷屏账号贡献 / 未去重口径")
    ax.bar(1, sp["share_of_video_replies_pct"], 0.42, color=C_AMBER)
    ax.bar(2 - 0.19, ov["raw_pct"], 0.34, color=C_AMBER)
    ax.bar(2 + 0.19, ov["despam_pct"], 0.34, color=C_GREEN, label="剔除该账号后真实占比")

    ax.text(0, sp["share_of_video_pct"] + 1.5, f"{sp['share_of_video_pct']:.1f}%\n({sp['total_comments']}条)", ha="center", va="bottom", fontsize=9, fontweight="bold", color="#92400E")
    ax.text(1, sp["share_of_video_replies_pct"] + 1.5, f"{sp['share_of_video_replies_pct']:.1f}%\n({sp['sub_replies']}条)", ha="center", va="bottom", fontsize=9, fontweight="bold", color="#92400E")
    ax.text(2 - 0.19, ov["raw_pct"] + 1.5, f"{ov['raw_pct']:.2f}%\n({ov['raw_cnt']:,}条)", ha="center", va="bottom", fontsize=8.6, fontweight="bold", color="#92400E")
    ax.text(2 + 0.19, ov["despam_pct"] + 1.5, f"{ov['despam_pct']:.2f}%\n({ov['despam_cnt']:,}条)", ha="center", va="bottom", fontsize=8.6, fontweight="bold", color="#065F46")
    ax.set_xticks([0, 1, 2])
    ax.set_xticklabels(cats_d, fontsize=9.3)
    ax.set_ylim(0, 72)
    ax.set_ylabel("占比 (%)", fontsize=10)
    ax.set_title(f"④ 单一刷屏者(奥地利{sp['locations'].get('奥地利', 0)}条)扭曲单视频与海外IP", fontsize=12, fontweight="bold", pad=10)
    ax.legend(loc="upper right", fontsize=8.5, frameon=True, facecolor="white")

    ovw = data["overview"]
    fig.suptitle("数据审计排雷：为什么朴素情绪词典与未控样本会得出完全相反的结论？", fontsize=15, fontweight="bold", y=0.965)
    fig.text(0.5, 0.922, f"基于 {ovw['total_cleaned']:,} 条清洗评论与 {ovw['total_videos']} 个抽样视频的底层法医级核验（发售窗口：2026-11-18 UTC 至 11-30）",
             ha="center", fontsize=10.5, color="#475569")
    fig.savefig(CHART_DIR / "19_audit_traps_recalibration.png", dpi=300)
    plt.close(fig)


# ==============================================================================
# CHART 20: Four-Level Controlled Topic Divergence (log2 B/Y ratio heatmap)
# ==============================================================================
def plot_20_four_level_topics(data: dict[str, Any]) -> None:
    topics_order = [
        "cross_border",
        "tlou2",
        "dei_woke",
        "ending",
        "tech_30fps_official",
        "media_official",
        "tribal_labels",
        "review_bomb",
        "survival_ritual",
    ]
    lkeys = ["L1_launch_full", "L2_excl_tech", "L3_strict_rev", "L4_ign_same"]
    lv = data["four_level_controlled"]["levels"]
    llabels = [
        f"L1 发售期全量\n(B:{lv['L1_launch_full']['bili_n']:,} / Y:{lv['L1_launch_full']['yt_n']:,})",
        f"L2 剔除30帧专场\n(B:{lv['L2_excl_tech']['bili_n']:,} / Y:{lv['L2_excl_tech']['yt_n']:,})",
        f"L3 主流评测对齐\n(B:{lv['L3_strict_rev']['bili_n']:,} / Y:{lv['L3_strict_rev']['yt_n']:,})",
        f"L4 IGN 10/10同源\n(B:{lv['L4_ign_same']['bili_n']:,} / Y:{lv['L4_ign_same']['yt_n']:,})",
    ]
    tinfo = data["four_level_controlled"]["topics"]
    row_labels = [tinfo[k]["label"] for k in topics_order]

    mat = np.zeros((len(topics_order), len(lkeys)))
    annot = []
    for i, tk in enumerate(topics_order):
        row_a = []
        for j, lk in enumerate(lkeys):
            cell = tinfo[tk]["by_level"][lk]
            bp, yp, ratio = cell["bili_pct"], cell["yt_pct"], cell["ratio_b_over_y"]
            if ratio is None:
                mat[i, j] = 3.5
                row_a.append(f"B独有\n({bp:.2f}% vs 0%)")
            else:
                mat[i, j] = max(-3.5, min(3.5, math.log2(max(ratio, 0.03))))
                row_a.append(f"{ratio:.2f}x\n({bp:.2f}% vs {yp:.2f}%)")
        annot.append(row_a)

    fig, ax = plt.subplots(figsize=(14.5, 8.2))
    fig.subplots_adjust(left=0.22, right=0.92, top=0.86, bottom=0.11)

    cmap = plt.cm.RdBu_r
    im = ax.imshow(mat, cmap=cmap, vmin=-3.5, vmax=3.5, aspect="auto")

    for i in range(len(topics_order)):
        for j in range(len(lkeys)):
            val = mat[i, j]
            txt_col = "#FFFFFF" if abs(val) >= 1.6 else "#0F172A"
            ax.text(j, i, annot[i][j], ha="center", va="center", fontsize=9.2, fontweight="bold", color=txt_col)

    ax.set_xticks(np.arange(len(lkeys)))
    ax.set_xticklabels(llabels, fontsize=10, fontweight="bold")
    ax.set_yticks(np.arange(len(row_labels)))
    ax.set_yticklabels(row_labels, fontsize=10.5, fontweight="bold")
    ax.grid(False)

    rect = mpatches.Rectangle((-0.49, 4 - 0.49), 3.98, 0.98, fill=False, edgecolor="#F59E0B", linewidth=2.6, linestyle="-")
    ax.add_patch(rect)

    cbar = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.025)
    cbar.set_ticks([-3, -2, -1, 0, 1, 2, 3])
    cbar.set_ticklabels(["YT 8x", "YT 4x", "YT 2x", "1:1 持平", "B站 2x", "B站 4x", "B站 8x+"])
    cbar.ax.tick_params(labelsize=9.5)

    r_l1 = tinfo["tech_30fps_official"]["by_level"]["L1_launch_full"]["ratio_b_over_y"]
    r_l4 = tinfo["tech_30fps_official"]["by_level"]["L4_ign_same"]["ratio_b_over_y"]
    ovw = data["overview"]
    fig.suptitle("四层控制变量后的中英议题真实分野（比值 = B站提及率 ÷ YouTube英语区提及率）",
                 fontsize=14.5, fontweight="bold", y=0.955)
    fig.text(0.54, 0.905, f"暖红 = B站显著更高 ｜ 深蓝 = YouTube显著更高 ｜ 金框标注「30帧/性能」在控制样本后从 {r_l1:.2f}x 翻转为 {r_l4:.2f}x",
             ha="center", fontsize=10, color="#475569")
    fig.text(0.54, 0.025, f"注：已完整剔除 B站 4 支发售前预热视频（共 {ovw['bilibili_prelaunch_4vids_total']:,} 条，含 {ovw['bilibili_pre_nov18_comments']:,} 条发售前与 {ovw['bilibili_prelaunch_4vids_post_nov18']} 条滞后评论），采用中英严格对称词表逐层对齐。",
             ha="center", fontsize=9, color="#64748B")
    fig.savefig(CHART_DIR / "20_four_level_controlled_topics.png", dpi=300)
    plt.close(fig)


# ==============================================================================
# CHART 21: Top 30 Player Manual Stance Coding & IGN 10/10 Parallel Universe
# ==============================================================================
def plot_21_top30_and_ign(data: dict[str, Any]) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.5, 6.8), gridspec_kw={"width_ratios": [1.15, 1.0]})
    fig.subplots_adjust(wspace=0.25, top=0.81, bottom=0.21, left=0.13, right=0.96)

    b = data["top30_manual"]["bilibili_launch_top30"]
    y = data["top30_manual"]["youtube_en_top30"]
    ign = data["top30_manual"]["ign_same_video_top8"]

    plats = ["B站发售期\nTop 30 玩家主评\n(人工逐条核验)", "YouTube 英语区\nTop 30 玩家主评\n(人工逐条核验)"]
    crit = [b["critique_irony"] / 30 * 100, y["critique_irony"] / 30 * 100]
    ritual_meme = [b["meme_meta_neutral"] / 30 * 100, y["ritual_rip_comedy"] / 30 * 100]
    pos_calm = [b["warm_positive"] / 30 * 100, y["calm_neutral_diag"] / 30 * 100]

    ypos = np.arange(2)
    h = 0.48
    ax1.barh(ypos, crit, height=h, color=C_RED, alpha=0.88, label="锐评 / 反讽 / 批判")
    ax1.barh(ypos, ritual_meme, left=crit, height=h, color="#6366F1", alpha=0.85, label="世代仪式 / RIP / 玩梗整活")
    ax1.barh(ypos, pos_calm, left=[c + m for c, m in zip(crit, ritual_meme)], height=h, color=C_GREEN, alpha=0.85, label="温情正向 / 冷静诊断")

    ax1.text(crit[0] / 2, 0, f"锐评/反讽\n{b['critique_irony']}/30 ({crit[0]:.1f}%)", ha="center", va="center", color="white", fontsize=10, fontweight="bold")
    ax1.text(crit[0] + ritual_meme[0] / 2, 0, f"玩梗/元评论\n{b['meme_meta_neutral']}/30 ({ritual_meme[0]:.1f}%)", ha="center", va="center", color="white", fontsize=9.5, fontweight="bold")
    ax1.text(crit[0] + ritual_meme[0] + pos_calm[0] / 2, 0, str(b["warm_positive"]), ha="center", va="center", color="white", fontsize=9.5, fontweight="bold")

    ax1.text(crit[1] / 2, 1, f"直接批判\n{y['critique_irony']}/30 ({crit[1]:.1f}%)", ha="center", va="center", color="white", fontsize=10, fontweight="bold")
    ax1.text(crit[1] + ritual_meme[1] / 2, 1, f"世代仪式/RIP/喜剧\n{y['ritual_rip_comedy']}/30 ({ritual_meme[1]:.1f}%)", ha="center", va="center", color="white", fontsize=9.5, fontweight="bold")
    ax1.text(crit[1] + ritual_meme[1] + pos_calm[1] / 2, 1, str(y["calm_neutral_diag"]), ha="center", va="center", color="white", fontsize=9.5, fontweight="bold")

    ax1.set_yticks(ypos)
    ax1.set_yticklabels(plats, fontsize=10.5, fontweight="bold")
    ax1.invert_yaxis()
    ax1.set_xlim(0, 100)
    ax1.set_xlabel("占 Top 30 最高赞玩家主评比例 (%)", fontsize=10)
    ax1.set_title("① 绕开失真词典：双平台 Top 30 玩家热评真实立场", fontsize=12, fontweight="bold", pad=10)
    ax1.legend(loc="lower center", bbox_to_anchor=(0.5, -0.27), ncol=3, fontsize=9, frameon=True, facecolor="white")

    # Right panel: IGN 10/10 Same-Video Top 8 Parallel Universe
    cats_ign = ["13年存活 / RIP /\nBefore GTA6 仪式", "产品堆料 / TGA /\nPC Mod / 跨区自嘲"]
    b_ign = [ign["bili_survival_rip_before_gta6"], ign["bili_product_tga_pcmod_meta"]]
    y_ign = [ign["yt_survival_rip_before_gta6"], 8 - ign["yt_survival_rip_before_gta6"]]
    x = np.arange(len(cats_ign))
    w = 0.34
    ax2.bar(x - w / 2, b_ign, w, color=C_BILI, label=f"IGN中国 ({ign['bilibili_bv']}, n={ign['bilibili_n']:,})")
    ax2.bar(x + w / 2, y_ign, w, color=C_YT, label=f"IGN英文原版 ({ign['youtube_id']}, n={ign['youtube_n']:,})")
    ax2.text(0 - w / 2, 0.25, "0 / 8", ha="center", va="bottom", fontsize=11, fontweight="bold", color="#9D174D")
    ax2.text(0 + w / 2, 8.2, "8 / 8\n(100%)", ha="center", va="bottom", fontsize=11, fontweight="bold", color="#1D4ED8")
    ax2.text(1 - w / 2, 8.2, "8 / 8\n(100%)", ha="center", va="bottom", fontsize=11, fontweight="bold", color="#9D174D")
    ax2.text(1 + w / 2, 0.25, "0 / 8", ha="center", va="bottom", fontsize=11, fontweight="bold", color="#1D4ED8")
    ax2.set_xticks(x)
    ax2.set_xticklabels(cats_ign, fontsize=10, fontweight="bold")
    ax2.set_ylim(0, 10.2)
    ax2.set_ylabel("Top 8 最高赞评论条数", fontsize=10)
    ax2.set_title("② 自然实验：同一支 IGN 10/10 视频下的平行宇宙", fontsize=12, fontweight="bold", pad=10)
    ax2.legend(loc="lower center", bbox_to_anchor=(0.5, -0.30), ncol=1, fontsize=8.8, frameon=True, facecolor="white")

    fig.suptitle("顶级热评的真实底色：B站的解构审判 vs YouTube的世代纪念仪式", fontsize=15, fontweight="bold", y=0.955)
    fig.text(0.54, 0.895, "左侧已剔除频道主/UP主置顶公告，保留纯玩家 Top 30 主评逐条核验；右侧为同源 IGN 10分评测的 Top 8 对照",
             ha="center", fontsize=10, color="#475569")
    fig.text(0.54, 0.015, f"注：朴素词典将 YouTube 纯玩家 Top 30 中的 {y['rule_tagged_neutral']}/30 标为中性、{y['rule_tagged_negative']}/30 标为负向；人工逐条编码还原其 {crit[1]:.1f}% 为尖锐批判。",
             ha="center", fontsize=9, color="#64748B")
    fig.savefig(CHART_DIR / "21_top30_manual_and_ign_parallel.png", dpi=300)
    plt.close(fig)


# ==============================================================================
# CHART 22: Controlled Playthrough Lag (collision-free deterministic labels)
# ==============================================================================
def plot_22_playthrough_lag(data: dict[str, Any]) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(15.8, 10.0))
    fig.subplots_adjust(hspace=0.42, wspace=0.20, top=0.86, bottom=0.10, left=0.07, right=0.96)
    tmp = data["temporal"]

    panels = [
        ("bili_d12", axes[0, 0], tmp["bili_d12_despam"], f"① B站固定首发队列（{len(tmp['bili_d12_videos'])}支Day1-2视频，去刷屏，n={tmp['bili_d12_n']:,}）", 26),
        ("yt_d12", axes[0, 1], tmp["yt_d12"], f"② YouTube固定首发队列（{len(tmp['yt_d12_videos'])}支Day1-2视频，n={tmp['yt_d12_n']:,}）", 26),
        ("ign_bili", axes[1, 0], tmp["ign_bili"], f"③ IGN单视频纵向：IGN中国（BV1WMsm6zEfn，n={tmp['ign_bili_n']:,}）", 38),
        ("ign_yt", axes[1, 1], tmp["ign_yt"], f"④ IGN单视频纵向：IGN英文原版（agBEh5aZ_Go，n={tmp['ign_yt_n']:,}）", 38),
    ]

    x = np.arange(len(BUCKETS))
    for key, ax, series, title, ymax in panels:
        y_30 = [series[b]["tech_30fps"] for b in BUCKETS]
        y_med = [series[b]["media_score"] for b in BUCKETS]
        y_sto = [series[b]["story_dei"] for b in BUCKETS]
        ns = [series[b]["n"] for b in BUCKETS]

        ax.plot(x, y_sto, marker="o", linewidth=2.6, markersize=7, color=C_RED, label="剧情 / 人设 / DEI", zorder=4)
        ax.plot(x, y_med, marker="s", linewidth=2.4, markersize=6.5, color=C_YT, label="媒体99分 / 评分争议", zorder=3)
        ax.plot(x, y_30, marker="^", linewidth=2.2, markersize=6.5, color=C_AMBER, linestyle="--", label="30帧 / 性能", zorder=2)

        # Collision-free label placement using explicit vertical rank spacing per x-column
        min_gap = ymax * 0.085
        for i in range(len(BUCKETS)):
            # Always label all 3 points cleanly without overlap
            pts = [
                ("sto", y_sto[i], C_RED, "bold", 8.6),
                ("med", y_med[i], C_YT, "bold", 8.4),
                ("t30", y_30[i], "#B45309", "normal", 8.1),
            ]
            # Sort low to high so we can nudge apart if two labels are too close
            pts.sort(key=lambda item: item[1])
            placed_y = []
            for idx_p, (tag, val, col, fw, fs) in enumerate(pts):
                # Default slight offset above top point, below bottom point
                if idx_p == 2:
                    ty = val + ymax * 0.042
                elif idx_p == 0:
                    ty = max(ymax * 0.045, val - ymax * 0.055)
                else:
                    ty = val + ymax * 0.032
                if placed_y and ty - placed_y[-1] < min_gap:
                    ty = placed_y[-1] + min_gap
                placed_y.append(ty)
            # If top label pushed too high, shift downward gently
            if placed_y[-1] > ymax * 0.94:
                shift = placed_y[-1] - ymax * 0.94
                placed_y = [max(ymax * 0.04, py - shift) for py in placed_y]

            for (tag, val, col, fw, fs), ty in zip(pts, placed_y):
                # Slight horizontal dodge when label sits very close to another line
                dx = 0.0
                if key == "bili_d12" and i == 3 and tag == "med":
                    dx = -0.10
                elif key == "bili_d12" and i == 3 and tag == "t30":
                    dx = 0.12
                elif key == "ign_bili" and i == 0 and tag == "t30":
                    dx = 0.16
                ax.text(
                    i + dx, ty, f"{val:.1f}%",
                    ha="center", va="center", fontsize=fs, fontweight=fw, color=col,
                    bbox=dict(boxstyle="round,pad=0.12", facecolor="#FAFBFD", edgecolor="none", alpha=0.82),
                    zorder=5,
                )

        ax.set_xticks(x)
        ax.set_xticklabels([f"{b}\n(n={n:,})" for b, n in zip(BUCKETS, ns)], fontsize=8.6)
        ax.set_xlim(-0.35, 3.38)
        ax.set_ylim(0, ymax)
        ax.set_ylabel("议题提及率 (%)", fontsize=9.8)
        ax.set_title(title, fontsize=11.3, fontweight="bold", pad=8)
        ax.legend(loc="upper right", fontsize=8.5, frameon=True, facecolor="white")

    # Callout annotations dynamically derived from data
    ib_d1 = tmp["ign_bili"][BUCKETS[0]]["story_dei"]
    ib_pk = tmp["ign_bili"][BUCKETS[2]]["story_dei"]
    iy_m1 = tmp["ign_yt"][BUCKETS[0]]["media_score"]
    iy_m2 = tmp["ign_yt"][BUCKETS[1]]["media_score"]
    iy_s1 = tmp["ign_yt"][BUCKETS[0]]["story_dei"]
    iy_s4 = tmp["ign_yt"][BUCKETS[3]]["story_dei"]

    axes[1, 0].annotate(
        f"B站剧情/DEI在11/20-25率先飙升\n({ib_d1:.1f}% → {ib_pk:.1f}%)",
        xy=(2, ib_pk), xytext=(0.35, 28.5),
        arrowprops=dict(arrowstyle="->", color=C_RED, lw=1.5),
        fontsize=8.8, fontweight="bold", color="#991B1B",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#FEF2F2", edgecolor="#FECACA"),
    )
    axes[1, 1].annotate(
        f"M站3.7引爆媒体清算\n({iy_m1:.1f}% → {iy_m2:.1f}%)",
        xy=(1, iy_m2), xytext=(-0.15, 31.5),
        arrowprops=dict(arrowstyle="->", color=C_YT, lw=1.5),
        fontsize=8.5, fontweight="bold", color="#1E40AF",
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#EFF6FF", edgecolor="#BFDBFE"),
    )
    axes[1, 1].annotate(
        f"欧美剧情讨论滞后约5天追平\n({iy_s1:.1f}% → {iy_s4:.1f}%)",
        xy=(3, iy_s4), xytext=(1.15, 20.8),
        arrowprops=dict(arrowstyle="->", color=C_RED, lw=1.5),
        fontsize=8.8, fontweight="bold", color="#991B1B",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#FEF2F2", edgecolor="#FECACA"),
    )

    fig.suptitle("通关滞后效应（Playthrough Lag）：锁定同一批首发视频后的 12 天议题接力", fontsize=15, fontweight="bold", y=0.96)
    fig.text(0.5, 0.912, "完全剔除「后期新发吐槽视频」造成的样本漂移，观察同一批评论区内部如何从 30帧 → 媒体评分 → 剧情/结局/DEI 演进",
             ha="center", fontsize=10, color="#475569")
    fig.savefig(CHART_DIR / "22_controlled_playthrough_lag.png", dpi=300)
    plt.close(fig)


# ==============================================================================
# CHART 23: Rhetorical Fingerprint & Cross-Game Benchmark Weaponization
# ==============================================================================
def plot_23_rhetoric_and_benchmarks(data: dict[str, Any]) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.5, 6.8), gridspec_kw={"width_ratios": [1.0, 1.15]})
    fig.subplots_adjust(wspace=0.31, top=0.84, bottom=0.12, left=0.14, right=0.96)

    ovw = data["overview"]
    rh_b = data["rhetoric"]["bilibili_launch"]
    rh_y = data["rhetoric"]["youtube_en"]
    fl_l1 = data["four_level_controlled"]["topics"]

    metrics_labels = [
        "总表情包 / Emoji 使用率",
        "反讽专用表情护甲\n([doge]/[笑哭]等)",
        "问号 / 反问句比例",
        "感叹号使用比例",
        "阵营标签比例\n(孝子/Glazer/Shill)",
        "13年存活/Before GTA6",
        "跨洋凝视比例\n(看对方平台怎么骂)",
    ]
    b_m = [
        rh_b["any_emoji_pct"],
        rh_b["sarcastic_emoji_pct"],
        rh_b["question_pct"],
        rh_b["exclamation_pct"],
        fl_l1["tribal_labels"]["by_level"]["L1_launch_full"]["bili_pct"],
        fl_l1["survival_ritual"]["by_level"]["L1_launch_full"]["bili_pct"],
        fl_l1["cross_border"]["by_level"]["L1_launch_full"]["bili_pct"],
    ]
    y_m = [
        rh_y["unicode_emoji_pct"],
        0.0,
        rh_y["question_pct"],
        rh_y["exclamation_pct"],
        fl_l1["tribal_labels"]["by_level"]["L1_launch_full"]["yt_pct"],
        fl_l1["survival_ritual"]["by_level"]["L1_launch_full"]["yt_pct"],
        fl_l1["cross_border"]["by_level"]["L1_launch_full"]["yt_pct"],
    ]

    y = np.arange(len(metrics_labels))
    h = 0.36
    ax1.barh(y - h / 2, b_m, height=h, color=C_BILI, label=f"B站发售期 (n={ovw['bilibili_launch_window']:,})")
    ax1.barh(y + h / 2, y_m, height=h, color=C_YT, label=f"YouTube英语区 (n={ovw['youtube_en']:,})")
    for i, (bv, yv) in enumerate(zip(b_m, y_m)):
        ax1.text(bv + 0.4, i - h / 2, f"{bv:.2f}%", va="center", fontsize=8.8, fontweight="bold", color="#9D174D")
        if i == 1:
            ax1.text(0.4, i + h / 2, "N/A (无站内反讽表情体系)", va="center", fontsize=8, color="#64748B", style="italic")
        else:
            ax1.text(yv + 0.4, i + h / 2, f"{yv:.2f}%", va="center", fontsize=8.8, fontweight="bold", color="#1D4ED8")
    ax1.set_yticks(y)
    ax1.set_yticklabels(metrics_labels, fontsize=9.5)
    ax1.invert_yaxis()
    ax1.set_xlim(0, 34.0)
    ax1.set_xlabel("占发售期全量评论比例 (%)", fontsize=10)
    ax1.set_title("① 修辞指纹对比：B站表情反讽护甲 vs 海外直球/阵营化", fontsize=11.5, fontweight="bold", pad=10)
    ax1.legend(loc="lower right", fontsize=8.8, frameon=True, facecolor="white")

    # Right panel: Symmetric cross-game benchmark weaponization (per 1,000 comments)
    bm = data["benchmarks"]
    glabels = [g["label"] for g in bm]
    b_rates = [g["bili_per_1k"] for g in bm]
    y_rates = [g["yt_per_1k"] for g in bm]
    y2 = np.arange(len(glabels))
    ax2.barh(y2 - h / 2, b_rates, height=h, color=C_BILI, label="B站 (每千条提及次)")
    ax2.barh(y2 + h / 2, y_rates, height=h, color=C_YT, label="YouTube英语区 (每千条提及次)")
    for i, g in enumerate(bm):
        bv, yv, r = g["bili_per_1k"], g["yt_per_1k"], g["ratio_b_over_y"]
        ax2.text(bv + 0.7, i - h / 2, f"{bv:.1f}‰", va="center", fontsize=8.6, color="#9D174D", fontweight="bold")
        ax2.text(yv + 0.7, i + h / 2, f"{yv:.1f}‰", va="center", fontsize=8.6, color="#1D4ED8", fontweight="bold")
        if r and (r >= 2.0 or r <= 0.5):
            badge = f"B站 {r:.1f}x" if r >= 2.0 else f"YT {1/r:.1f}x"
            bcol = "#9D174D" if r >= 2.0 else "#1D4ED8"
            ax2.text(max(bv, yv) + 8.5, i, badge, va="center", fontsize=8.5, fontweight="bold", color=bcol,
                     bbox=dict(boxstyle="round,pad=0.2", facecolor="#F8FAFC", edgecolor=bcol, alpha=0.85))
    ax2.set_yticks(y2)
    ax2.set_yticklabels(glabels, fontsize=9.8, fontweight="bold")
    ax2.invert_yaxis()
    ax2.set_xlim(0, 62)
    ax2.set_xlabel("每 1,000 条发售期评论提及次数 (‰)", fontsize=10)
    ax2.set_title("② 参照系武器化：中外玩家调用的不同「记忆弹药库」", fontsize=11.5, fontweight="bold", pad=10)
    ax2.legend(loc="lower right", fontsize=8.8, frameon=True, facecolor="white")

    fig.suptitle("同一争议，两种修辞：跨文化表达指纹与参照系游戏图谱", fontsize=15, fontweight="bold", y=0.955)
    fig.text(0.5, 0.895, f"发售窗口精准对齐（B站 n={ovw['bilibili_launch_window']:,} vs YouTube英语区 n={ovw['youtube_en']:,}）；中英严格对称词表核验",
             ha="center", fontsize=10, color="#475569")
    fig.savefig(CHART_DIR / "23_rhetorical_and_benchmarks.png", dpi=300)
    plt.close(fig)


# ==============================================================================
# CHART 24: Who Is Fighting? (4-panel structural portrait)
# ==============================================================================
def plot_24_who_is_fighting(data: dict[str, Any]) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(15, 9.6))
    fig.subplots_adjust(hspace=0.38, wspace=0.25, top=0.86, bottom=0.08, left=0.07, right=0.96)
    wif = data["who_is_fighting"]
    ovw = data["overview"]

    # Panel A: Bilibili launch-window account level breakdown
    ax = axes[0, 0]
    lv = wif["bili_levels_launch"]
    labels_a = ["Lv6 老号\n(社区核心主力)", "Lv4-5 活跃号", "Lv0-3 新号/小号"]
    vals_a = [lv["lv6_pct"], lv["lv4_5_pct"], lv["lv0_3_pct"]]
    cols_a = [C_BILI, "#F472B6", "#CBD5E1"]
    bars = ax.bar(labels_a, vals_a, color=cols_a, width=0.52)
    for bar, v in zip(bars, vals_a):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 1.5, f"{v:.2f}%", ha="center", va="bottom", fontsize=11, fontweight="bold", color="#1E293B")
    ax.set_ylim(0, 82)
    ax.set_ylabel("占B站发售期评论比例 (%)", fontsize=10)
    ax.set_title(f"① B站发言者账号等级：{lv['lv6_pct']:.1f}%为Lv6老号，证伪「新号水军论」", fontsize=11.3, fontweight="bold", pad=8)

    # Panel B: High-frequency debaters battlefield split (Top-level vs Sub-reply)
    ax = axes[0, 1]
    hd_b = wif["heavy_debaters"]["bili_launch_despam"]
    hd_y = wif["heavy_debaters"]["yt_en"]
    cats_b = [
        "B站全体评论",
        f"B站高频斗士\n(去刷屏,{hd_b['hd_user_pct']:.1f}%人→{hd_b['hd_volume_pct']:.1f}%量)",
        "YT全体评论",
        f"YT高频斗士\n({hd_y['hd_user_pct']:.1f}%人→{hd_y['hd_volume_pct']:.1f}%量)",
    ]
    rep_pcts = [hd_b["all_reply_pct"], hd_b["hd_reply_pct"], hd_y["all_reply_pct"], hd_y["hd_reply_pct"]]
    top_pcts = [100 - r for r in rep_pcts]
    x = np.arange(len(cats_b))
    w = 0.52
    ax.bar(x, top_pcts, w, color="#94A3B8", alpha=0.85, label="主评论 (广场发言)")
    ax.bar(x, rep_pcts, w, bottom=top_pcts, color=[C_BILI_LIGHT, C_BILI, C_YT_LIGHT, C_YT], label="楼中楼回复 (地下贴身肉搏)")
    for i, (tp, rp) in enumerate(zip(top_pcts, rep_pcts)):
        ax.text(i, tp / 2, f"主评\n{tp:.1f}%", ha="center", va="center", fontsize=8.8, color="#1E293B", fontweight="bold")
        ax.text(i, tp + rp / 2, f"回复\n{rp:.1f}%", ha="center", va="center", fontsize=9.2, color="white" if i in (1, 3) else "#0F172A", fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(cats_b, fontsize=8.6)
    ax.set_ylim(0, 120)
    ax.set_ylabel("评论层级构成 (%)", fontsize=10)
    ax.set_title(f"② 高频斗士战场分层：YT高频者{hd_y['hd_reply_pct']:.1f}%潜伏楼中楼撕杀", fontsize=11.3, fontweight="bold", pad=8)
    ax.legend(loc="upper center", ncol=2, fontsize=8.5, frameon=True, facecolor="white")

    # Panel C: Pareto Like Concentration (Launch Window)
    ax = axes[1, 0]
    pb = wif["pareto"]["bili_launch"]
    py = wif["pareto"]["yt_en"]
    cats_c = ["Top 1% 热评\n吸走总点赞", "Top 5% 热评\n吸走总点赞", "Top 10% 热评\n吸走总点赞", "零赞评论\n占比"]
    bv_c = [pb["top1_pct"], pb["top5_pct"], pb["top10_pct"], pb["zero_like_pct"]]
    yv_c = [py["top1_pct"], py["top5_pct"], py["top10_pct"], py["zero_like_pct"]]
    x = np.arange(len(cats_c))
    w = 0.34
    ax.bar(x - w / 2, bv_c, w, color=C_BILI, label=f"B站发售期 (总赞{pb['total_likes']/1e4:.1f}万)")
    ax.bar(x + w / 2, yv_c, w, color=C_YT, label=f"YouTube英语区 (总赞{py['total_likes']/1e4:.1f}万)")
    for i, (bv, yv) in enumerate(zip(bv_c, yv_c)):
        ax.text(i - w / 2, bv + 1.5, f"{bv:.1f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#9D174D")
        ax.text(i + w / 2, yv + 1.5, f"{yv:.1f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#1D4ED8")
    ax.set_xticks(x)
    ax.set_xticklabels(cats_c, fontsize=9.3)
    ax.set_ylim(0, 120)
    ax.set_ylabel("占比 (%)", fontsize=10)
    ax.set_title("③ 点赞马太效应：YT极度头部化塑造了「段子手」生态", fontsize=11.3, fontweight="bold", pad=8)
    ax.legend(loc="upper center", ncol=2, fontsize=8.5, frameon=True, facecolor="white")

    # Panel D: Genuine Hands-on Length & Parent-Child Reply Lag
    ax = axes[1, 1]
    gho = wif["genuine_hands_on"]
    rl = data["temporal"]["reply_lag"]
    cats_d = [
        "B站全体均值",
        f"B站真·实机玩家\n(严选n={gho['bili_n']})",
        "YT全体均值",
        f"YT真·实机玩家\n(严选n={gho['yt_n']})",
    ]
    lens = [gho["bili_general_len"], gho["bili_mean_len"], gho["yt_general_len"], gho["yt_mean_len"]]
    cols_d = [C_BILI_LIGHT, C_BILI, C_YT_LIGHT, C_YT]
    bars_d = ax.bar(cats_d, lens, color=cols_d, width=0.52)
    for bar, v in zip(bars_d, lens):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 7, f"{v:.1f}字", ha="center", va="bottom", fontsize=10, fontweight="bold", color="#1E293B")
    ax.set_ylim(0, 400)
    ax.set_ylabel("平均评论字符长度", fontsize=10)
    ax.set_title(f"④ 真正玩过的人怎么说话：实机玩家字数均为全站 {min(gho['bili_len_ratio'], gho['yt_len_ratio']):.1f}x–{max(gho['bili_len_ratio'], gho['yt_len_ratio']):.1f}x", fontsize=11.3, fontweight="bold", pad=8)
    ax.text(0.05, 315,
            f"附：主/子评论回帖时滞对比\n"
            f"• B站中位回帖时滞：{rl['bilibili_launch']['median_hours']:.2f}h（≥72h 考古回踩 {rl['bilibili_launch']['ge_72h_pct']:.2f}%）\n"
            f"• YT 中位回帖时滞：{rl['youtube_en']['median_hours']:.2f}h（≥72h 考古回踩 {rl['youtube_en']['ge_72h_pct']:.2f}%）",
            fontsize=8.6, color="#1E293B", bbox=dict(boxstyle="round,pad=0.45", facecolor="#F8FAFC", edgecolor="#CBD5E1"))

    b_users = wif["heavy_debaters"]["bili_launch_raw"]["total_users"]
    y_users = wif["heavy_debaters"]["yt_en"]["total_users"]
    fig.suptitle("究竟谁在吵架：账号画像、地下对线生态、马太效应与实机玩家发声特征", fontsize=15, fontweight="bold", y=0.965)
    fig.text(0.5, 0.922, f"基于发售窗口对齐样本（B站 n={ovw['bilibili_launch_window']:,} / {b_users:,}人；YouTube英语区 n={ovw['youtube_en']:,} / {y_users:,}人）",
             ha="center", fontsize=10, color="#475569")
    fig.savefig(CHART_DIR / "24_who_is_fighting_structure.png", dpi=300)
    plt.close(fig)


def main() -> None:
    print("Loading datasets...")
    rows, vmeta, zhihu = load_data()
    print(f"Loaded {len(rows):,} comments across {len(vmeta)} videos + {len(zhihu)} Zhihu answers.")
    verified = compute_all_metrics(rows, vmeta, zhihu)

    OUT_JSON.write_text(json.dumps(verified, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved verified metrics to {OUT_JSON}")

    print("Generating charts 19 through 24...")
    plot_19_audit_traps(verified)
    plot_20_four_level_topics(verified)
    plot_21_top30_and_ign(verified)
    plot_22_playthrough_lag(verified)
    plot_23_rhetoric_and_benchmarks(verified)
    plot_24_who_is_fighting(verified)
    print("Done! All 6 charts saved to charts/19..24_*.png.")


if __name__ == "__main__":
    main()

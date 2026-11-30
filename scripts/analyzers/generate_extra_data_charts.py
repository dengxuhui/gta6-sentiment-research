"""Generate 6 additional pure-data 300-DPI charts (13 through 18) from comments_tagged.jsonl.

Charts:
  13_bilibili_province_top15.png   - Bilibili Top 15 IP locations: volume & sentiment
  14_hourly_activity_pattern.png   - 24-hour posting rhythm & negative rate (Bilibili CST vs YouTube UTC)
  15_like_distribution_pareto.png  - Like-count tier sentiment & top-1%/5%/10% concentration
  16_topic_cooccurrence_heatmap.png - 7x7 Topic co-occurrence matrix (Bilibili & YouTube)
  17_top_videos_scatter.png        - Per-video scatter plot across all 69 sampled videos
  18_reply_vs_top_level.png        - Top-level vs sub-reply sentiment & length comparison
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

import matplotlib
import matplotlib.pyplot as plt
import numpy as np

matplotlib.use("Agg")

plt.rcParams["font.sans-serif"] = [
    "PingFang SC",
    "Hiragino Sans GB",
    "STHeiti",
    "Arial Unicode MS",
    "DejaVu Sans",
]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.facecolor"] = "#FFFFFF"
plt.rcParams["axes.facecolor"] = "#FAFAFA"
plt.rcParams["axes.edgecolor"] = "#CCCCCC"
plt.rcParams["axes.grid"] = True
plt.rcParams["grid.color"] = "#E6E6E6"
plt.rcParams["grid.linestyle"] = "--"
plt.rcParams["grid.alpha"] = 0.7

ROOT = Path(__file__).resolve().parents[2]
IN_TAGGED = ROOT / "data" / "processed" / "comments_tagged.jsonl"
CHART_DIR = ROOT / "charts"
OUT_EXTRA = ROOT / "data" / "processed" / "extra_charts_stats.json"

TOPICS = [
    "story_characters_dei",
    "gameplay_pacing",
    "tech_perf_30fps",
    "open_world_craft",
    "media_vs_player_score",
    "platform_price_pc",
    "community_meta_war",
]
TOPIC_SHORT = {
    "story_characters_dei": "剧情/DEI",
    "gameplay_pacing": "玩法/节奏",
    "tech_perf_30fps": "30帧/性能",
    "open_world_craft": "开放世界",
    "media_vs_player_score": "媒体/评分",
    "platform_price_pc": "PC/价格",
    "community_meta_war": "云玩/对线",
}


def op_rates(sub: list[dict[str, Any]]) -> tuple[float, float, int]:
    pos = sum(1 for r in sub if r["sentiment"] == "positive")
    neg = sum(1 for r in sub if r["sentiment"] == "negative")
    mix = sum(1 for r in sub if r["sentiment"] == "mixed")
    op = pos + neg + mix
    if op == 0:
        return 0.0, 0.0, 0
    return round(pos / op * 100, 1), round(neg / op * 100, 1), op


def chart_13_province_top15(b_rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_loc: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in b_rows:
        loc = r.get("location", "").strip()
        if loc:
            by_loc[loc].append(r)
    top15 = sorted(by_loc.items(), key=lambda x: -len(x[1]))[:15]

    locs = [k for k, _ in top15]
    cnts = [len(v) for _, v in top15]
    pos_r, neg_r = [], []
    stats_out = []
    for k, v in top15:
        p, n, _ = op_rates(v)
        pos_r.append(p)
        neg_r.append(n)
        stats_out.append({"location": k, "count": len(v), "op_pos": p, "op_neg": n})

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6.4), sharey=True)
    y = np.arange(len(locs))

    ax1.barh(y, cnts, color="#FB7299", height=0.68, alpha=0.9)
    for i, c in enumerate(cnts):
        ax1.text(c + max(cnts) * 0.015, i, f"{c:,}", va="center", fontsize=9, color="#9D174D")
    ax1.set_yticks(y)
    ax1.set_yticklabels(locs, fontsize=10.5)
    ax1.invert_yaxis()
    ax1.set_xlim(0, max(cnts) * 1.18)
    ax1.set_xlabel("评论条数", fontsize=10.5)
    ax1.set_title("① B站 Top 15 IP 属地评论量排行", fontsize=12, fontweight="bold")

    h = 0.36
    ax2.barh(y - h / 2, pos_r, height=h, color="#2E9E6B", label="正向占比(表态)")
    ax2.barh(y + h / 2, neg_r, height=h, color="#D94A4A", label="负向占比(表态)")
    ax2.axvline(50, color="#666666", linestyle=":", linewidth=1.1)
    for i, (pv, nv) in enumerate(zip(pos_r, neg_r)):
        ax2.text(pv + 0.8, i - h / 2, f"{pv:.1f}%", va="center", fontsize=8.5, color="#1F7A4F")
        ax2.text(nv + 0.8, i + h / 2, f"{nv:.1f}%", va="center", fontsize=8.5, color="#B83232")
    ax2.set_xlim(0, 75)
    ax2.set_xlabel("表态评论正/负向占比 (%)", fontsize=10.5)
    ax2.set_title("② 各属地正负向情绪分布", fontsize=12, fontweight="bold")
    ax2.legend(loc="lower right", frameon=True, facecolor="white")

    fig.suptitle("B站评论区 IP 属地 Top 15 数据分布（n = 46,144）", fontsize=14, fontweight="bold", y=0.995)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "13_bilibili_province_top15.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    return {"top15": stats_out}


def chart_14_hourly(b_rows: list[dict[str, Any]], y_rows: list[dict[str, Any]]) -> dict[str, Any]:
    cst = timezone(timedelta(hours=8))
    b_hr: defaultdict[int, list[dict[str, Any]]] = defaultdict(list)
    y_hr: defaultdict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in b_rows:
        if r.get("ctime", 0) > 1763000000:
            h = datetime.fromtimestamp(r["ctime"], tz=cst).hour
            b_hr[h].append(r)
    for r in y_rows:
        if r.get("ctime", 0) > 1763000000:
            h = datetime.fromtimestamp(r["ctime"], tz=timezone.utc).hour
            y_hr[h].append(r)

    hrs = list(range(24))
    b_cnt = [len(b_hr[h]) for h in hrs]
    y_cnt = [len(y_hr[h]) for h in hrs]
    b_neg = [op_rates(b_hr[h])[1] for h in hrs]
    y_neg = [op_rates(y_hr[h])[1] for h in hrs]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(13, 6.8), sharex=True)
    x = np.arange(24)
    w = 0.38
    ax1.bar(x - w / 2, b_cnt, width=w, color="#FB7299", alpha=0.85, label="B站评论量 (北京时间 UTC+8)")
    ax1.bar(x + w / 2, y_cnt, width=w, color="#3B82F6", alpha=0.85, label="YouTube评论量 (UTC 时间)")
    ax1.set_ylabel("评论条数", fontsize=10.5)
    ax1.set_title("① 24 小时发评量分布", fontsize=12, fontweight="bold")
    ax1.legend(loc="upper left", frameon=True, facecolor="white")

    ax2.plot(x, b_neg, marker="o", linewidth=2.2, color="#FB7299", label="B站 负向占比 (UTC+8)")
    ax2.plot(x, y_neg, marker="s", linewidth=2.2, color="#3B82F6", label="YouTube 负向占比 (UTC)")
    ax2.axhline(50, color="#666666", linestyle=":", linewidth=1.1)
    ax2.set_xticks(x)
    ax2.set_xticklabels([f"{h:02d}:00" for h in hrs], fontsize=9, rotation=30)
    ax2.set_ylim(35, 80)
    ax2.set_ylabel("表态评论负向占比 (%)", fontsize=10.5)
    ax2.set_xlabel("小时段", fontsize=10.5)
    ax2.set_title("② 各小时段负向情绪占比曲线", fontsize=12, fontweight="bold")
    ax2.legend(loc="upper right", frameon=True, facecolor="white")

    fig.suptitle("24 小时发评节律与情绪波动数据（B站 UTC+8 vs YouTube UTC）", fontsize=14, fontweight="bold", y=0.995)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "14_hourly_activity_pattern.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    return {
        "bili_peak_hour_cst": int(np.argmax(b_cnt)),
        "bili_peak_count": max(b_cnt),
        "yt_peak_hour_utc": int(np.argmax(y_cnt)),
        "yt_peak_count": max(y_cnt),
    }


def chart_15_like_pareto(b_rows: list[dict[str, Any]], y_rows: list[dict[str, Any]]) -> dict[str, Any]:
    def pareto_shares(rows: list[dict[str, Any]]) -> dict[str, float]:
        likes = sorted([r["like_count"] for r in rows], reverse=True)
        tot = max(1, sum(likes))
        n = len(likes)
        return {
            "top_1pct": round(sum(likes[: max(1, int(n * 0.01))]) / tot * 100, 1),
            "top_5pct": round(sum(likes[: max(1, int(n * 0.05))]) / tot * 100, 1),
            "top_10pct": round(sum(likes[: max(1, int(n * 0.10))]) / tot * 100, 1),
            "zero_like_pct": round(sum(1 for x in likes if x == 0) / n * 100, 1),
        }

    def bucket_name(lk: int) -> str:
        if lk == 0:
            return "0赞"
        if lk < 10:
            return "1–9赞"
        if lk < 100:
            return "10–99赞"
        if lk < 1000:
            return "100–999赞"
        return "1000+赞"

    order = ["0赞", "1–9赞", "10–99赞", "100–999赞", "1000+赞"]
    b_p = pareto_shares(b_rows)
    y_p = pareto_shares(y_rows)

    b_bkt: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    y_bkt: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in b_rows:
        b_bkt[bucket_name(r["like_count"])].append(r)
    for r in y_rows:
        y_bkt[bucket_name(r["like_count"])].append(r)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.6))

    # Left: Pareto concentration
    p_labels = ["Top 1% 热评\n获得点赞占比", "Top 5% 热评\n获得点赞占比", "Top 10% 热评\n获得点赞占比", "0赞评论\n占总评论比例"]
    x1 = np.arange(4)
    w = 0.34
    bv1 = [b_p["top_1pct"], b_p["top_5pct"], b_p["top_10pct"], b_p["zero_like_pct"]]
    yv1 = [y_p["top_1pct"], y_p["top_5pct"], y_p["top_10pct"], y_p["zero_like_pct"]]
    ax1.bar(x1 - w / 2, bv1, width=w, color="#FB7299", label="B站")
    ax1.bar(x1 + w / 2, yv1, width=w, color="#3B82F6", label="YouTube")
    for i, (bv, yv) in enumerate(zip(bv1, yv1)):
        ax1.text(i - w / 2, bv + 1.5, f"{bv:.1f}%", ha="center", fontsize=9, color="#9D174D", fontweight="bold")
        ax1.text(i + w / 2, yv + 1.5, f"{yv:.1f}%", ha="center", fontsize=9, color="#1D4ED8", fontweight="bold")
    ax1.set_xticks(x1)
    ax1.set_xticklabels(p_labels, fontsize=9.5)
    ax1.set_ylim(0, 108)
    ax1.set_ylabel("占比 (%)", fontsize=10.5)
    ax1.set_title("① 点赞头部集中度（二八/马太效应）", fontsize=12, fontweight="bold")
    ax1.legend(loc="upper right", frameon=True, facecolor="white")

    # Right: Negative rate by like tier
    x2 = np.arange(len(order))
    b_neg = [op_rates(b_bkt[k])[1] for k in order]
    y_neg = [op_rates(y_bkt[k])[1] for k in order]
    ax2.plot(x2, b_neg, marker="o", linewidth=2.4, color="#FB7299", label="B站 负向占比")
    ax2.plot(x2, y_neg, marker="s", linewidth=2.4, color="#3B82F6", label="YouTube 负向占比")
    for i, (bv, yv) in enumerate(zip(b_neg, y_neg)):
        ax2.text(i, bv - 4.0, f"{bv:.1f}%", ha="center", fontsize=9, color="#9D174D", fontweight="bold")
        ax2.text(i, yv + 2.2, f"{yv:.1f}%", ha="center", fontsize=9, color="#1D4ED8", fontweight="bold")
    ax2.set_xticks(x2)
    ax2.set_xticklabels([f"{k}\n(B:{len(b_bkt[k]):,}\nY:{len(y_bkt[k]):,})" for k in order], fontsize=8.8)
    ax2.set_ylim(25, 82)
    ax2.set_ylabel("表态评论负向占比 (%)", fontsize=10.5)
    ax2.set_title("② 不同点赞量级评论的负向占比", fontsize=12, fontweight="bold")
    ax2.legend(loc="lower left", frameon=True, facecolor="white")

    fig.suptitle("评论区点赞分布规律：头部集中度与各赞数区间情绪", fontsize=14, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "15_like_distribution_pareto.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    return {"bilibili_pareto": b_p, "youtube_pareto": y_p, "bili_neg_by_tier": dict(zip(order, b_neg)), "yt_neg_by_tier": dict(zip(order, y_neg))}


def chart_16_cooccurrence(b_rows: list[dict[str, Any]], y_rows: list[dict[str, Any]]) -> dict[str, Any]:
    def build_matrix(rows: list[dict[str, Any]]) -> np.ndarray:
        m = np.zeros((len(TOPICS), len(TOPICS)), dtype=int)
        for r in rows:
            ts = r.get("topics") or []
            idxs = [TOPICS.index(t) for t in ts if t in TOPICS]
            for i in idxs:
                for j in idxs:
                    m[i, j] += 1
        return m

    mb = build_matrix(b_rows)
    my = build_matrix(y_rows)
    labels = [TOPIC_SHORT[t] for t in TOPICS]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.2, 6.0))
    for ax, mat, title, cmap in [
        (ax1, mb, "① B站 7×7 议题共现矩阵（条数）", "RdPu"),
        (ax2, my, "② YouTube 7×7 议题共现矩阵（条数）", "Blues"),
    ]:
        # Zero diagonal for color scaling so off-diagonal pairs stand out clearly
        disp = mat.astype(float).copy()
        np.fill_diagonal(disp, np.nan)
        im = ax.imshow(disp, cmap=cmap, aspect="auto")
        ax.set_xticks(np.arange(len(labels)))
        ax.set_yticks(np.arange(len(labels)))
        ax.set_xticklabels(labels, rotation=28, ha="right", fontsize=9.5)
        ax.set_yticklabels(labels, fontsize=9.5)
        ax.grid(False)
        vmax = np.nanmax(disp)
        for i in range(len(labels)):
            for j in range(len(labels)):
                if i == j:
                    ax.text(j, i, f"[{mat[i,j]:,}]", ha="center", va="center", fontsize=8.2, color="#666666", fontweight="bold")
                else:
                    val = mat[i, j]
                    col = "white" if val > vmax * 0.55 else "#222222"
                    ax.text(j, i, f"{val:,}", ha="center", va="center", fontsize=8.5, color=col)
        ax.set_title(title, fontsize=12, fontweight="bold")

    fig.suptitle("七大议题共现热力图：哪些话题最常在同一条评论中同时出现？（对角线为单议题总数）", fontsize=13.5, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "16_topic_cooccurrence_heatmap.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    # Top off-diagonal pairs
    def top_pairs(mat: np.ndarray) -> list[dict[str, Any]]:
        pairs = []
        for i in range(len(TOPICS)):
            for j in range(i + 1, len(TOPICS)):
                pairs.append({"pair": f"{labels[i]} + {labels[j]}", "count": int(mat[i, j])})
        pairs.sort(key=lambda x: -x["count"])
        return pairs[:5]

    return {"bili_top_pairs": top_pairs(mb), "yt_top_pairs": top_pairs(my)}


def chart_17_video_scatter(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_vid: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_vid[f"{r['platform']}:{r['video_id']}"].append(r)

    fig, ax = plt.subplots(figsize=(12.5, 6.2))
    cat_colors = {
        "official_gameplay": "#2E9E6B",
        "clips_memes": "#10B981",
        "review": "#3B82F6",
        "tech_perf": "#F59E0B",
        "controversy": "#EF4444",
        "intl_review": "#8B5CF6",
    }
    cat_labels = {
        "official_gameplay": "官方与实机",
        "clips_memes": "整活与二创",
        "review": "媒体与大UP评测",
        "tech_perf": "技术与性能数毛",
        "controversy": "争议与锐评",
        "intl_review": "多语种国际评测",
    }

    plotted_cats = set()
    points = []
    for k, sub in by_vid.items():
        plat = sub[0]["platform"]
        cat = sub[0]["video_category"]
        n = len(sub)
        _, neg, op = op_rates(sub)
        if op < 20:
            continue
        avg_likes = sum(r["like_count"] for r in sub) / n
        marker = "o" if plat == "bilibili" else "^"
        lbl = cat_labels.get(cat, cat) if cat not in plotted_cats else None
        plotted_cats.add(cat)
        ax.scatter(
            n,
            neg,
            s=max(45, min(360, avg_likes * 2.2)),
            c=cat_colors.get(cat, "#666666"),
            marker=marker,
            alpha=0.78,
            edgecolors="#222222",
            linewidth=0.6,
            label=lbl,
        )
        points.append({"video_id": sub[0]["video_id"], "platform": plat, "category": cat, "count": n, "op_neg": neg})

    ax.axhline(50, color="#666666", linestyle=":", linewidth=1.2)
    ax.set_xlabel("单视频采集有效评论数", fontsize=11)
    ax.set_ylabel("该视频评论区负向占比 (%)", fontsize=11)
    ax.set_title("69 个抽样视频单视频分布图：采集评论数 vs 负向占比（圆形=B站，三角=YouTube，气泡大小=平均点赞）", fontsize=12.5, fontweight="bold")
    ax.legend(loc="lower right", ncol=2, frameon=True, facecolor="white", fontsize=9.5)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "17_top_videos_scatter.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    return {"video_points_plotted": len(points)}


def chart_18_reply_vs_top(b_rows: list[dict[str, Any]], y_rows: list[dict[str, Any]]) -> dict[str, Any]:
    groups = [
        ("B站 主评论", [r for r in b_rows if not r["is_sub_reply"]]),
        ("B站 楼中楼", [r for r in b_rows if r["is_sub_reply"]]),
        ("YouTube 主评论", [r for r in y_rows if not r["is_sub_reply"]]),
        ("YouTube 楼中楼", [r for r in y_rows if r["is_sub_reply"]]),
    ]
    labels = [f"{g[0]}\n(n={len(g[1]):,})" for g in groups]
    pos_v = [op_rates(g[1])[0] for g in groups]
    neg_v = [op_rates(g[1])[1] for g in groups]
    avg_len = [round(sum(r["text_len"] for r in g[1]) / max(1, len(g[1])), 1) for g in groups]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.4))
    x = np.arange(len(groups))
    w = 0.34

    ax1.bar(x - w / 2, pos_v, width=w, color="#2E9E6B", label="正向占比(表态)")
    ax1.bar(x + w / 2, neg_v, width=w, color="#D94A4A", label="负向占比(表态)")
    for i, (pv, nv) in enumerate(zip(pos_v, neg_v)):
        ax1.text(i - w / 2, pv + 1.2, f"{pv:.1f}%", ha="center", fontsize=9.2, color="#1F7A4F", fontweight="bold")
        ax1.text(i + w / 2, nv + 1.2, f"{nv:.1f}%", ha="center", fontsize=9.2, color="#B83232", fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=9.5)
    ax1.set_ylim(0, 82)
    ax1.set_ylabel("表态评论占比 (%)", fontsize=10.5)
    ax1.set_title("① 主评论 vs 楼中楼：正负向占比", fontsize=12, fontweight="bold")
    ax1.legend(loc="upper left", frameon=True, facecolor="white")

    colors = ["#FB7299", "#F472B6", "#3B82F6", "#60A5FA"]
    ax2.bar(x, avg_len, width=0.52, color=colors)
    for i, lv in enumerate(avg_len):
        ax2.text(i, lv + max(avg_len) * 0.02, f"{lv:.1f} 字符", ha="center", fontsize=9.5, fontweight="bold", color="#333333")
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=9.5)
    ax2.set_ylim(0, max(avg_len) * 1.18)
    ax2.set_ylabel("平均评论长度（字符）", fontsize=10.5)
    ax2.set_title("② 主评论 vs 楼中楼：平均字数对比", fontsize=12, fontweight="bold")

    fig.suptitle("评论层级结构对比：主评论 vs 楼中楼子评论数据分布", fontsize=14, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "18_reply_vs_top_level.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    return {g[0]: {"count": len(g[1]), "pos": p, "neg": n, "avg_len": l} for g, p, n, l in zip(groups, pos_v, neg_v, avg_len)}


def main() -> None:
    rows = [json.loads(line) for line in IN_TAGGED.read_text(encoding="utf-8").splitlines() if line.strip()]
    b_rows = [r for r in rows if r["platform"] == "bilibili"]
    y_rows = [r for r in rows if r["platform"] == "youtube"]

    stats = {
        "province_top15": chart_13_province_top15(b_rows),
        "hourly": chart_14_hourly(b_rows, y_rows),
        "like_pareto": chart_15_like_pareto(b_rows, y_rows),
        "cooccurrence": chart_16_cooccurrence(b_rows, y_rows),
        "video_scatter": chart_17_video_scatter(rows),
        "reply_vs_top": chart_18_reply_vs_top(b_rows, y_rows),
    }
    OUT_EXTRA.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Generated 6 extra pure-data charts (13-18) and saved {OUT_EXTRA}")
    print("Hourly:", stats["hourly"])
    print("Pareto Bili:", stats["like_pareto"]["bilibili_pareto"])
    print("Pareto YT  :", stats["like_pareto"]["youtube_pareto"])
    print("Bili Top Co-occurring Pairs:", stats["cooccurrence"]["bili_top_pairs"][:3])
    print("YT   Top Co-occurring Pairs:", stats["cooccurrence"]["yt_top_pairs"][:3])
    print("Reply vs Top:", stats["reply_vs_top"])


if __name__ == "__main__":
    main()

"""Generate 6 publication-grade charts for the GTA 6 sentiment & controversy study.

Reads data/processed/analysis_summary.json and writes 300-DPI PNG charts to charts/.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib
import matplotlib.pyplot as plt
import numpy as np

matplotlib.use("Agg")

# Configure clean Chinese + English font stack on macOS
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
SUMMARY_PATH = ROOT / "data" / "processed" / "analysis_summary.json"
CHART_DIR = ROOT / "charts"
CHART_DIR.mkdir(parents=True, exist_ok=True)

COLORS = {
    "positive": "#2E9E6B",
    "mixed": "#F0A202",
    "neutral": "#9AA5B1",
    "negative": "#D94A4A",
    "bilibili": "#FB7299",
    "youtube": "#3B82F6",
}

TOPIC_LABELS = {
    "open_world_craft": "开放世界与工业水准",
    "tech_perf_30fps": "30帧与硬件性能",
    "story_characters_dei": "剧情人设与DEI争议",
    "gameplay_pacing": "玩法节奏与对比前作",
    "media_vs_player_score": "媒体99分vs玩家评分",
    "platform_price_pc": "主机独占/等PC/价格",
    "community_meta_war": "云玩家与粉黑对线",
}

CAT_LABELS = {
    "official_gameplay": "官方与实机",
    "review": "媒体与大UP评测",
    "tech_perf": "技术与性能数毛",
    "controversy": "争议与锐评讨论",
    "clips_memes": "整活与二创切片",
}

ID_LABELS = {
    "hands_on_player": "实机玩家\n(自述玩过/通关)",
    "cloud_viewer": "云玩家\n(看直播/视频)",
    "pc_waiter": "PC等待党\n(无主机/等PC)",
    "unspecified": "未表露身份\n(泛讨论群体)",
}

ACT_LABELS = {
    "one_off": "单次发声路人\n(1条评论)",
    "active": "活跃讨论者\n(2–4条评论)",
    "heavy_debater": "高频跨视频对线党\n(5+条或跨3+视频)",
}

LVL_LABELS = {
    "lv0_3": "Lv0–Lv3\n(新号/低等级)",
    "lv4_5": "Lv4–Lv5\n(中坚用户)",
    "lv6": "Lv6\n(资深老用户)",
}


def chart_01_sentiment_overview(summary: dict[str, Any]) -> None:
    ov = summary["overview"]
    groups = [
        ("B站\n按评论条数(声量)", ov["bilibili_sentiment"]["volume_pct"]),
        ("B站\n按点赞加权(赞同度)", ov["bilibili_sentiment"]["weighted_pct"]),
        ("YouTube\n按评论条数(声量)", ov["youtube_sentiment"]["volume_pct"]),
        ("YouTube\n按点赞加权(赞同度)", ov["youtube_sentiment"]["weighted_pct"]),
    ]

    fig, ax = plt.subplots(figsize=(11, 5.6))
    y = np.arange(len(groups))
    left = np.zeros(len(groups))

    sent_order = [
        ("positive", "正向好评"),
        ("mixed", "褒贬不一(混合)"),
        ("neutral", "中性/陈述/玩梗"),
        ("negative", "负向吐槽/差评"),
    ]

    for key, label in sent_order:
        vals = np.array([g[1][key] for g in groups])
        bars = ax.barh(y, vals, left=left, height=0.56, label=label, color=COLORS[key], edgecolor="white", linewidth=1)
        for idx, v in enumerate(vals):
            if v >= 5.5:
                ax.text(
                    left[idx] + v / 2,
                    y[idx],
                    f"{v:.1f}%",
                    ha="center",
                    va="center",
                    color="white",
                    fontsize=10,
                    fontweight="bold",
                )
        left += vals

    ax.set_yticks(y)
    ax.set_yticklabels([g[0] for g in groups], fontsize=11)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("占比 (%)", fontsize=11)
    ax.set_title(
        f"GTA 6 跨平台情绪总览：评论声量 vs 点赞赞同度（总样本 N = {ov['total_comments']:,} 条）",
        fontsize=14,
        fontweight="bold",
        pad=16,
    )
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=4, frameon=False, fontsize=10.5)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "01_sentiment_volume_vs_likes.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def chart_02_topic_battleground(summary: dict[str, Any]) -> None:
    b_top = summary["by_topic"]["bilibili"]
    y_top = summary["by_topic"]["youtube"]
    topics = list(TOPIC_LABELS.keys())
    # Sort by combined mention rate descending
    topics.sort(key=lambda t: -(b_top[t]["mention_rate_pct"] + y_top[t]["mention_rate_pct"]))
    labels = [TOPIC_LABELS[t] for t in topics]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6.2), sharey=True)
    y = np.arange(len(topics))
    h = 0.36

    # Left: Mention Rate (% of comments discussing this topic)
    b_rate = [b_top[t]["mention_rate_pct"] for t in topics]
    y_rate = [y_top[t]["mention_rate_pct"] for t in topics]
    ax1.barh(y - h / 2, b_rate, height=h, color=COLORS["bilibili"], label="B站 (中文社区)")
    ax1.barh(y + h / 2, y_rate, height=h, color=COLORS["youtube"], label="YouTube (全球社区)")
    for i, (bv, yv) in enumerate(zip(b_rate, y_rate)):
        ax1.text(bv + 0.5, i - h / 2, f"{bv:.1f}%", va="center", fontsize=9.5, color="#B83B5E")
        ax1.text(yv + 0.5, i + h / 2, f"{yv:.1f}%", va="center", fontsize=9.5, color="#1D4ED8")
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels, fontsize=11)
    ax1.invert_yaxis()
    ax1.set_xlabel("提及率 (% 评论涉及该议题)", fontsize=10.5)
    ax1.set_title("① 大家在吵什么：各议题讨论热度", fontsize=12.5, fontweight="bold")
    ax1.set_xlim(0, max(b_rate + y_rate) * 1.22)
    ax1.legend(loc="lower right", frameon=True, facecolor="white")

    # Right: Negative share among opinionated comments (火药味指数)
    b_neg = [b_top[t]["opinionated_neg_rate_vol"] for t in topics]
    y_neg = [y_top[t]["opinionated_neg_rate_vol"] for t in topics]
    ax2.barh(y - h / 2, b_neg, height=h, color=COLORS["bilibili"], alpha=0.85, label="B站 负向占比")
    ax2.barh(y + h / 2, y_neg, height=h, color=COLORS["youtube"], alpha=0.85, label="YouTube 负向占比")
    ax2.axvline(50, color="#666666", linestyle=":", linewidth=1.2, label="50% 正负分界线")
    for i, (bv, yv) in enumerate(zip(b_neg, y_neg)):
        ax2.text(bv + 1.0, i - h / 2, f"{bv:.1f}%", va="center", fontsize=9.5, color="#B83B5E")
        ax2.text(yv + 1.0, i + h / 2, f"{yv:.1f}%", va="center", fontsize=9.5, color="#1D4ED8")
    ax2.set_xlabel("表态评论中的负向占比 (%)", fontsize=10.5)
    ax2.set_title("② 议题火药味：有立场评论中的吐槽/差评比例", fontsize=12.5, fontweight="bold")
    ax2.set_xlim(0, 108)
    ax2.legend(loc="lower right", frameon=True, facecolor="white")

    fig.suptitle("GTA 6 七大核心争议议题图谱：热度 vs 火药味（B站 vs YouTube）", fontsize=14.5, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "02_topic_battleground.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def chart_03_video_category_echo_chamber(summary: dict[str, Any]) -> None:
    cats = ["official_gameplay", "clips_memes", "review", "tech_perf", "controversy"]
    b_cat = summary["by_video_category"]["bilibili"]
    y_cat = summary["by_video_category"]["youtube"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.5), sharey=True)
    x = np.arange(len(cats))
    w = 0.35

    for ax, data, title in [
        (ax1, b_cat, "B站（中文社区）各视频类型情绪温差"),
        (ax2, y_cat, "YouTube（全球社区）各视频类型情绪温差"),
    ]:
        pos = [data.get(c, {}).get("opinionated_pos_rate_vol", 0) for c in cats]
        neg = [data.get(c, {}).get("opinionated_neg_rate_vol", 0) for c in cats]
        ax.bar(x - w / 2, pos, width=w, color=COLORS["positive"], label="好评占比 (表态评论中)")
        ax.bar(x + w / 2, neg, width=w, color=COLORS["negative"], label="差评/吐槽占比 (表态评论中)")
        for i, (pv, nv) in enumerate(zip(pos, neg)):
            ax.text(i - w / 2, pv + 1.2, f"{pv:.0f}%", ha="center", fontsize=9.5, color="#1F7A4F", fontweight="bold")
            ax.text(i + w / 2, nv + 1.2, f"{nv:.0f}%", ha="center", fontsize=9.5, color="#B83232", fontweight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels([CAT_LABELS[c] for c in cats], fontsize=10, rotation=12)
        ax.set_ylim(0, 100)
        ax.set_title(title, fontsize=12.5, fontweight="bold")
        ax.legend(loc="upper right", frameon=True, facecolor="white")

    ax1.set_ylabel("表态评论中的正/负向占比 (%)", fontsize=11)
    fig.suptitle("信息茧房效应：不同类型视频下的评论区情绪巨大温差", fontsize=14.5, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "03_video_category_echo_chamber.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def chart_04_who_is_fighting_identity(summary: dict[str, Any]) -> None:
    who = summary["who_is_fighting"]
    order = ["hands_on_player", "cloud_viewer", "pc_waiter", "unspecified"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.6), sharey=True)
    x = np.arange(len(order))
    w = 0.35

    for ax, key, title in [
        (ax1, "by_player_identity_bilibili", "B站：实机玩家 vs 云玩家 vs PC等待党"),
        (ax2, "by_player_identity_youtube", "YouTube：实机玩家 vs 云玩家 vs PC等待党"),
    ]:
        data = who[key]
        pos = [data.get(k, {}).get("opinionated_pos_rate_vol", 0) for k in order]
        neg = [data.get(k, {}).get("opinionated_neg_rate_vol", 0) for k in order]
        cnts = [data.get(k, {}).get("count", 0) for k in order]

        ax.bar(x - w / 2, pos, width=w, color=COLORS["positive"], label="正向好评占比")
        ax.bar(x + w / 2, neg, width=w, color=COLORS["negative"], label="负向吐槽占比")
        for i, (pv, nv) in enumerate(zip(pos, neg)):
            ax.text(i - w / 2, pv + 1.2, f"{pv:.1f}%", ha="center", fontsize=9.5, color="#1F7A4F", fontweight="bold")
            ax.text(i + w / 2, nv + 1.2, f"{nv:.1f}%", ha="center", fontsize=9.5, color="#B83232", fontweight="bold")

        ax.set_xticks(x)
        ax.set_xticklabels([f"{ID_LABELS[k]}\n(n={c:,})" for k, c in zip(order, cnts)], fontsize=9.5)
        ax.set_ylim(0, 102)
        ax.set_title(title, fontsize=12.5, fontweight="bold")
        ax.legend(loc="upper right", frameon=True, facecolor="white")

    ax1.set_ylabel("表态评论中的正/负向占比 (%)", fontsize=11)
    fig.suptitle("谁在吵？（一）不同玩家身份的口碑分化：实机上手 vs 云通关 vs 等PC", fontsize=14.5, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "04_who_is_fighting_identity.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def chart_05_who_is_fighting_debaters_and_level(summary: dict[str, Any]) -> None:
    who = summary["who_is_fighting"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.6))

    # Left: Author Activity Tier (Overall: Bilibili + YouTube)
    act_order = ["one_off", "active", "heavy_debater"]
    act_b = who["by_author_activity_bilibili"]
    act_y = who["by_author_activity_youtube"]
    x1 = np.arange(len(act_order))
    w = 0.34
    b_neg = [act_b.get(k, {}).get("opinionated_neg_rate_vol", 0) for k in act_order]
    y_neg = [act_y.get(k, {}).get("opinionated_neg_rate_vol", 0) for k in act_order]
    b_cnt = [act_b.get(k, {}).get("count", 0) for k in act_order]
    y_cnt = [act_y.get(k, {}).get("count", 0) for k in act_order]

    ax1.bar(x1 - w / 2, b_neg, width=w, color=COLORS["bilibili"], label="B站 负向占比")
    ax1.bar(x1 + w / 2, y_neg, width=w, color=COLORS["youtube"], label="YouTube 负向占比")
    for i, (bv, yv) in enumerate(zip(b_neg, y_neg)):
        ax1.text(i - w / 2, bv + 1.2, f"{bv:.1f}%\n(n={b_cnt[i]:,})", ha="center", fontsize=8.8, color="#B83B5E")
        ax1.text(i + w / 2, yv + 1.2, f"{yv:.1f}%\n(n={y_cnt[i]:,})", ha="center", fontsize=8.8, color="#1D4ED8")
    ax1.set_xticks(x1)
    ax1.set_xticklabels([ACT_LABELS[k] for k in act_order], fontsize=10)
    ax1.set_ylim(0, 100)
    ax1.set_ylabel("表态评论中的负向占比 (%)", fontsize=10.5)
    ax1.set_title("① 跨视频高频对线党 vs 单次路人", fontsize=12.5, fontweight="bold")
    ax1.legend(loc="upper left", frameon=True, facecolor="white")

    # Right: Bilibili Account Level Tier
    lvl_order = ["lv0_3", "lv4_5", "lv6"]
    lvl = who["by_bili_level_tier"]
    x2 = np.arange(len(lvl_order))
    pos_l = [lvl.get(k, {}).get("opinionated_pos_rate_vol", 0) for k in lvl_order]
    neg_l = [lvl.get(k, {}).get("opinionated_neg_rate_vol", 0) for k in lvl_order]
    cnt_l = [lvl.get(k, {}).get("count", 0) for k in lvl_order]

    ax2.bar(x2 - w / 2, pos_l, width=w, color=COLORS["positive"], label="正向好评占比")
    ax2.bar(x2 + w / 2, neg_l, width=w, color=COLORS["negative"], label="负向吐槽占比")
    for i, (pv, nv) in enumerate(zip(pos_l, neg_l)):
        ax2.text(i - w / 2, pv + 1.2, f"{pv:.1f}%", ha="center", fontsize=9.5, color="#1F7A4F", fontweight="bold")
        ax2.text(i + w / 2, nv + 1.2, f"{nv:.1f}%", ha="center", fontsize=9.5, color="#B83232", fontweight="bold")
    ax2.set_xticks(x2)
    ax2.set_xticklabels([f"{LVL_LABELS[k]}\n(n={c:,})" for k, c in zip(lvl_order, cnt_l)], fontsize=10)
    ax2.set_ylim(0, 100)
    ax2.set_ylabel("表态评论中的正/负向占比 (%)", fontsize=10.5)
    ax2.set_title("② B站账号等级画像：新号/小号 vs Lv6老用户", fontsize=12.5, fontweight="bold")
    ax2.legend(loc="upper right", frameon=True, facecolor="white")

    fig.suptitle("谁在吵？（二）发言频次与账号资历对情绪极化的影响", fontsize=14.5, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "05_who_is_fighting_debaters_and_level.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def chart_06_timeline_evolution(summary: dict[str, Any]) -> None:
    b_tl = summary["timeline_daily"]["bilibili"]
    y_tl = summary["timeline_daily"]["youtube"]

    dates = sorted({d["date"] for d in b_tl} | {d["date"] for d in y_tl})
    b_map = {d["date"]: d for d in b_tl}
    y_map = {d["date"]: d for d in y_tl}

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12.5, 7.2), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]})
    x = np.arange(len(dates))

    b_neg = [b_map[d]["opinionated_neg_rate_vol"] if d in b_map and b_map[d]["count"] >= 30 else np.nan for d in dates]
    y_neg = [y_map[d]["opinionated_neg_rate_vol"] if d in y_map and y_map[d]["count"] >= 30 else np.nan for d in dates]

    ax1.plot(x, b_neg, marker="o", linewidth=2.4, color=COLORS["bilibili"], label="B站 负向占比 (表态评论中)")
    ax1.plot(x, y_neg, marker="s", linewidth=2.4, color=COLORS["youtube"], label="YouTube 负向占比 (表态评论中)")
    ax1.axhline(50, color="#777777", linestyle=":", linewidth=1.2, label="50% 正负分界线")

    for i, (bv, yv) in enumerate(zip(b_neg, y_neg)):
        if not np.isnan(bv):
            ax1.text(i, bv + 2.0, f"{bv:.0f}%", ha="center", fontsize=8.8, color="#B83B5E")
        if not np.isnan(yv):
            ax1.text(i, yv - 4.2, f"{yv:.0f}%", ha="center", fontsize=8.8, color="#1D4ED8")

    ax1.set_ylim(15, 95)
    ax1.set_ylabel("负向占比 (%)", fontsize=11)
    ax1.set_title("GTA 6 舆论演化轨迹（2026-11-18 至 2026-11-30）：负向情绪走势与每日讨论量", fontsize=13.5, fontweight="bold")
    ax1.legend(loc="upper left", frameon=True, facecolor="white")

    # Bottom panel: Daily comment volume
    b_vol = [b_map[d]["count"] if d in b_map else 0 for d in dates]
    y_vol = [y_map[d]["count"] if d in y_map else 0 for d in dates]
    ax2.bar(x - 0.18, b_vol, width=0.36, color=COLORS["bilibili"], alpha=0.8, label="B站 样本评论数")
    ax2.bar(x + 0.18, y_vol, width=0.36, color=COLORS["youtube"], alpha=0.8, label="YouTube 样本评论数")
    ax2.set_xticks(x)
    ax2.set_xticklabels([d[5:] for d in dates], fontsize=10)
    ax2.set_ylabel("每日评论数", fontsize=10.5)
    ax2.set_xlabel("日期 (UTC, 2026年11月)", fontsize=10.5)
    ax2.legend(loc="upper right", frameon=True, facecolor="white")

    fig.tight_layout()
    fig.savefig(CHART_DIR / "06_timeline_evolution.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    chart_01_sentiment_overview(summary)
    chart_02_topic_battleground(summary)
    chart_03_video_category_echo_chamber(summary)
    chart_04_who_is_fighting_identity(summary)
    chart_05_who_is_fighting_debaters_and_level(summary)
    chart_06_timeline_evolution(summary)
    print(f"Generated 6 charts in {CHART_DIR}")


if __name__ == "__main__":
    main()

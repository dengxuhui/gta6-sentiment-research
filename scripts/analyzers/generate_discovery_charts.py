"""Generate 4 deep-discovery 300-DPI charts (07 through 10) from deep_discovery.json."""

from __future__ import annotations

import json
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
DISC_PATH = ROOT / "data" / "processed" / "deep_discovery.json"
CHART_DIR = ROOT / "charts"
CHART_DIR.mkdir(parents=True, exist_ok=True)

REGION_LABELS = {
    "zh": "中文区 (B站)",
    "en": "欧美英语区 (YT)",
    "es": "西语/拉美区 (YT)",
    "ko": "韩语区 (YT)",
    "de": "德语/欧洲区 (YT)",
    "ja": "日语区 (YT)",
    "pt": "葡语/巴西区 (YT)",
}

TOPIC_LABELS = {
    "story_characters_dei": "剧情人设与DEI",
    "tech_perf_30fps": "30帧与硬件性能",
    "gameplay_pacing": "玩法节奏与前作",
    "open_world_craft": "开放世界与工业",
    "media_vs_player_score": "媒体99分vs玩家",
    "platform_price_pc": "主机独占/等PC",
    "community_meta_war": "云玩家与粉黑对线",
}

LEN_LABELS = {
    "short_<15": "超短评\n(<15字)",
    "medium_15_49": "中短评\n(15–49字)",
    "long_50_149": "中长评\n(50–149字)",
    "essay_150+": "深度长评\n(150+字)",
}


def chart_07_global_regions(d: dict[str, Any]) -> None:
    reg = d["global_regions"]
    order = [k for k in ["zh", "en", "es", "ko", "de", "ja", "pt"] if k in reg and reg[k]["count"] >= 200]
    cn_geo = d["china_geo_tiers"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 5.8), gridspec_kw={"width_ratios": [1.55, 1]})

    # Left: 7 Global Cultural Spheres
    y1 = np.arange(len(order))
    h = 0.36
    pos = [reg[k]["op_pos_vol"] for k in order]
    neg = [reg[k]["op_neg_vol"] for k in order]
    cnts = [reg[k]["count"] for k in order]

    ax1.barh(y1 - h / 2, pos, height=h, color="#2E9E6B", label="正向好评占比 (表态评论)")
    ax1.barh(y1 + h / 2, neg, height=h, color="#D94A4A", label="负向吐槽占比 (表态评论)")
    ax1.axvline(50, color="#666666", linestyle=":", linewidth=1.1)
    for i, (pv, nv) in enumerate(zip(pos, neg)):
        ax1.text(pv + 1.0, i - h / 2, f"{pv:.1f}%", va="center", fontsize=9.2, color="#1F7A4F", fontweight="bold")
        ax1.text(nv + 1.0, i + h / 2, f"{nv:.1f}%", va="center", fontsize=9.2, color="#B83232", fontweight="bold")

    ax1.set_yticks(y1)
    ax1.set_yticklabels([f"{REGION_LABELS[k]}\n(n={c:,})" for k, c in zip(order, cnts)], fontsize=10)
    ax1.invert_yaxis()
    ax1.set_xlim(0, 95)
    ax1.set_xlabel("表态评论中的正/负向占比 (%)", fontsize=10.5)
    ax1.set_title("① 全球 7 大语区/文化圈口碑对比", fontsize=12.5, fontweight="bold")
    ax1.legend(loc="lower right", frameon=True, facecolor="white")

    # Right: China Regional & Overseas Chinese IPs (Bilibili)
    cn_order = [k for k in ["海外及港澳台华人IP", "国内一线/沿海强省(北上广浙苏)", "国内其他省份"] if k in cn_geo]
    x2 = np.arange(len(cn_order))
    w = 0.34
    c_pos = [cn_geo[k]["op_pos_vol"] for k in cn_order]
    c_neg = [cn_geo[k]["op_neg_vol"] for k in cn_order]
    c_cnt = [cn_geo[k]["count"] for k in cn_order]

    ax2.bar(x2 - w / 2, c_pos, width=w, color="#2E9E6B", label="正向好评")
    ax2.bar(x2 + w / 2, c_neg, width=w, color="#D94A4A", label="负向吐槽")
    for i, (pv, nv) in enumerate(zip(c_pos, c_neg)):
        ax2.text(i - w / 2, pv + 1.2, f"{pv:.1f}%", ha="center", fontsize=9.5, color="#1F7A4F", fontweight="bold")
        ax2.text(i + w / 2, nv + 1.2, f"{nv:.1f}%", ha="center", fontsize=9.5, color="#B83232", fontweight="bold")

    short_cn = ["海外及港澳台\n华人IP", "一线/沿海强省\n(北上广浙苏)", "国内其他\n省份"]
    ax2.set_xticks(x2)
    ax2.set_xticklabels([f"{lbl}\n(n={c:,})" for lbl, c in zip(short_cn[: len(cn_order)], c_cnt)], fontsize=9.5)
    ax2.set_ylim(0, 80)
    ax2.set_ylabel("表态评论占比 (%)", fontsize=10.5)
    ax2.set_title("② B站华人地域分层：海外IP vs 国内", fontsize=12.5, fontweight="bold")
    ax2.legend(loc="upper right", frameon=True, facecolor="white")

    fig.suptitle(
        f"国家与地区文化差异：GTA 6 在全球 7 大语区与华人地域的口碑温差（N = {d['corpus_size']['total']:,}）",
        fontsize=14,
        fontweight="bold",
        y=1.01,
    )
    fig.tight_layout()
    fig.savefig(CHART_DIR / "07_global_regions_comparison.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def chart_08_cross_game_benchmarks(d: dict[str, Any]) -> None:
    gc = d["game_comparisons"]
    top_games = list(gc.keys())[:10]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6.0), sharey=True)
    y = np.arange(len(top_games))
    h = 0.36

    b_cnt = [gc[g]["bilibili"]["count"] for g in top_games]
    y_cnt = [gc[g]["youtube_en"]["count"] for g in top_games]
    ax1.barh(y - h / 2, b_cnt, height=h, color="#FB7299", label="B站提及次数")
    ax1.barh(y + h / 2, y_cnt, height=h, color="#3B82F6", label="YouTube(英语)提及次数")
    for i, (bv, yv) in enumerate(zip(b_cnt, y_cnt)):
        ax1.text(bv + 30, i - h / 2, f"{bv:,}", va="center", fontsize=9, color="#B83B5E")
        ax1.text(yv + 30, i + h / 2, f"{yv:,}", va="center", fontsize=9, color="#1D4ED8")
    ax1.set_yticks(y)
    ax1.set_yticklabels(top_games, fontsize=10.5)
    ax1.invert_yaxis()
    ax1.set_xlim(0, max(b_cnt + y_cnt) * 1.2)
    ax1.set_xlabel("被提及评论条数", fontsize=10.5)
    ax1.set_title("① 玩家拿哪款游戏当参照系？", fontsize=12.5, fontweight="bold")
    ax1.legend(loc="lower right", frameon=True, facecolor="white")

    b_neg = [gc[g]["bilibili"]["op_neg_vol"] for g in top_games]
    y_neg = [gc[g]["youtube_en"]["op_neg_vol"] for g in top_games]
    ax2.barh(y - h / 2, b_neg, height=h, color="#FB7299", alpha=0.85, label="B站 提及该作时负向率")
    ax2.barh(y + h / 2, y_neg, height=h, color="#3B82F6", alpha=0.85, label="YouTube 提及该作时负向率")
    ax2.axvline(50, color="#666666", linestyle=":", linewidth=1.1)
    for i, (bv, yv) in enumerate(zip(b_neg, y_neg)):
        ax2.text(bv + 1.0, i - h / 2, f"{bv:.0f}%", va="center", fontsize=9, color="#B83B5E")
        ax2.text(yv + 1.0, i + h / 2, f"{yv:.0f}%", va="center", fontsize=9, color="#1D4ED8")
    ax2.set_xlim(0, 108)
    ax2.set_xlabel("表态评论中的负向占比 (%)", fontsize=10.5)
    ax2.set_title("② 提及该游戏对比时的火药味（负向占比）", fontsize=12.5, fontweight="bold")
    ax2.legend(loc="lower right", frameon=True, facecolor="white")

    fig.suptitle("参照系心理图谱：玩家到底在拿哪些神作/争议作跟 GTA 6 对比？", fontsize=14, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "08_cross_game_benchmarks.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def chart_09_daily_topic_relay(d: dict[str, Any]) -> None:
    relay = [r for r in d["daily_topic_relay"] if r["total"] >= 200]
    dates = [r["date"][5:] for r in relay]
    x = np.arange(len(dates))

    focus_topics = [
        ("story_characters_dei", "剧情人设与DEI", "#E11D48"),
        ("tech_perf_30fps", "30帧与硬件性能", "#2563EB"),
        ("gameplay_pacing", "玩法节奏与前作", "#D97706"),
        ("open_world_craft", "开放世界与工业", "#059669"),
        ("media_vs_player_score", "媒体99分vs玩家", "#7C3AED"),
    ]

    fig, ax = plt.subplots(figsize=(12.8, 5.8))
    for key, label, color in focus_topics:
        vals = [r[key] for r in relay]
        ax.plot(x, vals, marker="o", linewidth=2.3, label=label, color=color)

    ax.set_xticks(x)
    ax.set_xticklabels(dates, fontsize=10.5)
    ax.set_ylabel("当日评论提及率 (%)", fontsize=11)
    ax.set_xlabel("日期 (UTC, 2026年11月)", fontsize=11)
    ax.set_title("12 天舆论接力赛：五大核心议题每日讨论热度演变（全样本）", fontsize=14, fontweight="bold", pad=12)
    ax.legend(loc="upper right", ncol=2, frameon=True, facecolor="white", fontsize=10)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "09_daily_topic_relay.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def chart_10_length_and_flame(d: dict[str, Any]) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.6))

    # Left: Comment Length vs Negative Rate
    order = ["short_<15", "medium_15_49", "long_50_149", "essay_150+"]
    b_len = d["length_vs_sentiment"]["bilibili"]
    y_len = d["length_vs_sentiment"]["youtube_en"]
    x1 = np.arange(len(order))
    w = 0.34
    b_neg = [b_len[k]["op_neg_vol"] for k in order]
    y_neg = [y_len[k]["op_neg_vol"] for k in order]
    ax1.bar(x1 - w / 2, b_neg, width=w, color="#FB7299", label="B站 负向占比")
    ax1.bar(x1 + w / 2, y_neg, width=w, color="#3B82F6", label="YouTube(英语) 负向占比")
    for i, (bv, yv) in enumerate(zip(b_neg, y_neg)):
        ax1.text(i - w / 2, bv + 1.2, f"{bv:.1f}%", ha="center", fontsize=9.2, color="#B83B5E", fontweight="bold")
        ax1.text(i + w / 2, yv + 1.2, f"{yv:.1f}%", ha="center", fontsize=9.2, color="#1D4ED8", fontweight="bold")
    ax1.set_xticks(x1)
    ax1.set_xticklabels([LEN_LABELS[k] for k in order], fontsize=10)
    ax1.set_ylim(0, 102)
    ax1.set_ylabel("表态评论中的负向占比 (%)", fontsize=10.5)
    ax1.set_title("① 写长评的人更理性还是更暴躁？（字数 vs 负向率）", fontsize=12, fontweight="bold")
    ax1.legend(loc="upper right", frameon=True, facecolor="white")

    # Right: Flame-War Magnet Index (avg replies on top-level comments)
    fm_b = d["flame_war_magnet"]["bilibili"]
    fm_y = d["flame_war_magnet"]["youtube_en"]
    topics = list(TOPIC_LABELS.keys())
    topics.sort(key=lambda t: -(fm_b[t]["avg_replies"] + fm_y[t]["avg_replies"]))
    y2 = np.arange(len(topics))
    h = 0.36
    br = [fm_b[t]["avg_replies"] for t in topics]
    yr = [fm_y[t]["avg_replies"] for t in topics]
    ax2.barh(y2 - h / 2, br, height=h, color="#FB7299", label="B站 场均回复数")
    ax2.barh(y2 + h / 2, yr, height=h, color="#3B82F6", label="YouTube 场均回复数")
    for i, (bv, yv) in enumerate(zip(br, yr)):
        ax2.text(bv + 0.08, i - h / 2, f"{bv:.2f}", va="center", fontsize=9, color="#B83B5E")
        ax2.text(yv + 0.08, i + h / 2, f"{yv:.2f}", va="center", fontsize=9, color="#1D4ED8")
    ax2.set_yticks(y2)
    ax2.set_yticklabels([TOPIC_LABELS[t] for t in topics], fontsize=10)
    ax2.invert_yaxis()
    ax2.set_xlim(0, max(br + yr) * 1.22)
    ax2.set_xlabel("主评论平均引发的楼中楼回复数（引战烈度）", fontsize=10.5)
    ax2.set_title("② 哪个议题最容易引发楼中楼混战？", fontsize=12, fontweight="bold")
    ax2.legend(loc="lower right", frameon=True, facecolor="white")

    fig.suptitle("评论区行为取证：长评倾向与引战烈度排行", fontsize=14, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "10_length_and_flame_war.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    d = json.loads(DISC_PATH.read_text(encoding="utf-8"))
    chart_07_global_regions(d)
    chart_08_cross_game_benchmarks(d)
    chart_09_daily_topic_relay(d)
    chart_10_length_and_flame(d)
    print(f"Generated 4 deep-discovery charts (07-10) in {CHART_DIR}")


if __name__ == "__main__":
    main()

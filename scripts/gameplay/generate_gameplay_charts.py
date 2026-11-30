"""Generate 5 publication-grade charts for the GTA 6 Gameplay Sharing Deep Research (Bilibili vs YouTube)."""

from __future__ import annotations

import json
from pathlib import Path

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
plt.rcParams["axes.edgecolor"] = "#D0D7DE"
plt.rcParams["axes.grid"] = True
plt.rcParams["grid.color"] = "#E5E7EB"
plt.rcParams["grid.linestyle"] = "--"
plt.rcParams["grid.alpha"] = 0.75

ROOT = Path(__file__).resolve().parents[2]
SUMMARY_PATH = ROOT / "data" / "gameplay" / "gameplay_analysis_summary.json"
CHART_DIR = ROOT / "charts" / "gameplay"
CHART_DIR.mkdir(parents=True, exist_ok=True)

BILI_COLOR = "#FB7299"
YT_COLOR = "#2563EB"

CAT_ORDER = [
    "walkthrough_endings",
    "sandbox_police",
    "tips_settings",
    "money_economy",
    "weapons_vehicles",
    "secrets_quests",
    "collectibles_platinum",
]

CAT_SHORT = {
    "walkthrough_endings": "主线流程 / 多结局\n与章节防错过",
    "sandbox_police": "沙盒物理实测 /\n流言与6星通缉",
    "tips_settings": "新手技巧 / 隐藏机制\n与画质补帧设置",
    "money_economy": "刷钱BUG / 抢劫\n与犯罪经济",
    "weapons_vehicles": "稀有载具 / 传说金枪\n与14家改装店",
    "secrets_quests": "隐藏任务 / 彩蛋\n与神秘探索",
    "collectibles_platinum": "全收集 / 白金奖杯\n与高难小游戏",
}

CAT_PALETTE = {
    "walkthrough_endings": "#6366F1",
    "sandbox_police": "#EF4444",
    "tips_settings": "#10B981",
    "money_economy": "#F59E0B",
    "weapons_vehicles": "#3B82F6",
    "secrets_quests": "#EC4899",
    "collectibles_platinum": "#8B5CF6",
}


def load_summary() -> dict:
    return json.load(open(SUMMARY_PATH, encoding="utf-8"))


def chart_01_category_structure(s: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(15, 6.8), sharey=True)
    y = np.arange(len(CAT_ORDER))
    h = 0.36
    labels = [CAT_SHORT[c] for c in CAT_ORDER]

    # Left: Video Count Share (%)
    b_cnt = [s["bilibili"]["categories"][c]["count_pct"] for c in CAT_ORDER]
    y_cnt = [s["youtube"]["categories"][c]["count_pct"] for c in CAT_ORDER]
    ax = axes[0]
    bars_b = ax.barh(y - h / 2, b_cnt, height=h, color=BILI_COLOR, label="B站 (n=544)")
    bars_y = ax.barh(y + h / 2, y_cnt, height=h, color=YT_COLOR, label="YouTube (n=375)")
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=10.5, fontweight="bold")
    ax.invert_yaxis()
    ax.set_xlabel("视频数量占比 (%)", fontsize=11, fontweight="bold")
    ax.set_title("① 供给结构：各玩法赛道视频数量占比", fontsize=12.5, fontweight="bold", pad=12)
    ax.set_xlim(0, 27)
    for bar, val in zip(bars_b, b_cnt):
        ax.text(val + 0.4, bar.get_y() + bar.get_height() / 2, f"{val:.1f}%", va="center", fontsize=9.2, color="#BE185D", fontweight="bold")
    for bar, val in zip(bars_y, y_cnt):
        ax.text(val + 0.4, bar.get_y() + bar.get_height() / 2, f"{val:.1f}%", va="center", fontsize=9.2, color="#1D4ED8", fontweight="bold")
    ax.legend(loc="lower right", frameon=True, fontsize=10)

    # Right: Total Views Share (%)
    b_vw = [s["bilibili"]["categories"][c]["views_pct"] for c in CAT_ORDER]
    y_vw = [s["youtube"]["categories"][c]["views_pct"] for c in CAT_ORDER]
    ax = axes[1]
    bars_b2 = ax.barh(y - h / 2, b_vw, height=h, color=BILI_COLOR, label="B站总播放 (3,526万)")
    bars_y2 = ax.barh(y + h / 2, y_vw, height=h, color=YT_COLOR, label="YouTube总播放 (1.33亿)")
    ax.set_xlabel("总播放量占比 (%)", fontsize=11, fontweight="bold")
    ax.set_title("② 流量结构：各玩法赛道总播放量占比（显著剪刀差）", fontsize=12.5, fontweight="bold", pad=12)
    ax.set_xlim(0, 72)
    for bar, val in zip(bars_b2, b_vw):
        ax.text(val + 0.8, bar.get_y() + bar.get_height() / 2, f"{val:.1f}%", va="center", fontsize=9.2, color="#BE185D", fontweight="bold")
    for bar, val in zip(bars_y2, y_vw):
        ax.text(val + 0.8, bar.get_y() + bar.get_height() / 2, f"{val:.1f}%", va="center", fontsize=9.2, color="#1D4ED8", fontweight="bold")
    ax.legend(loc="lower right", frameon=True, fontsize=10)

    fig.suptitle("GTA 6 玩法分享生态全景：B站“云通关主导” vs YouTube“沙盒实测与开荒主导”", fontsize=15, fontweight="bold", y=0.98)
    fig.text(0.5, 0.01, "数据来源：2026-11-18 至 2026-11-30 发售前 12 天清洗后 919 条有效玩法视频（B站 544 条 + YouTube 375 条，累计 1.68 亿播放）", ha="center", fontsize=9, color="#6B7280")
    plt.tight_layout(rect=[0, 0.03, 1, 0.94])
    fig.savefig(CHART_DIR / "01_category_structure_bili_vs_yt.png", dpi=300)
    plt.close(fig)


def chart_02_utility_vs_traffic(s: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(15, 6.4))

    # Left: Bilibili (Views% vs Median Fav Rate%)
    ax = axes[0]
    xs, ys, sizes, cols, names = [], [], [], [], []
    for c in CAT_ORDER:
        d = s["bilibili"]["categories"][c]
        xs.append(d["views_pct"])
        ys.append(d["median_fav_rate_pct"])
        sizes.append(d["count"] * 7.5)
        cols.append(CAT_PALETTE[c])
        names.append(CAT_SHORT[c].replace("\n", ""))
    ax.scatter(xs, ys, s=sizes, c=cols, alpha=0.82, edgecolors="#1F2937", linewidth=1.3)
    ax.axhline(np.median(ys), color="#9CA3AF", linestyle=":", linewidth=1.2)
    ax.axvline(10.0, color="#9CA3AF", linestyle=":", linewidth=1.2)
    offsets_b = {
        0: (-12, 18),   # walkthrough_endings (62.2, 0.94)
        1: (16, -12),   # sandbox_police (9.2, 0.66)
        2: (14, 14),    # tips_settings (4.2, 2.25)
        3: (16, 12),    # money_economy (10.3, 3.79)
        4: (14, 4),     # weapons_vehicles (6.2, 5.10)
        5: (16, 16),    # secrets_quests (6.9, 0.98)
        6: (10, -28),   # collectibles_platinum (0.9, 3.82)
    }
    for i, (x, yv, nm) in enumerate(zip(xs, ys, names)):
        dx, dy = offsets_b.get(i, (8, 8))
        ha = "right" if dx < 0 else "left"
        ax.annotate(f"{nm}\n(收藏率 {yv:.2f}%)", (x, yv), xytext=(dx, dy), textcoords="offset points",
                    fontsize=8.6, fontweight="bold", ha=ha, color="#111827",
                    arrowprops=dict(arrowstyle="-", color="#9CA3AF", lw=0.8))
    ax.set_xlabel("总播放量占比 (%)", fontsize=11, fontweight="bold")
    ax.set_ylabel("中位收藏率 = 收藏数 / 播放数 (%)", fontsize=11, fontweight="bold")
    ax.set_title("B站：流量赛道 vs 硬核实用收藏赛道（气泡=视频数）", fontsize=12, fontweight="bold", pad=10)
    ax.set_xlim(-2, 70)
    ax.set_ylim(0, 6.2)
    ax.text(2.5, 5.75, "高干货刚需区\n（实机玩家照着抄作业）", fontsize=9.5, color="#047857", fontweight="bold", bbox=dict(boxstyle="round,pad=0.3", fc="#ECFDF5", ec="#10B981"))
    ax.text(44, 0.25, "高流量围观/云通关区", fontsize=9.5, color="#B91C1C", fontweight="bold", bbox=dict(boxstyle="round,pad=0.3", fc="#FEF2F2", ec="#EF4444"))

    # Right: YouTube (Views% vs Median Like Rate%)
    ax = axes[1]
    xs2, ys2, sizes2, cols2, names2 = [], [], [], [], []
    for c in CAT_ORDER:
        d = s["youtube"]["categories"][c]
        xs2.append(d["views_pct"])
        ys2.append(d["median_like_rate_pct"])
        sizes2.append(d["count"] * 9.5)
        cols2.append(CAT_PALETTE[c])
        names2.append(CAT_SHORT[c].replace("\n", ""))
    ax.scatter(xs2, ys2, s=sizes2, c=cols2, alpha=0.82, edgecolors="#1F2937", linewidth=1.3)
    ax.axhline(np.median(ys2), color="#9CA3AF", linestyle=":", linewidth=1.2)
    ax.axvline(12.0, color="#9CA3AF", linestyle=":", linewidth=1.2)
    offsets_y = {
        0: (14, -4),    # walkthrough_endings (16.1, 0.84)
        1: (-14, 24),   # sandbox_police (28.8, 0.97)
        2: (-4, 28),    # tips_settings (23.1, 1.27)
        3: (-12, -32),  # money_economy (11.7, 1.12)
        4: (-16, 26),   # weapons_vehicles (12.6, 1.28)
        5: (-14, 24),   # secrets_quests (7.3, 1.15)
        6: (14, 4),     # collectibles_platinum (0.4, 1.49)
    }
    for i, (x, yv, nm) in enumerate(zip(xs2, ys2, names2)):
        dx, dy = offsets_y.get(i, (8, 8))
        ha = "right" if dx < 0 else "left"
        ax.annotate(f"{nm}\n(点赞率 {yv:.2f}%)", (x, yv), xytext=(dx, dy), textcoords="offset points",
                    fontsize=8.6, fontweight="bold", ha=ha, color="#111827",
                    arrowprops=dict(arrowstyle="-", color="#9CA3AF", lw=0.8))
    ax.set_xlabel("总播放量占比 (%)", fontsize=11, fontweight="bold")
    ax.set_ylabel("中位点赞率 = 点赞数 / 播放数 (%)", fontsize=11, fontweight="bold")
    ax.set_title("YouTube：流量赛道 vs 高认可实用赛道（气泡=视频数）", fontsize=12, fontweight="bold", pad=10)
    ax.set_xlim(-3, 35)
    ax.set_ylim(0.68, 1.66)

    fig.suptitle("流量榜 ≠ 实用榜：双平台实机玩家的真实含金量图谱", fontsize=15, fontweight="bold", y=0.98)
    fig.text(0.5, 0.01, "注：中位收藏率/点赞率基于播放量 ≥ 2,000 的有效样本计算，排除小样本噪声；稀有载具/金枪、全收集、刷钱BUG在双平台均居实用互动率前列", ha="center", fontsize=9, color="#6B7280")
    plt.tight_layout(rect=[0, 0.03, 1, 0.94])
    fig.savefig(CHART_DIR / "02_utility_vs_traffic_matrix.png", dpi=300)
    plt.close(fig)


def chart_03_subtopic_hotlist(s: dict) -> None:
    b_map = {x["code"]: x for x in s["bilibili"]["subtopics"]}
    y_map = {x["code"]: x for x in s["youtube"]["subtopics"]}
    # Pick top 15 combined subtopics by average share
    all_codes = list(set(b_map.keys()) | set(y_map.keys()))
    ranked = sorted(
        all_codes,
        key=lambda c: (b_map.get(c, {}).get("count_pct", 0) + y_map.get(c, {}).get("count_pct", 0)),
        reverse=True,
    )[:15]

    labels = [(b_map.get(c) or y_map.get(c))["label"] for c in ranked]
    b_pct = [b_map.get(c, {}).get("count_pct", 0) for c in ranked]
    y_pct = [y_map.get(c, {}).get("count_pct", 0) for c in ranked]
    b_fav = [b_map.get(c, {}).get("median_fav_rate_pct", 0) for c in ranked]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.5, 7.6), sharey=True, gridspec_kw={"width_ratios": [1.5, 1]})
    y = np.arange(len(ranked))
    h = 0.37

    ax1.barh(y - h / 2, b_pct, height=h, color=BILI_COLOR, label="B站覆盖率 (%)")
    ax1.barh(y + h / 2, y_pct, height=h, color=YT_COLOR, label="YouTube覆盖率 (%)")
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels, fontsize=9.8, fontweight="bold")
    ax1.invert_yaxis()
    ax1.set_xlabel("提及该细分玩法的视频占比 (%)", fontsize=10.5, fontweight="bold")
    ax1.set_title("① Top 15 具体细分玩法：双平台内容覆盖率对比", fontsize=12, fontweight="bold", pad=10)
    ax1.set_xlim(0, 23)
    for i, (bv, yv) in enumerate(zip(b_pct, y_pct)):
        ax1.text(bv + 0.25, i - h / 2, f"{bv:.1f}%", va="center", fontsize=8.4, color="#BE185D", fontweight="bold")
        ax1.text(yv + 0.25, i + h / 2, f"{yv:.1f}%", va="center", fontsize=8.4, color="#1D4ED8", fontweight="bold")
    ax1.legend(loc="lower right", fontsize=9.5)

    bar_colors = ["#059669" if v >= 3.5 else ("#F59E0B" if v >= 1.8 else "#94A3B8") for v in b_fav]
    bars = ax2.barh(y, b_fav, height=0.62, color=bar_colors)
    ax2.set_xlabel("B站中位收藏率 (%)", fontsize=10.5, fontweight="bold")
    ax2.set_title("② 实机干货含金量（B站收藏率排行）", fontsize=12, fontweight="bold", pad=10)
    ax2.set_xlim(0, 6.8)
    for bar, val in zip(bars, b_fav):
        ax2.text(val + 0.1, bar.get_y() + bar.get_height() / 2, f"{val:.2f}%", va="center", fontsize=8.8, fontweight="bold", color="#111827")

    fig.suptitle("博主们到底在具体分享什么？GTA 6 细分玩法热度与实用含金量双榜", fontsize=15, fontweight="bold", y=0.98)
    fig.text(0.5, 0.01, "注：单条视频可覆盖多个细分玩法标签（多标签统计）；绿色柱代表收藏率 ≥ 3.5% 的超高刚需硬核攻略主题（金枪 5.46%、刷钱BUG 5.39%、稀有车 4.31%、据点保险箱 3.99%）", ha="center", fontsize=9, color="#6B7280")
    plt.tight_layout(rect=[0, 0.03, 1, 0.94])
    fig.savefig(CHART_DIR / "03_subtopic_hotlist_comparison.png", dpi=300)
    plt.close(fig)


def chart_04_12day_evolution(s: dict) -> None:
    dates = sorted(set(s["bilibili"]["daily_evolution"].keys()) | set(s["youtube"]["daily_evolution"].keys()))
    dates = [d for d in dates if "2026-11-19" <= d <= "2026-11-30"]
    short_dates = [d[5:] for d in dates]

    focus_cats = [
        ("tips_settings", "新手技巧 / 设置", "#10B981"),
        ("walkthrough_endings", "主线流程 / 多结局", "#6366F1"),
        ("weapons_vehicles", "稀有车 / 传说武器", "#3B82F6"),
        ("money_economy", "刷钱BUG / 抢劫", "#F59E0B"),
        ("secrets_quests", "隐藏任务 / 彩蛋", "#EC4899"),
        ("sandbox_police", "沙盒实测 / 6星通缉", "#EF4444"),
    ]

    fig, axes = plt.subplots(2, 1, figsize=(14, 8.2), sharex=True)
    for ax, (plat, title) in zip(axes, [("youtube", "YouTube：玩法内容 12 天演进（占比 %）"), ("bilibili", "B站：玩法内容 12 天演进（占比 %）")]):
        daily = s[plat]["daily_evolution"]
        x = np.arange(len(dates))
        series = []
        for code, _lbl, _col in focus_cats:
            vals = []
            for d in dates:
                day_map = daily.get(d, {})
                tot = sum(day_map.values()) or 1
                vals.append(day_map.get(code, 0) / tot * 100)
            series.append(vals)

        ax.stackplot(x, series, labels=[lbl for _, lbl, _ in focus_cats], colors=[col for _, _, col in focus_cats], alpha=0.82)
        ax.set_ylabel("当日占比 (%)", fontsize=10.5, fontweight="bold")
        ax.set_title(title, fontsize=12, fontweight="bold", pad=8)
        ax.set_ylim(0, 100)
        # Mark stage boundaries
        for bx in [1.5, 4.5, 9.5]:
            ax.axvline(bx, color="#111827", linestyle="--", linewidth=1.0, alpha=0.65)

    axes[0].text(0.5, 90, "阶段1: 开荒技巧\n与通缉初体验", ha="center", fontsize=9, fontweight="bold", bbox=dict(boxstyle="round,pad=0.25", fc="white", alpha=0.85))
    axes[0].text(3.0, 90, "阶段2: 多结局挖掘\n与武器载具收集", ha="center", fontsize=9, fontweight="bold", bbox=dict(boxstyle="round,pad=0.25", fc="white", alpha=0.85))
    axes[0].text(7.0, 90, "阶段3: 刷钱BUG\n军备竞赛高峰", ha="center", fontsize=9, fontweight="bold", bbox=dict(boxstyle="round,pad=0.25", fc="white", alpha=0.85))
    axes[0].text(10.5, 90, "阶段4: 彩蛋与\n隐藏任务深挖", ha="center", fontsize=9, fontweight="bold", bbox=dict(boxstyle="round,pad=0.25", fc="white", alpha=0.85))

    axes[1].set_xticks(np.arange(len(dates)))
    axes[1].set_xticklabels(short_dates, fontsize=10, fontweight="bold")
    axes[1].set_xlabel("发布日期 (2026年11月，北京时间)", fontsize=11, fontweight="bold")
    axes[0].legend(loc="upper center", bbox_to_anchor=(0.5, 1.24), ncol=6, frameon=True, fontsize=9.2)

    fig.suptitle("发售 12 天 GTA 6 玩法生态“四阶段接力演进”", fontsize=15, fontweight="bold", y=0.99)
    plt.tight_layout(rect=[0, 0.01, 1, 0.94])
    fig.savefig(CHART_DIR / "04_12day_gameplay_evolution.png", dpi=300)
    plt.close(fig)


def chart_05_duration_and_creators(s: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6.4))

    # Left: Duration distribution comparison
    buckets = ["<3分钟(短视频)", "3-10分钟(精简攻略)", "10-25分钟(深度解析)", "25-60分钟(长指南/实况)", "60分钟+(超长合集)"]
    b_map = {x["bucket"]: x["count_pct"] for x in s["bilibili"]["duration_buckets"]}
    y_map = {x["bucket"]: x["count_pct"] for x in s["youtube"]["duration_buckets"]}
    x = np.arange(len(buckets))
    w = 0.36
    b_vals = [b_map.get(b, 0) for b in buckets]
    y_vals = [y_map.get(b, 0) for b in buckets]
    b1 = ax1.bar(x - w / 2, b_vals, width=w, color=BILI_COLOR, label="B站 (n=544)")
    b2 = ax1.bar(x + w / 2, y_vals, width=w, color=YT_COLOR, label="YouTube (n=375)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(["<3分\n速查短片", "3-10分\n精简攻略", "10-25分\n深度汇编", "25-60分\n长指南", "60分+\n全流程合集"], fontsize=9.5, fontweight="bold")
    ax1.set_ylabel("视频数量占比 (%)", fontsize=10.5, fontweight="bold")
    ax1.set_title("① 视频时长结构分化：B站短平快 vs YouTube 深度长视频", fontsize=11.8, fontweight="bold", pad=10)
    ax1.set_ylim(0, 62)
    for bar, v in zip(b1, b_vals):
        ax1.text(bar.get_x() + bar.get_width() / 2, v + 0.9, f"{v:.1f}%", ha="center", fontsize=8.8, color="#BE185D", fontweight="bold")
    for bar, v in zip(b2, y_vals):
        ax1.text(bar.get_x() + bar.get_width() / 2, v + 0.9, f"{v:.1f}%", ha="center", fontsize=8.8, color="#1D4ED8", fontweight="bold")
    ax1.legend(loc="upper right", fontsize=9.5)

    # Right: Top Bilibili gameplay creators (Hardcore Fav Rate vs Total Views)
    # Combine top by count & top by views (dedup)
    c_pool = {}
    for c in s["bilibili"]["top_creators_by_count"][:10] + s["bilibili"]["top_creators_by_views"][:8]:
        c_pool[c["author"]] = c
    creators = sorted(c_pool.values(), key=lambda r: r["fav_rate_pct"], reverse=True)[:12]
    names = [f"{c['author']} ({c['video_count']}条)" for c in creators]
    favs = [c["fav_rate_pct"] for c in creators]
    vws = [c["total_views"] / 10000 for c in creators]
    cols = ["#059669" if f >= 4.0 else ("#F59E0B" if f >= 1.5 else "#6366F1") for f in favs]
    y2 = np.arange(len(creators))
    bars2 = ax2.barh(y2, favs, color=cols, height=0.62)
    ax2.set_yticks(y2)
    ax2.set_yticklabels(names, fontsize=9.2, fontweight="bold")
    ax2.invert_yaxis()
    ax2.set_xlabel("整体收藏率 = 总收藏 / 总播放 (%)", fontsize=10.5, fontweight="bold")
    ax2.set_title("② B站代表玩法UP主“干货含金量”排行（附总播放）", fontsize=11.8, fontweight="bold", pad=10)
    ax2.set_xlim(0, 9.2)
    for bar, f, vw in zip(bars2, favs, vws):
        ax2.text(f + 0.12, bar.get_y() + bar.get_height() / 2, f"{f:.2f}%  ({vw:.0f}万播)", va="center", fontsize=8.6, fontweight="bold", color="#111827")

    fig.suptitle("内容形态与创作者生态：碎片速查 vs 系统汇编，谁在产出最高收藏干货？", fontsize=14.5, fontweight="bold", y=0.98)
    fig.text(0.5, 0.01, "注：右图绿色为收藏率 ≥ 4% 的垂直硬核攻略 UP 主（刷钱/金枪/载具/隐藏任务），紫色为高播放流程实况大 UP（云通关流量）", ha="center", fontsize=9, color="#6B7280")
    plt.tight_layout(rect=[0, 0.03, 1, 0.94])
    fig.savefig(CHART_DIR / "05_duration_and_creators.png", dpi=300)
    plt.close(fig)


def main() -> None:
    s = load_summary()
    chart_01_category_structure(s)
    chart_02_utility_vs_traffic(s)
    chart_03_subtopic_hotlist(s)
    chart_04_12day_evolution(s)
    chart_05_duration_and_creators(s)
    print("Generated 5 charts in", CHART_DIR)


if __name__ == "__main__":
    main()

"""Reader-friendly charts for reports/zhihu-data-lite.md.

One message per chart, big type, few elements:
  25_wordcloud_bilibili.png / 26_wordcloud_youtube.png   word clouds
  27_topic_share.png                                    what share of comments touch each topic
  28_topic_pairs.png                                    top co-occurring topic pairs
  29_controlled_ratio.png                               B站/YT ratios on the IGN same-source level
  30_audit_cards.png                                    3 audit traps as big-number cards
  31_account_structure.png                              account level + like concentration
Also prints a quote table (most-liked comments per topic) for the report.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from wordcloud import WordCloud

sys.path.insert(0, str(Path(__file__).parent))
import word_frequency as wf  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CHARTS = ROOT / "charts"
TAGGED = ROOT / "data" / "processed" / "comments_tagged.jsonl"
CN_FONT = "/System/Library/Fonts/STHeiti Medium.ttc"
EN_FONT = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"

PINK, BLUE, GRAY, INK = "#FB7299", "#3B82F6", "#E5E7EB", "#1F2937"
plt.rcParams.update({
    "font.sans-serif": ["Hiragino Sans GB", "STHeiti", "Arial Unicode MS", "DejaVu Sans"],
    "axes.unicode_minus": False,
    "axes.grid": False,
    "axes.facecolor": "white",
    "figure.facecolor": "white",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.spines.left": False,
    "font.size": 14,
})

LAUNCH_TS = 1794960000  # 2026-11-18 00:00 UTC
SPAM_AUTHOR = "bilibili_43c6e5d2d5e5"  # 518 comments under one video

TOPIC_CN = {
    "story_characters_dei": "剧情 / 角色 / DEI",
    "gameplay_pacing": "玩法 / 节奏",
    "tech_perf_30fps": "30 帧 / 性能",
    "open_world_craft": "开放世界 / 细节",
    "media_vs_player_score": "媒体分 vs 玩家分",
    "platform_price_pc": "平台 / 价格 / PC",
    "community_meta_war": "社区撕逼 / 外网",
}


def load():
    bili, yt = [], []
    for line in open(TAGGED, encoding="utf-8"):
        d = json.loads(line)
        if d["platform"] == "bilibili":
            bili.append(d)
        elif d["region_lang"] == "en":
            yt.append(d)
    # Launch-window alignment: drop videos that went up before launch, and one spam account.
    first: dict[str, int] = {}
    for d in bili:
        first[d["video_id"]] = min(first.get(d["video_id"], d["ctime"]), d["ctime"])
    bili = [d for d in bili if first[d["video_id"]] >= LAUNCH_TS and d["author_hash"] != SPAM_AUTHOR]
    return bili, yt


def save(fig, name):
    fig.savefig(CHARTS / name, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- word clouds
def doc_freq(rows, tok):
    c: Counter[str] = Counter()
    for r in rows:
        c.update(set(tok(r["text"])))
    return c


def cloud(freq, font, colors, name, title):
    def color_fn(word, font_size, position, orientation, random_state=None, **kw):
        return colors[sum(map(ord, word)) % len(colors)]

    wc = WordCloud(
        width=1600, height=900, background_color="white", font_path=font,
        max_words=110, prefer_horizontal=0.95, relative_scaling=0.6,
        min_font_size=14, margin=6, color_func=color_fn, random_state=7,
    ).generate_from_frequencies(freq)
    fig, ax = plt.subplots(figsize=(12, 6.75))
    ax.imshow(wc, interpolation="bilinear")
    ax.axis("off")
    ax.set_title(title, fontsize=18, fontweight="bold", color=INK, pad=14)
    save(fig, name)


CLOUD_STOP_CN = set("""一些 两个 几个 有没有 看看 不了 不到 是不是 正常 一定 多少 希望 除了 其他 他们 这是 就算 还要 要是 真是 有些 一起 一堆 绝对 基本 本质 接受 需要 后面 时间 其实 目前 现实 真实 玩游戏 第一章 反而 估计 这代 首发 兄弟 起来 不如 影响 主要 选择 适应 生活 人生 评价 两边 一样 这样 那些 这些 比如 比较 一般 一次 一点 一种 一半 一下 一部 之类 有人 有的 不少 谁都 每个 每次 十分 完全""".split())


CLOUD_STOP_EN = set("""another instead without am yet less makes making single let until once went used able exactly different especially absolutely least comes gets times done reason side level high care away seen bit stop guy opinion free wrong agree hard cool insane crazy pro experience""".split())


def wordclouds(bili, yt):
    cn = doc_freq(bili, wf.tokenize_cn)
    en = doc_freq(yt, wf.tokenize_en)
    cn = {w: c for w, c in cn.items() if c >= 8 and w not in CLOUD_STOP_CN}
    en = {w.replace("_", " "): c for w, c in en.items() if c >= 8 and w not in CLOUD_STOP_EN}
    cloud(cn, CN_FONT, ["#FB7299", "#E0457B", "#9D174D", "#F472B6", "#BE185D"],
          "25_wordcloud_bilibili.png", "B 站评论词云（字越大，出现在越多条评论里）")
    cloud(en, EN_FONT, ["#2563EB", "#3B82F6", "#1D4ED8", "#60A5FA", "#1E40AF"],
          "26_wordcloud_youtube.png", "YouTube 英语区评论词云（字越大，出现在越多条评论里）")


# ---------------------------------------------------------------- topic share
def topic_stats(bili, yt):
    def share(rows):
        c = Counter(t for r in rows for t in set(r["topics"]))
        return {k: c[k] / len(rows) * 100 for k in TOPIC_CN}

    def pairs(rows):
        c = Counter()
        for r in rows:
            for a, b in combinations(sorted(set(r["topics"])), 2):
                c[(a, b)] += 1
        return c

    return share(bili), share(yt), pairs(bili), pairs(yt)


def chart_topic_share(sb, sy):
    keys = sorted(TOPIC_CN, key=lambda k: -(sb[k] + sy[k]))
    fig, ax = plt.subplots(figsize=(11, 6.2))
    y = np.arange(len(keys))
    for i, k in enumerate(keys):
        ax.plot([sb[k], sy[k]], [i, i], color=GRAY, lw=6, zorder=1, solid_capstyle="round")
    ax.scatter([sb[k] for k in keys], y, s=260, color=PINK, zorder=2, label="B 站")
    ax.scatter([sy[k] for k in keys], y, s=260, color=BLUE, zorder=2, label="YouTube 英语区")
    for i, k in enumerate(keys):
        for v, col, dy in [(sb[k], PINK, -0.28), (sy[k], BLUE, 0.28)]:
            ax.text(v, i + dy, f"{v:.1f}%", ha="center", va="center", fontsize=11, color=col)
    ax.set_yticks(y)
    ax.set_yticklabels([TOPIC_CN[k] for k in keys], fontsize=14)
    ax.invert_yaxis()
    ax.set_xlabel("提到该议题的评论占比（%）", color="#6B7280")
    ax.tick_params(left=False)
    ax.legend(frameon=False, loc="lower right", fontsize=13)
    ax.set_title("评论里，大家都在聊哪几件事", fontsize=18, fontweight="bold", color=INK, loc="left")
    save(fig, "27_topic_share.png")


def chart_pairs(pb, pyt, nb, ny):
    top = [k for k, _ in (pb + pyt).most_common(4)]
    fig, ax = plt.subplots(figsize=(11, 5.6))
    y = np.arange(len(top))
    h = 0.36
    vb = [pb[k] / nb * 100 for k in top]
    vy = [pyt[k] / ny * 100 for k in top]
    ax.barh(y - h / 2, vb, h, color=PINK, label="B 站")
    ax.barh(y + h / 2, vy, h, color=BLUE, label="YouTube 英语区")
    for i in range(len(top)):
        ax.text(vb[i] + 0.1, i - h / 2, f"{pb[top[i]]:,} 条 · {vb[i]:.1f}%", va="center", fontsize=11, color=PINK)
        ax.text(vy[i] + 0.1, i + h / 2, f"{pyt[top[i]]:,} 条 · {vy[i]:.1f}%", va="center", fontsize=11, color=BLUE)
    ax.set_yticks(y)
    ax.set_yticklabels([" + ".join(TOPIC_CN[t] for t in k) for k in top], fontsize=13)
    ax.invert_yaxis()
    ax.set_xlim(0, max(vb + vy) * 1.45)
    ax.xaxis.set_visible(False)
    ax.tick_params(left=False)
    ax.legend(frameon=False, loc="lower right", fontsize=13)
    ax.set_title("吵架最常见的组合：一条评论同时骂哪两件事", fontsize=18, fontweight="bold", color=INK, loc="left")
    save(fig, "28_topic_pairs.png")
    return top


# ---------------------------------------------------------------- hand-fed charts
def chart_controlled_ratio():
    # L4 (IGN 10/10 identical video) B站% vs YouTube%, from reports/zhihu-data-lite.md / chart 20
    rows = [
        ("30 帧 / 性能", 6.72, 3.97),
        ("《美末》/ 顽皮狗类比", 0.57, 0.10),
        ("结局争议", 0.57, 0.20),
        ("显性 DEI / 女拳 / 龟男标签", 1.65, 0.65),
        ("阵营标签（孝子 / Glazer）", 0.81, 1.61),
        ("媒体 99 分公信力", 10.02, 21.18),
        ("M 站删评 / 差评轰炸", 0.03, 0.35),
        ("13 年存活 / Before GTA6", 0.34, 4.07),
    ]
    rows.sort(key=lambda r: np.log2(r[1] / r[2]), reverse=True)
    fig, ax = plt.subplots(figsize=(11, 6))
    for i, (name, b, y) in enumerate(rows):
        r = np.log2(b / y)
        col = PINK if r > 0 else BLUE
        ax.barh(i, r, color=col, height=0.62)
        label = f"{b / y:.1f}×" if r > 0 else f"{y / b:.0f}×" if y / b >= 10 else f"{y / b:.1f}×"
        ax.text(r + (0.12 if r > 0 else -0.12), i, label, va="center",
                ha="left" if r > 0 else "right", fontsize=13, color=col, fontweight="bold")
    ax.axvline(0, color=INK, lw=1)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows], fontsize=13)
    ax.invert_yaxis()
    ax.set_xlim(-4.8, 3.2)
    ax.xaxis.set_visible(False)
    ax.tick_params(left=False)
    ax.text(0.2, -0.75, "← YouTube 更常提", ha="right", color=BLUE, fontsize=13, transform=ax.transData)
    ax.text(0.2, -0.75, "  B 站更常提 →", ha="left", color=PINK, fontsize=13, transform=ax.transData)
    ax.set_title("同一支 IGN 10 分视频下，中外谁更爱提什么", fontsize=18, fontweight="bold", color=INK, loc="left", pad=40)
    save(fig, "29_controlled_ratio.png")


def chart_audit_cards():
    cards = [
        ("14 / 15", "B 站词典判「正向」的\nTop 15 热评里，误判条数", PINK),
        ("41→69%", "一条 11,956 赞的置顶感谢\n把 Gameranx 评测区好评率抬高", BLUE),
        ("518 条", "奥地利单账号在同一视频下\n狂刷的评论数", "#F59E0B"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8))
    for ax, (big, small, col) in zip(axes, cards):
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")
        ax.add_patch(plt.Rectangle((0.02, 0.04), 0.96, 0.92, fc="#F9FAFB", ec=GRAY, lw=2, transform=ax.transAxes))
        ax.text(0.5, 0.62, big, ha="center", va="center", fontsize=34, fontweight="bold", color=col)
        ax.text(0.5, 0.26, small, ha="center", va="center", fontsize=12.5, color="#4B5563", linespacing=1.5)
    fig.suptitle("三个差点翻车的坑", fontsize=18, fontweight="bold", color=INK, x=0.02, ha="left", y=1.04)
    save(fig, "30_audit_cards.png")


def chart_account_structure():
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8), gridspec_kw={"width_ratios": [1, 1.1]})
    ax = axes[0]
    parts = [("Lv6 满级", 67.48, PINK), ("Lv4–5", 27.90, "#F9A8C0"), ("Lv0–3 新号", 4.62, GRAY)]
    left = 0
    for name, v, col in parts:
        ax.barh(0, v, left=left, color=col, height=0.5)
        if v > 8:
            ax.text(left + v / 2, 0, f"{v:.1f}%", ha="center", va="center", color="white" if col == PINK else INK,
                    fontsize=14, fontweight="bold")
        left += v
    ax.set_xlim(0, 100)
    ax.set_ylim(-1.1, 0.9)
    for i, (name, v, col) in enumerate(parts):
        ax.text(2 + i * 34, -0.62, f"■ {name}" + ("" if v > 8 else f" {v:.1f}%"), color=col if col != GRAY else "#6B7280", fontsize=12)
    ax.axis("off")
    ax.set_title("B 站发售期账号等级：新号只占 4.6%", fontsize=15, fontweight="bold", color=INK, loc="left")

    ax = axes[1]
    labels = ["前 1% 热评\n吸走的赞", "零赞评论\n占比"]
    b = [37.7, 34.5]
    y = [77.3, 54.3]
    x = np.arange(2)
    w = 0.36
    ax.bar(x - w / 2, b, w, color=PINK, label="B 站")
    ax.bar(x + w / 2, y, w, color=BLUE, label="YouTube 英语区")
    for i in range(2):
        ax.text(i - w / 2, b[i] + 1.5, f"{b[i]}%", ha="center", color=PINK, fontsize=13, fontweight="bold")
        ax.text(i + w / 2, y[i] + 1.5, f"{y[i]}%", ha="center", color=BLUE, fontsize=13, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=13)
    ax.set_ylim(0, 92)
    ax.yaxis.set_visible(False)
    ax.spines["bottom"].set_color(GRAY)
    ax.legend(frameon=False, fontsize=12, loc="upper right")
    ax.set_title("点赞有多集中：YouTube 赢家通吃", fontsize=15, fontweight="bold", color=INK, loc="left")
    fig.tight_layout()
    save(fig, "31_account_structure.png")


# ---------------------------------------------------------------- quotes
def quotes(bili, yt):
    for name, rows in [("bilibili", bili), ("youtube", yt)]:
        print(f"==== {name}")
        for k in TOPIC_CN:
            hits = sorted((r for r in rows if k in r["topics"] and not r["is_sub_reply"] and 20 <= r["text_len"] <= 160),
                          key=lambda r: -r["like_count"])[:3]
            for r in hits:
                print(f"[{k}] {r['like_count']} | {r['video_author']} | {r['text'].replace(chr(10), ' ')}")


def length_stats(bili, yt):
    for name, rows in [("bili", bili), ("yt", yt)]:
        L = np.array([r["text_len"] for r in rows])
        likes = np.array([r["like_count"] for r in rows])
        tagged = np.mean([bool(r["topics"]) for r in rows]) * 100
        print(name, "median len", np.median(L), "mean", L.mean().round(1), ">100:", (L > 100).mean().round(3),
              "<=15:", (L <= 15).mean().round(3), "tagged%", round(tagged, 1), "multi-topic%",
              round(np.mean([len(r["topics"]) >= 2 for r in rows]) * 100, 1))


def main():
    CHARTS.mkdir(exist_ok=True)
    bili, yt = load()
    wordclouds(bili, yt)
    sb, sy, pb, pyt = topic_stats(bili, yt)
    print("share B", {k: round(v, 1) for k, v in sb.items()})
    print("share Y", {k: round(v, 1) for k, v in sy.items()})
    chart_topic_share(sb, sy)
    top = chart_pairs(pb, pyt, len(bili), len(yt))
    print("pairs", [(k, pb[k], pyt[k]) for k in top])
    chart_controlled_ratio()
    chart_audit_cards()
    chart_account_structure()
    length_stats(bili, yt)
    quotes(bili, yt)


if __name__ == "__main__":
    main()

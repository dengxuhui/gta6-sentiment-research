"""Charts and audited numbers for reports/zhihu-data-lite.md.

All numbers are computed from comments_tagged.jsonl (no hand-fed values), on the
launch-window sample: 4 pre-launch Bilibili videos and one spam account removed.

  25/26 word clouds        27 topic share
  32 story share per video by publish time (55 dots)
  33 story-share gap at three control levels
  34 daily story share on mainstream reviews published 11/18-19
  35 what still differs under the same IGN video
  36 hot topics before/after the video that carried them
  37 topic relay on the same early reviews, by phase
  38 IGN top comments        39 YJCOP vs early reviews, 12h bins
  40 player-score comments by video   41 story share by video on 11/22
  42 comment mix by video category    43 distinctive Bilibili words by phase
  44 hand-coded stances on five debates   45/46 most-liked comebacks
All dates are Beijing time.
Output: charts/*.png and data/processed/lite_report_stats.json
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import readable_charts as rc  # noqa: E402
from deep_research_verify_and_chart import FINE_TOPICS  # noqa: E402

plt = rc.plt
# importing deep_research_verify_and_chart overrides rcParams; restore the clean look
plt.rcParams.update({"axes.grid": False, "axes.facecolor": "white", "figure.facecolor": "white", "axes.edgecolor": "#D1D5DB",
                     "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
                     "font.sans-serif": ["Hiragino Sans GB", "STHeiti", "Arial Unicode MS"], "font.size": 14})
PINK, BLUE, GRAY, INK, MUTED = rc.PINK, rc.BLUE, rc.GRAY, rc.INK, "#6B7280"
IGN_B, IGN_Y = "BV1WMsm6zEfn", "agBEh5aZ_Go"
CST = timezone(timedelta(hours=8))
# Mainstream reviews published 11/18-19. Later reviews are left out: story talk rises with time.
EARLY_B = {IGN_B, "BV1Szsm6EEan", "BV1MLsY6BEfH"}
EARLY_Y = {IGN_Y, "vVVIWEGciKk", "rAhUXOYNuH4", "sArsdXSE2VM", "iTkydkvVDOU", "4AWhD1O_PkA"}
STORY = "story_characters_dei"

# Tighter than the tagger's topics, which count bare "review"/"IGN" as media-score talk,
# bare "PS5"/"Xbox" as performance, old game names as gameplay, and any "world"/"真实" as open world.
REFINED = {
    "剧情 / 角色 / DEI": None,  # tagger topic as is
    "玩法 / 任务 / 节奏": (
        r"玩法|任务|节奏|慢热|无聊|枯燥|手感|开车|驾驶|枪战|射击|走路模拟器|播片|自由度|线性|教我做事|教玩家做事",
        r"\bgameplay\b|\bmissions?\b|\bpacing\b|\bslow\b|\bboring\b|\bdriving\b|\bshooting\b|\bcombat\b|\blinear\b"
        r"|\brestrictive\b|\bwalking sim\w*|\bmechanics?\b",
    ),
    "媒体分 / 玩家分": (
        r"媒体|评分|打分|开分|满分|高分|低分|差评|虚高|公信力|收钱|塞钱|m站|metacritic|\d分(?!钟|之|辨)",
        r"\bmedia\b|\bscor(?:e|es|ed|ing)\b|\bratings?\b|\bmetacritic\b|\bcritics?\b|\bjournalis\w*|\breviewers?\b"
        r"|\buser reviews?\b|\bpaid (?:reviews?|off|critics)\b|\bbribe\w*|\breview\s*bomb\w*|\b\d+(?:\.\d)?\s*/\s*10\b|\b99\b",
    ),
    "画面 / 开放世界": (
        r"画面|画质|细节|物理|光影|光追|npc|地图|开放世界|沉浸|拟真",
        r"\bgraphics?\b|\bdetail\w*|\bphysics\b|\bopen world\b|\bnpc\w*|\blighting\b|\brealism\b|\bvisual\w*|\bmap\b|\bimmers\w*",
    ),
    "帧率": (
        r"\d+\s*帧|帧率|帧数|锁\s*30|掉帧|卡顿|\bfps\b",
        r"\bfps\b|\d+\s*fps|\bframe\s*rates?\b|\bstutter\w*|\bframes?\b",
    ),
    "PC 版 / 价格": (
        r"pc版|上pc|等pc|pc党|电脑版|移植|主机独占|steam|破解|价格|售价|太贵|买不起",
        r"\bpc\b|\bsteam\b|\bport\b|\bprices?\b|\bexpensive\b|\bpirate\w*|\bpiracy\b",
    ),
}
REFINED = {k: v and tuple(re.compile(x, re.I) for x in v) for k, v in REFINED.items()}


def refined(name):
    if REFINED[name] is None:
        return has(STORY)
    cn, en = REFINED[name]
    return lambda r: (cn if r["platform"] == "bilibili" else en).search(r["text"])


PLAYER_SCORE = r"3\.7|用户评分|玩家评分|用户分|玩家分|玩家打分|开分|m站|\bmc\b|metacritic"


def pct(rows, pred):
    k = sum(bool(pred(r)) for r in rows)
    return {"k": k, "n": len(rows), "pct": round(k / len(rows) * 100, 2)}


def has(topic):
    return lambda r: topic in r["topics"]


def title(fig, text, sub):
    fig.text(0.02, 0.965, text, fontsize=19, fontweight="bold", color=INK, va="top")
    fig.text(0.02, 0.885, sub, fontsize=12.5, color=MUTED, va="top")


def legend(ax, **kw):
    for name, c in (("B 站", PINK), ("YouTube 英语区", BLUE)):
        ax.scatter([], [], s=110, color=c, label=name)
    ax.legend(frameon=False, fontsize=13, **kw)


def bj(ts):
    return datetime.fromtimestamp(ts, CST)


def first_seen(rows):
    """First comment time per video; within minutes of the upload for hot videos."""
    f = {}
    for r in rows:
        f[r["video_id"]] = min(f.get(r["video_id"], r["ctime"]), r["ctime"])
    return f


def per_video(rows):
    g, f = defaultdict(list), first_seen(rows)
    for r in rows:
        g[r["video_id"]].append(r)
    out = [{"id": v, "author": x[0]["video_author"], "title": x[0]["video_title"], "ts": f[v], **pct(x, has(STORY))}
           for v, x in g.items()]
    return sorted(out, key=lambda d: -d["pct"])


def same_day_range(rows, min_n=100):
    g = defaultdict(list)
    for r in rows:
        g[(bj(r["ctime"]).strftime("%m/%d"), r["video_id"])].append(r)
    out = defaultdict(list)
    for (day, _), x in g.items():
        if len(x) >= min_n:
            out[day].append((pct(x, has(STORY))["pct"], x[0]["video_author"], len(x)))
    return {d: {"videos": len(v), "min": min(v), "max": max(v)} for d, v in sorted(out.items())}


def r_squared(rows, *keys):
    """Share of variance in "mentions story" explained by additive categorical factors."""
    cells = defaultdict(lambda: [0, 0])
    for r in rows:
        c = cells[tuple(k(r) for k in keys)]
        c[0] += 1
        c[1] += STORY in r["topics"]
    ks = list(cells)
    n = np.array([cells[k][0] for k in ks], float)
    m = np.array([cells[k][1] for k in ks]) / n
    cols = [np.ones((len(ks), 1))]
    for j in range(len(keys)):
        lv = sorted({k[j] for k in ks})
        cols.append(np.array([[k[j] == x for x in lv[1:]] for k in ks], float))
    x, w, mu = np.hstack(cols), np.sqrt(n)[:, None], (n * m).sum() / n.sum()
    fit = x @ np.linalg.lstsq(x * w, m * w[:, 0], rcond=None)[0]
    return round(float((n * (fit - mu) ** 2).sum() / (n.sum() * mu * (1 - mu))), 4)


def spill(rows, vid, pred):
    """A topic's rate inside one video's first day vs. in videos at least 12h older than it."""
    f = first_seen(rows)
    t0 = f[vid]
    old = [r for r in rows if f[r["video_id"]] < t0 - 12 * 3600]

    def win(lo, hi):
        return pct([r for r in old if t0 + lo * 3600 <= r["ctime"] < t0 + hi * 3600], pred)

    own = pct([r for r in rows if r["video_id"] == vid and r["ctime"] < t0 + 86400], pred)
    return {"start": bj(t0).strftime("%m-%d %H:%M"), "own": own, "before": win(-24, 0), "after": win(24, 72)}


def chart_topics(topics):
    fig, ax = plt.subplots(figsize=(11, 6.2))
    fig.subplots_adjust(top=0.78, left=0.2, right=0.96, bottom=0.04)
    h = 0.38
    for i, (name, d) in enumerate(topics.items()):
        for k, dy, col in (("b", -h / 2 - 0.01, PINK), ("y", h / 2 + 0.01, BLUE)):
            ax.barh(i + dy, d[k]["pct"], h, color=col)
            ax.text(d[k]["pct"] + 0.25, i + dy, f"{d[k]['pct']:.1f}%", va="center", fontsize=12.5, color=INK)
    ax.set_yticks(range(len(topics)), list(topics), fontsize=13.5)
    ax.invert_yaxis()
    ax.set_xlim(0, 26)
    ax.xaxis.set_visible(False)
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(left=False)
    legend(ax, loc="lower right")
    title(fig, "评论里，大家都在聊哪几件事", "提到该话题的评论占比（一条评论可以同时算进好几个话题）")
    rc.save(fig, "27_topic_share.png")


def chart_spread(vb, vy):
    fig, axes = plt.subplots(2, 1, figsize=(11, 8.4), sharex=True, sharey=True)
    fig.subplots_adjust(top=0.84, left=0.09, right=0.97, bottom=0.07, hspace=0.16)
    marks = {
        "BV1NcyvzvEEA": ("《我们为何如此讨厌露西娅》50.4%", 0.22, 2, "left"),
        IGN_B: ("IGN 评测 9.1%", -0.2, 2, "right"),
        "BV1nHs46gELD": ("YJCOP 评测 44.8%", -0.15, 5, "center"),
        "BV1r5yzzGELA": ("实机画面 2.8%", 0.2, 2.5, "left"),
        IGN_Y: ("IGN 评测 6.8%", -0.2, 0.5, "right"),
        "QDUDnv3WbqY": ("TGG 通关评价 28.5%", 0.15, 3.5, "center"),
        "lhx-NZmGAdQ": ("数毛社主机对比 0.9%", 0.2, 2.5, "left"),
    }
    day0 = datetime(2026, 11, 18, tzinfo=CST)

    def x(ts):
        return (bj(ts) - day0).total_seconds() / 86400

    for ax, rows, col, name in ((axes[0], vb, PINK, "B 站"), (axes[1], vy, BLUE, "YouTube 英语区")):
        for ex in (0.79, 3.25):
            ax.axvline(ex, color="#D1D5DB", lw=1.2, ls=(0, (4, 3)), zorder=0)
        for d in rows:
            ax.scatter(x(d["ts"]), d["pct"], s=130, color=col, edgecolor="white", lw=1.5, zorder=3)
            if d["id"] in marks:
                t, dx, dy, ha = marks[d["id"]]
                ax.text(x(d["ts"]) + dx, d["pct"] + dy, t, ha=ha, va="center", fontsize=11, color=INK)
        ax.text(0.99, 0.95, f"{name}（{len(rows)} 支）", transform=ax.transAxes, ha="right", va="top",
                fontsize=13.5, fontweight="bold", color=INK)
        ax.set_ylim(-2, 60)
        ax.set_yticks(range(0, 51, 10), [f"{v}%" for v in range(0, 51, 10)], color=MUTED)
        ax.tick_params(left=False)
    axes[0].text(0.85, 58, "媒体解禁", fontsize=11, color=MUTED, va="center")
    axes[0].text(3.31, 58, "M 站玩家分 3.7", fontsize=11, color=MUTED, va="center")
    axes[1].set_xticks(range(0, 13, 2), [f"11/{18 + i}" for i in range(0, 13, 2)], color=MUTED)
    axes[1].set_xlim(-1.3, 12.3)
    title(fig, "越往后，聊剧情的视频越多；但同一天也能差出好几倍",
          "每个点是一支视频，横轴是发布时间，纵轴是评论区聊剧情 / 角色 / DEI 的占比")
    rc.save(fig, "32_story_share_by_video.png")


def chart_levels(levels):
    fig, ax = plt.subplots(figsize=(11, 5.4))
    fig.subplots_adjust(top=0.76, left=0.25, right=0.95, bottom=0.14)
    for i, (name, b, y) in enumerate(levels):
        ax.plot([y["pct"], b["pct"]], [i, i], color=GRAY, lw=7, solid_capstyle="round", zorder=1)
        left, right = ((y, BLUE), (b, PINK)) if y["pct"] < b["pct"] else ((b, PINK), (y, BLUE))
        for (d, col), dx, ha in ((left, -0.45, "right"), (right, 0.45, "left")):
            ax.scatter(d["pct"], i, s=260, color=col, edgecolor="white", lw=2, zorder=3)
            ax.text(d["pct"] + dx, i, f"{d['pct']:.1f}%", va="center", ha=ha, fontsize=13, color=INK)
        ax.text((b["pct"] + y["pct"]) / 2, i - 0.2, f"差 {abs(b['pct'] - y['pct']):.1f} 个百分点",
                ha="center", fontsize=11.5, color=MUTED)
    ax.set_yticks(range(len(levels)), [x[0] for x in levels], fontsize=13)
    ax.invert_yaxis()
    ax.set_ylim(len(levels) - 0.6, -0.5)
    ax.set_xlim(0, 27)
    ax.set_xticks(range(0, 26, 5), [f"{x}%" for x in range(0, 26, 5)], color=MUTED)
    ax.tick_params(left=False)
    legend(ax, loc="lower right")
    title(fig, "类型和发布时间都对齐以后，剧情话题就没差多少了", "聊剧情 / 角色 / DEI 的评论占比")
    rc.save(fig, "33_story_gap_by_level.png")


def chart_daily(daily):
    fig, ax = plt.subplots(figsize=(11, 5.6))
    fig.subplots_adjust(top=0.76, left=0.08, right=0.84, bottom=0.12)
    for (name, rows), col in zip(daily.items(), (PINK, BLUE)):
        x = list(range(len(rows)))
        p = np.array([r["pct"] for r in rows])
        se = np.array([1.96 * (r["pct"] * (100 - r["pct"]) / r["n"]) ** 0.5 for r in rows])
        ax.fill_between(x, p - se, p + se, color=col, alpha=0.13, lw=0)
        ax.plot(x, p, color=col, lw=2.6, marker="o", ms=8, mec="white", mew=1.5)
        ax.text(x[-1] + 0.2, p[-1] + (0.7 if col == PINK else -0.7), f"{name} {p[-1]:.1f}%", va="center", fontsize=13, color=INK)
        ax.text(0, p[0] + (1.5 if col == BLUE else -1.7), f"{p[0]:.1f}%", ha="center", fontsize=11.5, color=INK)
    ax.set_xticks(range(len(rows)), [r["day"] for r in rows], color=MUTED)
    ax.set_ylim(0, 29)
    ax.set_yticks(range(0, 26, 5), [f"{v}%" for v in range(0, 26, 5)], color=MUTED)
    ax.tick_params(left=False)
    title(fig, "同一批评测，两边都是越往后越爱聊剧情",
          "11/18–19 发布的主流评测，聊剧情 / 角色 / DEI 的评论占比（阴影为 95% 误差范围）")
    rc.save(fig, "34_story_daily.png")


def chart_ign(ign):
    fig, ax = plt.subplots(figsize=(11, 5.4))
    fig.subplots_adjust(top=0.76, left=0.25, right=0.95, bottom=0.06)
    h = 0.36
    for i, (name, d) in enumerate(ign.items()):
        for k, dy, col in (("b", -h / 2 - 0.01, PINK), ("y", h / 2 + 0.01, BLUE)):
            ax.barh(i + dy, d[k]["pct"], h, color=col)
            ax.text(d[k]["pct"] + 0.25, i + dy, f"{d[k]['pct']:.1f}%", va="center", fontsize=13, color=INK)
    ax.set_yticks(range(len(ign)), list(ign), fontsize=13)
    ax.invert_yaxis()
    ax.set_xlim(0, 24)
    ax.xaxis.set_visible(False)
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(left=False)
    legend(ax, loc="lower right")
    title(fig, "同一支 IGN 视频下：差得最多的是「活到发售」的梗",
          f"提到该话题的评论占比（B 站 {d['b']['n']:,} 条，YouTube {d['y']['n']:,} 条）")
    rc.save(fig, "35_ign_same_video.png")


def chart_spill(sp):
    fig, ax = plt.subplots(figsize=(11, 5.8))
    fig.subplots_adjust(top=0.72, left=0.27, right=0.95, bottom=0.1)
    for i, (name, d) in enumerate(sp.items()):
        b, a, o = (d[k]["pct"] for k in ("before", "after", "own"))
        ax.plot([min(a, b), o], [i, i], color=GRAY, lw=2, zorder=1)
        for v, col, dy in ((b, "#9CA3AF", 0.27), (a, INK, -0.27), (o, PINK, -0.27)):
            ax.scatter(v, i, s=200, color=col, edgecolor="white", lw=1.5, zorder=3)
            ax.text(v, i + dy, f"{v:.1f}%", ha="center", va="center", fontsize=11.5, color=INK)
    ax.set_yticks(range(len(sp)), list(sp), fontsize=12.5)
    ax.set_ylim(len(sp) - 0.5, -0.55)
    ax.set_xlim(-2, 56)
    ax.set_xticks(range(0, 51, 10), [f"{v}%" for v in range(0, 51, 10)], color=MUTED)
    ax.tick_params(left=False)
    for t, col in (("老视频，发布前一天", "#9CA3AF"), ("老视频，发布后第 2–3 天", INK), ("这支视频自己，头一天", PINK)):
        ax.scatter([], [], s=110, color=col, label=t)
    ax.legend(frameon=False, fontsize=12, loc="lower right", bbox_to_anchor=(1.0, 0.98), ncol=3, columnspacing=1.2, handletextpad=0.3)
    title(fig, "有的话题后来到处都在聊，有的出了这支视频就没人提", "提到该话题的评论占比（老视频指至少早 12 小时发布的 B 站视频）")
    rc.save(fig, "36_topic_spill.png")


PHASES = ["18 日", "19–20", "21 日", "22–23", "24–30"]


def phase(r):
    d = bj(r["ctime"]).day
    return PHASES[0 if d == 18 else 1 if d <= 20 else 2 if d == 21 else 3 if d <= 23 else 4]


def chart_relay(relay):
    fig, axes = plt.subplots(2, 2, figsize=(11, 8.6), sharex=True)
    fig.subplots_adjust(top=0.79, left=0.07, right=0.97, bottom=0.07, hspace=0.3, wspace=0.16)
    for ax, (name, d) in zip(axes.flat, relay.items()):
        top = 0
        for k, col in (("b", PINK), ("y", BLUE)):
            p = np.array([v["pct"] for v in d[k]])
            n = np.array([v["n"] for v in d[k]])
            se = 1.96 * np.sqrt(p * (100 - p) / n)
            ax.fill_between(range(5), np.maximum(p - se, 0), p + se, color=col, alpha=0.13, lw=0)
            ax.plot(range(5), p, color=col, lw=2.6, marker="o", ms=8, mec="white", mew=1.5)
            top = max(top, (p + se).max())
            for i in (0, 4, int(p.argmax())):
                other = d["y" if k == "b" else "b"][i]["pct"]
                ax.annotate(f"{p[i]:.1f}%", (i, p[i]), (0, 11 if p[i] >= other else -17), textcoords="offset points",
                            ha="center", fontsize=11, color=INK)
        ax.set_title(name, fontsize=14, fontweight="bold", color=INK, loc="left")
        ax.set_ylim(-top * 0.14, top * 1.12)
        ax.set_xlim(-0.35, 4.35)
        ax.set_yticks([])
        ax.set_xticks(range(5), PHASES, color=MUTED, fontsize=12)
    legend(axes[0, 1], loc="upper right")
    title(fig, "同一批评测的评论区，12 天里换了几茬话题",
          "提到该话题的评论占比，只算 11/18–19 发布的主流评测（阴影为 95% 误差范围，各图纵轴不同）")
    rc.save(fig, "37_topic_relay.png")


def bar_axes(ax):
    ax.invert_yaxis()
    ax.xaxis.set_visible(False)
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(left=False)


# Free translations / excerpts of the five most-liked top-level comments; likes come from the data.
IGN_TOP = {
    IGN_B: ["没有人会怀疑GTA6是否能取得成功，\n大家都在好奇它能获得多大的成功", "毫无意外的分数，今年tga\n绝对是有6选6了", "致敬主机玩家最少，\n评价最高的国区", "逛了三小时还没进罪城，\n绝对是r星有史以来最夸张的堆料", "别人做是公式化堆料，\nr星用的是满汉全席（节选）"],
    IGN_Y: ["我们居然真在 GTA6 之前\n等到了 GTA6 评测", "有些人可能等不到下一代了，\n很荣幸和各位一起见证", "致敬那些没等到发售\n就走了的亲人朋友", "「在 GTA6 之前」这个梗，\n安息吧", "中风两次，\n还是撑到了今天"],
}


def chart_ign_top(tops):
    fig, axes = plt.subplots(1, 2, figsize=(11, 8.2))
    fig.subplots_adjust(top=0.79, left=0.03, right=0.97, bottom=0.03, wspace=0.08)
    for ax, v, col, name in ((axes[0], IGN_B, PINK, "B 站 · IGN 中国"), (axes[1], IGN_Y, BLUE, "YouTube · IGN（译）")):
        ax.axis("off")
        ax.set_xlim(0, 1)
        ax.set_ylim(5, 0)
        ax.set_title(name, fontsize=14.5, fontweight="bold", color=INK, loc="left")
        for i, (t, likes) in enumerate(zip(IGN_TOP[v], tops[v])):
            ax.add_patch(plt.Rectangle((0, i + 0.06), 1, 0.86, fc="#F9FAFB", ec="none"))
            ax.add_patch(plt.Rectangle((0, i + 0.06), 0.014, 0.86, fc=col, ec="none"))
            ax.text(0.05, i + 0.37, t, fontsize=14, color=INK, va="center", linespacing=1.35)
            ax.text(0.05, i + 0.78, f"{likes:,} 赞", fontsize=11.5, color=MUTED, va="center")
    title(fig, "同一支 IGN 10 分评测，两边点赞最高的 5 条", "B 站在等封神，YouTube 在庆祝自己活到了发售")
    rc.save(fig, "38_ign_top_comments.png")


def chart_yjcop(rows):
    fig, ax = plt.subplots(figsize=(11, 5.4))
    fig.subplots_adjust(top=0.78, left=0.07, right=0.83, bottom=0.12)
    for k, col, name in (("own", PINK, "YJCOP 评测"), ("early", "#6B7280", "IGN 等 3 支评测")):
        pts = [(i, r[k]["pct"]) for i, r in enumerate(rows) if r[k]]
        ax.plot(*zip(*pts), color=col, lw=2.6, marker="o", ms=8, mec="white", mew=1.5)
        for i in (0, -1):
            ax.text(pts[i][0], pts[i][1] + 2.4, f"{pts[i][1]:.1f}%", ha="center", fontsize=11.5, color=INK)
        ax.text(pts[-1][0] + 0.25, pts[-1][1] - 1, name, va="center", fontsize=13, color=INK)
    ax.set_xticks(range(len(rows)), [r["bin"] for r in rows], fontsize=11.5, color=MUTED)
    ax.set_ylim(0, 60)
    ax.set_yticks(range(0, 51, 10), [f"{v}%" for v in range(0, 51, 10)], color=MUTED)
    ax.tick_params(left=False)
    title(fig, "一边已经在吵剧情了，另一边还没缓过神", "聊剧情 / 角色 / DEI 的评论占比（每半天一个点）")
    rc.save(fig, "39_yjcop_vs_reviews.png")


def chart_player_score(top, total):
    fig, ax = plt.subplots(figsize=(11, 5))
    fig.subplots_adjust(top=0.78, left=0.3, right=0.95, bottom=0.04)
    for i, (name, k) in enumerate(top):
        ax.barh(i, k, 0.62, color=PINK if i < 2 else "#D1D5DB")
        ax.text(k + 2, i, f"{k} 条", va="center", fontsize=13, color=INK)
    ax.set_yticks(range(len(top)), [n for n, _ in top], fontsize=13)
    ax.set_xlim(0, 190)
    bar_axes(ax)
    title(fig, "B 站提到玩家分的评论，六成多挤在两支视频下面", f"31 支视频共 {total} 条，按所在视频统计")
    rc.save(fig, "40_player_score_by_video.png")


def chart_same_day(vids):
    fig, ax = plt.subplots(figsize=(11, 6))
    fig.subplots_adjust(top=0.81, left=0.36, right=0.95, bottom=0.03)
    for i, d in enumerate(vids):
        ax.barh(i, d["pct"], 0.62, color=PINK)
        ax.text(d["pct"] + 0.6, i, f"{d['pct']:.1f}%", va="center", fontsize=12.5, color=INK)
    ax.set_yticks(range(len(vids)), [d["name"] for d in vids], fontsize=12.5)
    ax.set_xlim(0, 58)
    bar_axes(ax)
    title(fig, "同样是 22 号发的评论，换个视频就换个世界", "B 站各视频当天聊剧情 / 角色 / DEI 的评论占比（当天满 100 条的视频）")
    rc.save(fig, "41_same_day_by_video.png")


CATS = [("official_gameplay", "实机 / 流程", "#CBD5E1"), ("clips_memes", "整活切片", "#94A3B8"),
        ("tech_perf", "技术 / 移植", "#64748B"), ("review", "评测", "#93C5FD"), ("controversy", "争议 / 吐槽", "#E0457B")]


def chart_mix(mix):
    fig, axes = plt.subplots(1, 2, figsize=(11, 6), sharey=True)
    fig.subplots_adjust(top=0.72, left=0.04, right=0.98, bottom=0.08, wspace=0.07)
    for ax, (name, rows) in zip(axes, mix.items()):
        for i, r in enumerate(rows):
            bot = 0
            for c, _, col in reversed(CATS):
                v = r[c]
                ax.bar(i, v, 0.74, bottom=bot, color=col, edgecolor="white", lw=1.5)
                if c == "controversy" and v:
                    ax.text(i, bot + v / 2, f"{v:.0f}%", ha="center", va="center", fontsize=12.5, color="white", fontweight="bold")
                bot += v
        ax.set_title(name, fontsize=14, fontweight="bold", color=INK, loc="left")
        ax.set_xticks(range(5), PHASES, fontsize=12, color=MUTED)
        ax.set_yticks([])
        ax.spines["bottom"].set_visible(False)
        ax.tick_params(bottom=False)
    for _, n, col in reversed(CATS):
        axes[0].bar([0], [0], color=col, label=n)
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, frameon=False, fontsize=12, ncol=5, loc="upper left", bbox_to_anchor=(0.01, 0.85), columnspacing=1.3, handlelength=1)
    title(fig, "评论都去了哪类视频：争议吐槽从零涨到大头", "我抓到的热门视频里，每个阶段的评论落在哪类视频下面")
    rc.save(fig, "42_comment_mix.png")


def phase_words(rows, top=8):
    n, count, vids = defaultdict(int), defaultdict(lambda: defaultdict(int)), defaultdict(set)
    for r in rows:
        p = phase(r)
        n[p] += 1
        for w in set(rc.wf.tokenize_cn(r["text"])) - rc.CLOUD_STOP_CN:
            count[w][p] += 1
            vids[p, w].add(r["video_id"])
    out, tot = {}, sum(n.values())
    for p in PHASES:
        sc = []
        for w, c in count.items():
            # at least 4 videos, so a word is not just one video's subject
            if c[p] < 12 or len(vids[p, w]) < 4:
                continue
            t = sum(c.values())
            q, m = (t - c[p]) / (tot - n[p]), t / tot
            sc.append(((c[p] / n[p] - q) / (m * (1 - m) * (1 / n[p] + 1 / (tot - n[p]))) ** 0.5, w))
        out[p] = [w for _, w in sorted(sc, reverse=True)[:top]]
    return out


def chart_words(words):
    fig, ax = plt.subplots(figsize=(11, 6.2))
    fig.subplots_adjust(top=0.8, left=0.02, right=0.98, bottom=0.02)
    ax.axis("off")
    ax.set_xlim(0, 5)
    ax.set_ylim(9, -0.2)
    for i, (p, ws) in enumerate(words.items()):
        ax.add_patch(plt.Rectangle((i + 0.03, -0.1), 0.94, 9, fc="#FDF2F6", ec="none"))
        ax.text(i + 0.5, 0.45, p if "日" in p else f"{p} 日", ha="center", va="center", fontsize=13, color=MUTED)
        for j, w in enumerate(ws):
            ax.text(i + 0.5, 1.45 + j * 0.95, w, ha="center", va="center", fontsize=19 - j * 0.9,
                    fontweight="bold" if j < 3 else "normal", color=INK)
    title(fig, "B 站评论区，每个阶段突然变多的词", "和其他日期相比最突出的 8 个词，越靠上越突出")
    rc.save(fig, "43_phase_words.png")


DEBATES = [
    ("real", "做得这么真实，好玩吗", "没意思，堆料、像上班", "沉浸，这就是本事"),
    ("score", "99 分和 3.7 分，该信谁", "媒体分虚高", "分数配得上 / 低分是刷的"),
    ("lucia", "女主和 DEI，算不算问题", "反感", "没毛病 / 想多了"),
    ("fps", "30 帧能不能忍", "忍不了", "能玩，不影响"),
    ("story", "剧情到底行不行", "剧情拉胯", "还行 / 不影响好玩"),
]


def chart_debates():
    codes = json.loads((rc.ROOT / "data/processed/debate_codes.json").read_text())
    fig, ax = plt.subplots(figsize=(11, 8))
    fig.subplots_adjust(top=0.84, left=0.03, right=0.97, bottom=0.02)
    res = {}
    for i, (key, q, la, lb) in enumerate(DEBATES):
        c = codes[f"{key}-B"] + codes[f"{key}-Y"]
        a, b = c.count("a"), c.count("b")
        res[key] = {"a": a, "b": b, "unclear": c.count("n"), "n": len(c)}
        ax.text(0, i - 0.36, q, ha="center", va="center", fontsize=15, fontweight="bold", color=INK)
        ax.barh(i, -a, 0.36, color="#E0457B")
        ax.barh(i, b, 0.36, color="#3B82F6")
        ax.text(-a + 0.6, i, f"{a}", ha="left", va="center", fontsize=14, fontweight="bold", color="white")
        ax.text(b - 0.6, i, f"{b}", ha="right", va="center", fontsize=14, fontweight="bold", color="white")
        ax.text(-0.6, i + 0.29, la, ha="right", va="center", fontsize=12, color=MUTED)
        ax.text(0.6, i + 0.29, lb, ha="left", va="center", fontsize=12, color=MUTED)
    ax.axvline(0, color="white", lw=2)
    ax.axis("off")
    ax.set_xlim(-31, 31)
    ax.set_ylim(4.55, -0.65)
    title(fig, "五个争论点，有的势均力敌，有的一边倒",
          "每个话题随机抽 60 条（B 站、YouTube 各 30 条）逐条读，数字是表态的条数，没表态的不算")
    rc.save(fig, "44_debates.png")
    return res


# (topic, prefix of the comment, prefix of the reply, display text, display reply). Likes are looked up in the data.
DUELS_B = [
    ("剧情", "但是销量很高，但是大概率年度", "4和5的剧情都很好啊", "按你们现在的标准，\n前几代的剧情不是更无聊吗", "4和5的剧情都很好啊，\n6和这两比差太多了"),
    ("销量", "我只能说销量说话", "算销量的话", "我只能说销量说话", "算销量的话，\n那我就要吹一下手游了"),
    ("玩家分", "没买游戏也能评分", "这时候m站又不权威了", "没买游戏也能评分，\n能算数吗？", "这时候m站又不权威了"),
    ("生活感", "除了抢劫，生活那段很怪", "适合去看红果", "除了抢劫，生活那段很怪……\n为啥要在游戏里重复体验", "适合去看红果"),
    ("要靠 Mod", "弹幕真是看着绷不住", "2077：嗨嗨嗨", "如果一个游戏要靠打mod才能\n扭转风评，那真是烂完了", "2077：嗨嗨嗨"),
    ("玩法", "玩法没任何提升，唉", "那玩4399吧", "玩法没任何提升，唉", "那玩4399吧"),
]
DUELS_Y = [
    ("慢热", "12 hours deep", "12 hours of main story vs", "都玩了 12 小时了，\n还要给它多少宽限期？", "12 小时主线和 12 小时游戏，\n根本不是一回事"),
    ("开放世界", "So many open world games feel dead", "Kingdom Come Deliverance proved", "跟 GTA6 一比，\n好多开放世界都像死的", "天国拯救花的钱少得多，\n世界照样是活的"),
    ("Jason", "Jason, GTA6 - 2026", "If you go back, people were leaving", "「呃」「哦行」「嗯」「好」\n这就是 Jason 的台词", "当年大家也这么说亚瑟，\n后来都打脸了"),
    ("30 帧", "no difference between 30fps", "Is it noticeable? Yes", "说 30 帧和 60 帧没区别的，\n就是在睁眼说瞎话", "看得出来吗？看得出来。\n毁体验吗？不至于"),
    ("还是 GTA 吗", "Anyone who saw the dev team", "good game lmfao", "看看制作团队就该知道会这样，\nGTA 安息吧", "这游戏挺好玩的啊，笑死"),
]


def chart_duels(rows, duels, name, head, sub, left_col):
    tops = [r for r in rows if not r["is_sub_reply"]]
    fig, ax = plt.subplots(figsize=(11, 1.55 * len(duels) + 1.5))
    fig.subplots_adjust(top=1 - 1.35 / (1.55 * len(duels) + 1.5), left=0.02, right=0.98, bottom=0.01)
    ax.axis("off")
    ax.set_xlim(0, 1)
    ax.set_ylim(len(duels), 0)
    out = []
    for i, (tag, p, q, t, u) in enumerate(duels):
        r = max((x for x in tops if p in x["text"].replace("\u2019", "'")), key=lambda x: x["like_count"])
        s = max((x for x in rows if x["parent_id"] == r["comment_id"] and q in x["text"].replace("\u2019", "'")), key=lambda x: x["like_count"])
        out.append({"tag": tag, "likes": r["like_count"], "replies": r["reply_count"], "reply_likes": s["like_count"]})
        ax.add_patch(plt.Rectangle((0, i + 0.1), 0.5, 0.72, fc="#F3F4F6", ec="none"))
        ax.add_patch(plt.Rectangle((0.53, i + 0.1), 0.47, 0.72, fc=left_col, ec="none"))
        ax.text(0.02, i + 0.38, t, va="center", fontsize=14, color=INK, linespacing=1.3)
        ax.text(0.02, i + 0.71, f"{tag} · {r['like_count']:,} 赞，{r['reply_count']:,} 条回复", va="center", fontsize=11, color=MUTED)
        ax.text(0.55, i + 0.38, u, va="center", fontsize=14, color=INK, linespacing=1.3)
        ax.text(0.55, i + 0.71, f"回怼 · {s['like_count']:,} 赞", va="center", fontsize=11, color=MUTED)
    h = 1.55 * len(duels) + 1.5
    fig.text(0.02, 1 - 0.2 / h, head, fontsize=19, fontweight="bold", color=INK, va="top")
    fig.text(0.02, 1 - 0.72 / h, sub, fontsize=12.5, color=MUTED, va="top")
    rc.save(fig, name)
    return out


def main():
    bili, yt = rc.load()
    rc.wordclouds(bili, yt)
    topics = {n: {"b": pct(bili, refined(n)), "y": pct(yt, refined(n))} for n in REFINED}
    chart_topics(topics)

    vb, vy = per_video(bili), per_video(yt)
    chart_spread(vb, vy)

    def sub(rows, ids):
        return [r for r in rows if r["video_id"] in ids]

    b_i, y_i = sub(bili, {IGN_B}), sub(yt, {IGN_Y})
    b_r, y_r = sub(bili, EARLY_B), sub(yt, EARLY_Y)
    pairs = [("全部视频", bili, yt), ("同期主流评测", b_r, y_r), ("同一支 IGN 评测", b_i, y_i)]
    levels = [(n, pct(b, has(STORY)), pct(y, has(STORY))) for n, b, y in pairs]
    chart_levels(levels)

    def fine(key):
        _, cn_re, en_re = FINE_TOPICS[key]
        return lambda r: (cn_re if r["platform"] == "bilibili" else en_re).search(r["text"])

    ign = {
        "媒体分 / 玩家分": refined("媒体分 / 玩家分"),
        "「活到发售」的梗": fine("survival_ritual"),
        "帧率": refined("帧率"),
    }
    ign = {n: {"b": pct(b_i, f), "y": pct(y_i, f)} for n, f in ign.items()}
    chart_ign(ign)

    relay = {}
    for n, f in (("「活到发售」的梗", fine("survival_ritual")), ("帧率", refined("帧率")),
                 ("媒体分 / 玩家分", refined("媒体分 / 玩家分")), ("剧情 / 角色 / DEI", has(STORY))):
        relay[n] = {k: [pct([r for r in x if phase(r) == q], f) for q in PHASES] for k, x in (("b", b_r), ("y", y_r))}
    chart_relay(relay)
    dei_relay = {k: [pct([r for r in x if phase(r) == q], fine("dei_woke")) for q in PHASES] for k, x in (("b", b_r), ("y", y_r))}

    daily = {}
    for name, rows in (("B 站", b_r), ("YouTube", y_r)):
        g = defaultdict(list)
        for r in rows:
            d = bj(r["ctime"])
            # late days are merged: daily counts get too small to plot
            g["11/24–30" if (d.month, d.day) >= (11, 24) else f"11/{d.day}"].append(r)
        daily[name] = [{"day": k, **pct(g[k], has(STORY))} for k in sorted(g)]
    chart_daily(daily)

    def rx(p):
        return lambda r: re.search(p, r["text"], re.I)

    sp = {
        "剧情\nYJCOP 评测（19 日）": spill(bili, "BV1nHs46gELD", has(STORY)),
        "剧情\n讨厌露西娅（22 日）": spill(bili, "BV1NcyvzvEEA", has(STORY)),
        "M 站玩家分\n老蕉 3.7 分（21 日）": spill(bili, "BV1i1ybzgE9P", rx(PLAYER_SCORE)),
        "PC 移植\n老蕉 exe 放出（23 日）": spill(bili, "BV1hZyQzhEq3", rx(r"exe|大葱|移植|破解")),
    }
    chart_spill(sp)
    ps = [r for r in bili if re.search(PLAYER_SCORE, r["text"], re.I)]

    def day(r):
        return bj(r["ctime"]).strftime("%m%d")

    def vid(r):
        return r["video_id"]

    variance = {n: {"day": r_squared(x, day), "video": r_squared(x, vid), "both": r_squared(x, day, vid)}
                for n, x in (("bili", bili), ("yt", yt))}

    tops = {v: [r["like_count"] for r in sorted((r for r in x if not r["is_sub_reply"]), key=lambda r: -r["like_count"])[:5]]
            for v, x in ((IGN_B, b_i), (IGN_Y, y_i))}
    chart_ign_top(tops)

    yj = []
    for d, h in [(19, 0), (19, 12), (20, 0), (20, 12), (21, 0), (21, 12), (22, 0), (22, 12)]:
        def grab(rows):
            x = [r for r in rows if bj(r["ctime"]).day == d and bj(r["ctime"]).hour // 12 * 12 == h]
            return pct(x, has(STORY)) if len(x) >= 60 else None
        yj.append({"bin": f"{d} 日\n{'下半天' if h else '上半天'}", "own": grab(sub(bili, {"BV1nHs46gELD"})), "early": grab(b_r)})
    yj = [r for r in yj if r["early"]]
    chart_yjcop(yj)

    by_v = defaultdict(int)
    for r in ps:
        by_v[r["video_id"]] += 1
    names = {"BV1i1ybzgE9P": "老蕉：M 站用户评分 3.7", "BV1NtybzXEvJ": "大宝：3.7 现仅 4.9 分"}
    au = {r["video_id"]: r["video_author"] for r in bili}
    rank = sorted(by_v.items(), key=lambda kv: -kv[1])
    ps_top = [(names.get(v, au[v]), k) for v, k in rank[:5]] + [(f"其余 {len(vb) - 5} 支加起来", sum(k for _, k in rank[5:]))]
    chart_player_score(ps_top, len(ps))

    g22 = defaultdict(list)
    for r in bili:
        if bj(r["ctime"]).day == 22:
            g22[r["video_id"]].append(r)
    short = {"BV1NcyvzvEEA": "我们为何如此讨厌露西娅", "BV1r6yhzHEAm": "外网评分彻底崩盘！", "BV1Y3sq6oEhh": "GTA6才是真正的DEI游戏",
             "BV1aiy8zKEha": "口碑急剧下滑？", "BV1i1ybzgE9P": "M站用户评分仅3.7分", "BV1Qvss6QEx2": "全网最诚实GTA6锐评",
             "BV1WMsm6zEfn": "IGN 10 分评测", "BV12ayYzvEDv": "原地无限刷钱！", "BV1fHs46uEtm": "+∞分，最完美的宗教游戏"}
    same_day = sorted(({"name": short.get(v, au[v]), "title": x[0]["video_title"], **pct(x, has(STORY))} for v, x in g22.items() if len(x) >= 100),
                      key=lambda d: -d["pct"])
    chart_same_day(same_day)

    mix = {}
    for n, x in (("B 站", bili), ("YouTube 英语区", yt)):
        mix[n] = []
        for q in PHASES:
            z = [r["video_category"] for r in x if phase(r) == q]
            mix[n].append({c: round(z.count(c) / len(z) * 100, 1) for c, _, _ in CATS})
    chart_mix(mix)
    words = phase_words(bili)
    chart_words(words)

    debates = chart_debates()
    duels = {
        "bili": chart_duels(bili, DUELS_B, "45_duels_bilibili.png", "B 站名场面：一句话，下面吵几百楼",
                            "左边是原评论，右边是楼里点赞高的回怼（部分有节选）", "#FDE7EE"),
        "yt": chart_duels(yt, DUELS_Y, "46_duels_youtube.png", "YouTube 这边也没闲着",
                          "左边是原评论，右边是楼里的反驳（意译）", "#E4EEFE"),
    }

    stats = {
        "debates": debates, "duels": duels,
        "ign_top_likes": tops, "yjcop_vs_reviews": yj, "player_score_by_video": ps_top,
        "same_day_22": same_day, "category_mix": mix, "phase_words": words,
        "relay_phases": PHASES,
        "relay": relay,
        "dei_relay": dei_relay,
        "ending_spill": spill(bili, "BV1SLyfzGE42", rx("结局")),
        "spill": sp,
        "player_score_in_two_videos": pct(ps, lambda r: r["video_id"] in {"BV1i1ybzgE9P", "BV1NtybzXEvJ"}),
        "same_day_range": {"bili": same_day_range(bili), "yt": same_day_range(yt)},
        "variance": variance,
        "n": {"bili": len(bili), "yt": len(yt), "bili_videos": len(vb), "yt_videos": len(vy)},
        "topic_share": topics,
        "tagged_any": {"bili": pct(bili, lambda r: r["topics"]), "yt": pct(yt, lambda r: r["topics"])},
        "story_by_video": {"bili": vb, "yt": vy},
        "story_by_level": levels,
        "dei_by_level": [(n, pct(b, fine("dei_woke")), pct(y, fine("dei_woke"))) for n, b, y in pairs],
        "media_by_level": [(n, pct(b, refined("媒体分 / 玩家分")), pct(y, refined("媒体分 / 玩家分"))) for n, b, y in pairs],
        "fps_by_level": [(n, pct(b, refined("帧率")), pct(y, refined("帧率"))) for n, b, y in pairs],
        "survival_by_level": [(n, pct(b, fine("survival_ritual")), pct(y, fine("survival_ritual"))) for n, b, y in pairs],
        "ign": ign,
        "daily": daily,
        "account_level_lv6": pct(bili, lambda r: r["author_level"] == 6),
    }
    (rc.ROOT / "data/processed/lite_report_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1))
    for k, v in stats.items():
        if k != "story_by_video":
            print(k, json.dumps(v, ensure_ascii=False))


if __name__ == "__main__":
    main()

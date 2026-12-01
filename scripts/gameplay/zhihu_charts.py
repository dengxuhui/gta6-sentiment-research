"""Charts and audited numbers for reports/zhihu-gameplay.md.

Differences from analyze_gameplay_ecosystem.py (why the numbers differ from the long report):
  * Favorite rates use only Bilibili videos found by the default ("totalrank") sort. The
    "most favorited" sort was applied to money/gear/tips queries but not to walkthrough or
    sandbox ones, so pooling all sorts inflates the former.
  * Titles of that subset were read one by one; OVERRIDE fixes mislabeled or off-topic ones.
All dates are Beijing time. Output: charts/gameplay/z*.png, data/gameplay/zhihu_gameplay_stats.json
"""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA, OUT = ROOT / "data" / "gameplay", ROOT / "charts" / "gameplay"
PINK, BLUE, GRAY, INK, MUTED, GREEN, AMBER = "#FB7299", "#3B82F6", "#E5E7EB", "#1F2937", "#6B7280", "#059669", "#F59E0B"
PALE_PINK, PALE_BLUE, PALE = "#FCE7EF", "#E4EEFD", "#F3F4F6"
plt.rcParams.update({
    "font.sans-serif": ["Hiragino Sans GB", "STHeiti", "Arial Unicode MS", "DejaVu Sans"], "axes.unicode_minus": False,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False, "font.size": 14,
    "axes.edgecolor": "#D1D5DB", "figure.facecolor": "white",
})
CST = timezone(timedelta(hours=8))

CAT = {"weapons_vehicles": "武器 / 车辆点位", "collectibles_platinum": "全收集 / 白金", "money_economy": "刷钱 / 抢劫",
       "tips_settings": "技巧 / 设置", "guide": "章节 / 据点攻略", "secrets_quests": "隐藏任务 / 彩蛋",
       "walkthrough_endings": "流程实况 / 结局", "sandbox_police": "通缉 / 物理整活"}
# Manual review of every Bilibili default-sort title with >= 2000 views. Key: chars 3-8 of the BV id.
OVERRIDE = {k: cat for cat, ids in {
    None: "18v1pz 1S91Hz 1Mr1Vz 1uR1Mz 1uo1Hz 1Dm17z 12Q1Sz 1KB18z 1CjsQ6 1u1ynz 153yJz 1gfybz 1mp1yz 18E12z "
          "1zA1Uz 1YosU6 1uh18z 1Exyaz 1jP1Wz",
    "money_economy": "1Ec1cz 1yS1Vz 1hA1Kz 1ED1jz",
    "tips_settings": "1xE1Mz 1ob1Lz 1b51Jz 1Zmsq6",
    "weapons_vehicles": "1hv1Fz 1zQ1Tz 16P1jz 1j2y6z",
    "secrets_quests": "1Wfynz 1BzyBz 1Gd12z",
    "collectibles_platinum": "1bD1Kz",
    "walkthrough_endings": "1AWsh6 1K517z",
    "guide": "1WsyVz 11aykz 18W1tz 13P17z 1Kh1tz 1T91Kz 1fT1jz 13Kypz 1cP1Tz",
}.items() for k in ids.split()}

D = json.load(open(DATA / "gameplay_classified.json", encoding="utf-8"))
B = [v for v in D if v["platform"] == "bilibili"]
Y = [v for v in D if v["platform"] == "youtube"]
S: dict = {}


def save(fig, name):
    fig.savefig(OUT / name, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def head(fig, text, sub, h):
    fig.text(0.02, 1 - 0.2 / h, text, fontsize=19, fontweight="bold", color=INK, va="top")
    fig.text(0.02, 1 - 0.72 / h, sub, fontsize=12.5, color=MUTED, va="top", linespacing=1.4)


def new(h, left=0.02, right=0.98, bottom=0.01, w=11):
    fig, ax = plt.subplots(figsize=(w, h))
    fig.subplots_adjust(top=1 - 1.45 / h, left=left, right=right, bottom=bottom)
    return fig, ax


def wan(n):
    return f"{n / 1e4:.0f} 万" if n >= 1e5 else f"{n / 1e4:.1f} 万"


def comment(p, author=None):
    """Most-liked stored comment containing p; fails loudly if the quote is not in the data."""
    hits = [c for v in D if author in (None, v["author"]) for c in v.get("top_comments") or [] if p in c["text"]]
    return max(hits, key=lambda c: c["likes"])


# z1 concentration ------------------------------------------------------------
def z1():
    fig, ax = new(4.3, left=0.12, bottom=0.05)
    S["z1"] = {}
    for y, (nm, P, c) in enumerate((("B 站", B, PINK), ("YouTube", Y, BLUE))):
        vs = sorted((v["views"] for v in P), reverse=True)
        t = sum(vs)
        parts = [vs[0] / t * 100, sum(vs[1:10]) / t * 100, sum(vs[10:]) / t * 100]
        S["z1"][nm] = [round(p, 1) for p in parts] + [t, len(P), int(np.median(vs))]
        x = 0
        for p, al, lab in zip(parts, (1, 0.55, 0.2), ("第 1 名", "第 2～10 名", f"其余 {len(P) - 10} 条")):
            ax.barh(y, p, left=x, color=c, alpha=al, height=0.55, ec="white", lw=2)
            if p > 12:
                ax.text(x + p / 2, y, f"{lab}\n{p:.1f}%", ha="center", va="center", fontsize=13, color="white" if al == 1 else INK)
            else:
                ax.text(x + p / 2, y - 0.4, f"{lab} {p:.1f}%", ha="left", va="center", fontsize=12, color=MUTED)
            x += p
    ax.set_yticks([0, 1], ["B 站", "YouTube"], fontsize=15)
    ax.set_ylim(1.45, -0.5)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(length=0)
    head(fig, "B 站三分之一的播放，来自同一条视频", "样本里全部播放量怎么分的：B 站 544 条，YouTube 375 条", 4.3)
    save(fig, "z1_concentration.png")


# z2 favorite rate by type ------------------------------------------------------
def audited():
    rows = []
    for v in B:
        if v["views"] < 2000 or not any(q.endswith(":totalrank") for q in v["matched_queries"]):
            continue
        cat = OVERRIDE.get(v["video_id"][2:8], v["primary_category"])
        if cat:
            rows.append({**v, "cat": cat})
    ids = {v["video_id"][2:8] for v in B}
    print("override ids not found:", [k for k in OVERRIDE if k not in ids])
    return rows


def z2(rows):
    st = sorted(((float(np.median([v["fav_rate_pct"] for v in rows if v["cat"] == c])), sum(v["cat"] == c for v in rows), c) for c in CAT))
    S["z2"] = {"n": len(rows), "median": {c: [round(m, 2), n] for m, n, c in st}}
    fig, ax = new(6.4, left=0.2, right=0.94, bottom=0.03)
    for i, (m, n, c) in enumerate(st):
        ax.barh(i, m, color=PINK if m >= 2.5 else GRAY, height=0.62)
        ax.text(m + 0.07, i, f"{m:.1f}%", va="center", fontsize=14, color=INK, fontweight="bold")
    ax.set_yticks(range(len(st)), [f"{CAT[c]}（{n}）" for _, n, c in st], fontsize=13.5)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(length=0)
    head(fig, "每 100 次播放，有几次点了收藏", f"B 站默认排序搜到、播放 2000 以上的 {len(rows)} 条，取中位数，括号里是条数", 6.4)
    save(fig, "z2_fav_rate.png")


# z3 hot list vs saved list -------------------------------------------------------
def z3(rows):
    hot = sorted(rows, key=lambda v: -v["views"])[:6]
    fav = sorted([v for v in rows if v["views"] >= 10000], key=lambda v: -v["fav_rate_pct"])[:6]
    S["z3"] = {"hot": [[v["title"], v["views"], v["fav_rate_pct"]] for v in hot], "fav": [[v["title"], v["views"], v["fav_rate_pct"]] for v in fav]}
    names = {
        "1NDsS6": "全任务全剧情流程通关", "1t9sk6": "主线全流程实况（真结局）", "1QVs26": "全流程全支线通关解说",
        "1fEyjz": "我是全网第一个消 6 星的人", "11dsS6": "全任务电影式流程", "1YFsb6": "车细节有多恐怖",
        "18114z": "480 张收藏卡全收集", "17C12z": "最强传说消音狙，怎么拿", "1bB1pz": "五把传奇消音武器",
        "1zQ1Tz": "1010 特别版古罗帝猎豹，怎么拿", "1951Nz": "「空气包」刷钱 BUG", "1mG1bz": "原地翻倍复制，5 分钟 150 万",
    }
    fig, ax = new(7.6)
    ax.axis("off"); ax.set_xlim(0, 1); ax.set_ylim(6.5, -0.1)
    for x, w, lab, L, col in ((0, 0.485, "播放最多", hot, PALE), (0.515, 0.485, "收藏率最高（播放过万）", fav, PALE_PINK)):
        ax.text(x, 0.12, lab, fontsize=15, fontweight="bold", color=INK, va="center")
        for i, v in enumerate(L):
            ax.add_patch(plt.Rectangle((x, i + 0.4), w, 0.86, fc=col, ec="none"))
            ax.text(x + 0.02, i + 0.7, names[v["video_id"][2:8]], fontsize=13.5, color=INK, va="center")
            ax.text(x + 0.02, i + 1.02, f"{wan(v['views'])}播放 · 收藏率 {v['fav_rate_pct']:.1f}%", fontsize=11.5, color=MUTED, va="center")
    head(fig, "看的是一批，存的是另一批", "B 站，和上一张图同一批视频", 7.6)
    save(fig, "z3_hot_vs_saved.png")


# z4 one creator's money glitches ---------------------------------------------------
def z4():
    pick = [("2分钟7000刀", "存读档，反复刷物资", "2 分钟 7000 刀"), ("7分钟狂刷10万刀", "双主角来回切，原地卖", "7 分钟 10 万刀"),
            ("一趟141万刀", "无限叠背包", "一趟 141 万刀"), ("空气包", "凭空刷「空气包」", "几秒 200 万")]
    fig, ax = new(4.6)
    ax.axis("off"); ax.set_xlim(0, 4); ax.set_ylim(1, 0)
    S["z4"] = []
    for i, (p, how, claim) in enumerate(pick):
        v = next(v for v in B if v["author"] == "塞尔达小马" and p in v["title"])
        S["z4"].append([v["date_cn"], v["title"], v["views"], v["fav_rate_pct"]])
        ax.add_patch(plt.Rectangle((i + 0.02, 0.02), 0.94, 0.92, fc=PINK, alpha=0.16 + 0.2 * i, ec="none"))
        ax.text(i + 0.1, 0.16, f"11 月 {int(v['date_cn'][-2:])} 日", fontsize=13, color=INK, va="center")
        ax.text(i + 0.1, 0.4, claim, fontsize=18, fontweight="bold", color=INK, va="center")
        ax.text(i + 0.1, 0.6, how, fontsize=13, color=INK, va="center")
        ax.text(i + 0.1, 0.82, f"{wan(v['views'])}播放\n收藏率 {v['fav_rate_pct']:.1f}%", fontsize=11.5, color=INK, va="center", linespacing=1.4)
    head(fig, "同一个 UP 主，九天里四种刷法", "B 站 UP 主「塞尔达小马」，数字照搬视频标题，没有实测", 4.6)
    save(fig, "z4_money_glitch.png")


# z5 YouTube relay by phase -----------------------------------------------------------
def z5():
    ph = [("18～20 日", 18, 20), ("21～23 日", 21, 23), ("24～28 日", 24, 28), ("29～30 日", 29, 30)]
    ser = [("tips_settings", "技巧 / 设置", GREEN), ("walkthrough_endings", "流程 / 结局", "#7C3AED"),
           ("money_economy", "刷钱 / 抢劫", AMBER), ("secrets_quests", "隐藏任务 / 彩蛋", "#DB2777"), ("weapons_vehicles", "武器 / 车辆", BLUE)]
    groups = [[v for v in Y if a <= int(v["date_cn"][-2:]) <= b] for _, a, b in ph]
    S["z5"] = {"n": [len(g) for g in groups], "pct": {}}
    fig, ax = new(6.4, left=0.04, right=0.8, bottom=0.1)
    ends = []
    for c, lab, col in ser:
        y = [100 * sum(v["primary_category"] == c for v in g) / len(g) for g in groups]
        S["z5"]["pct"][c] = [round(a, 1) for a in y]
        big = c != "weapons_vehicles"
        ax.plot(range(4), y, "-o", color=col, lw=3, ms=8, alpha=1 if big else 0.45)
        k = int(np.argmax(y))
        if big:
            ax.text(k, y[k] + 1.6, f"{y[k]:.0f}%", ha="center", color=col, fontsize=14, fontweight="bold")
        ends.append([y[-1], lab, col])
    ends.sort(key=lambda e: e[0])
    for i in range(1, len(ends)):
        ends[i].append(0)
    pos = [e[0] for e in ends]
    for i in range(1, len(pos)):
        pos[i] = max(pos[i], pos[i - 1] + 2.3)
    for (yv, lab, col, *_), p in zip(ends, pos):
        ax.text(3.1, p, lab, color=col, fontsize=14, va="center")
    ax.set_xticks(range(4), [f"{p[0]}\n{len(g)} 条" for p, g in zip(ph, groups)])
    ax.set_yticks([]); ax.set_ylim(0, 40); ax.set_xlim(-0.25, 3.05)
    ax.tick_params(length=0)
    head(fig, "YouTube：每隔几天换一个主角", "每段时间发布的视频里，各类占多少（另外两类没画）", 6.4)
    save(fig, "z5_relay.png")


# z6 endings -----------------------------------------------------------------------------
def z6():
    pts = []
    for v in Y:
        m = re.search(r"(\d+)\+? (?:NEW )?Endings", v["title"], re.I)
        if m and "Good Ending" not in v["title"]:
            pts.append((datetime.fromtimestamp(v["pubdate"], CST), int(m.group(1)), v["author"], v["title"], v["views"]))
    pts.sort()
    S["z6"] = [[str(p[0]), *p[1:]] for p in pts]
    run = [p for i, p in enumerate(pts) if p[1] > max([q[1] for q in pts[:i]], default=0)]
    fig, ax = new(6.2, left=0.04, right=0.97, bottom=0.08)
    ax.scatter([p[0] for p in pts], [p[1] for p in pts], s=90, color="#9CA3AF", zorder=2)
    ax.step([p[0] for p in run], [p[1] for p in run], where="post", color=BLUE, lw=2.5, zorder=1)
    ax.scatter([p[0] for p in run], [p[1] for p in run], s=130, color=BLUE, zorder=3)
    for p in run:
        plus = "+" if f"{p[1]}+" in p[3] else ""
        dx = {5: -2.5, 6: 1.5, 14: -2, 15: -3}.get(p[1], 0)
        ax.text(p[0] + timedelta(hours=dx), p[1] + 0.8, f"{p[1]}{plus}", ha="center", fontsize=15, fontweight="bold", color=BLUE)
    f16 = next(p for p in pts if "FINAL AND LAST" in p[3])
    ax.annotate("16 个，标题写着\n「FINAL AND LAST」", (f16[0], f16[1]), xytext=(f16[0] + timedelta(hours=14), 11.5),
                fontsize=13, color=MUTED, arrowprops=dict(arrowstyle="-", color="#9CA3AF"), linespacing=1.4)
    ax.set_ylim(0, 27); ax.set_yticks([])
    ax.set_xlim(datetime(2026, 11, 20, 6, tzinfo=CST), datetime(2026, 11, 27, tzinfo=CST))
    ax.xaxis.set_major_locator(matplotlib.dates.DayLocator(tz=CST))
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%-d 日", tz=CST))
    ax.tick_params(length=0)
    head(fig, "五天，从 4 个结局数到 23+ 个", "YouTube 视频标题里写的结局数，蓝线是当时的最高纪录\n灰点是没破纪录的。各家算法不一样，小分支算不算差很多", 6.2)
    fig.subplots_adjust(top=1 - 1.75 / 6.2)
    save(fig, "z6_endings.png")


def cards(name, h1, sub, items, color):
    h = 1.12 * len(items) + 1.5
    fig, ax = new(h)
    ax.axis("off"); ax.set_xlim(0, 1); ax.set_ylim(len(items), 0)
    S[name] = []
    for i, (p, author, big, small) in enumerate(items):
        c = comment(p, author)
        S[name].append([c["likes"], p, big])
        ax.add_patch(plt.Rectangle((0, i + 0.06), 1, 0.86, fc=color, ec="none"))
        ax.text(0.02, i + 0.36, big, fontsize=15, color=INK, va="center")
        ax.text(0.02, i + 0.69, small, fontsize=11.5, color=MUTED, va="center")
        ax.text(0.98, i + 0.5, f"{c['likes']:,} 赞", fontsize=14, color=INK, va="center", ha="right", fontweight="bold")
    head(fig, h1, sub, h)
    save(fig, name + ".png")


def z789():
    cards("z7_tips", "评论区里的冷知识，比视频还实用", "视频下的玩家评论，大意翻译，点赞截至 11 月 30 日", [
        ("A fucking parrot told me", None, "店里有鹦鹉会告诉你钱藏在哪", "YouTube · 原话说那家店本来都没想抢"),
        ("dark blue buildings are enterable", None, "地图上深蓝色的房子能进", "YouTube · 另一条 1,688 赞的也这么说，浅蓝的进不去"),
        ("Double tapping the exit vehicle", None, "双击下车键，车不熄火", "YouTube · 抢完上车就能走"),
        ("click R1 to use the doors as cover", None, "下车时按 R1，拿车门当掩体", "YouTube · 跟警察学的"),
        ("GREEN trunks", None, "专注模式看路边的车，后备箱绿色有钱，红色有枪", "YouTube"),
        ("五米开外", None, "吹口哨只会引来你瞄的那个人", "B 站 · 清据点全靠口哨钓鱼"),
        ("切角色让队友开车", None, "被追的时候让队友开车，自己拿霰弹枪", "B 站 · 说队友冲卡比自己开还猛"),
    ], PALE_BLUE)
    cards("z8_corrections", "看攻略之前，先翻翻评论", "视频下的玩家纠错，大意转述。点赞有多有少，都是个人说法", [
        ("You cant just register these cars", None, "「最稀有的 50 辆车」：有些带高级追踪器，开走也注册不了", "YouTube · 要到第三章末、第四章初才能拆"),
        ("先刷的12.6", None, "「无限刷钱」：银卡限额 10 万，刷多了汇款全卡住", "B 站 · 说只能等第四章账户升级"),
        ("回档百分之99也可以", None, "「第三章错过就没了」：说绝大多数都能补", "B 站 · 通关后还在慢慢清，进度 75%"),
        ("rainy day fund back", None, "「存的应急金没了」：还能拿回来", "YouTube · 在房子底下的锁箱里，旁边是你的蛇"),
        ("basically aint true", None, "「10 辆无追踪器的车」：更新之后大多不成立了", "YouTube · 说只剩两辆还能免费注册"),
        ("标题悖论了", None, "「开局就能抢 ATM」：染料一爆，钱袋捡不起来", "B 站 · 要第三章解锁染料屏蔽器，油管也有攻略这么教"),
    ], "#FEF3DC")
    cards("z9_no_use", "钱刷够了，然后呢", "YouTube《在 GTA6 里赚钱有什么意义》下的高赞评论，大意翻译", [
        ("This is by far the biggest issue", "Hyxx Gaming", "这是这游戏目前最大的问题", "YouTube"),
        ("They need hotels you can stay in", "Hyxx Gaming", "该有能住的酒店，不用大老远跑回公寓睡觉", "YouTube"),
        ("feels almost like a test demo", "Hyxx Gaming", "感觉像是给线上模式打样的", "YouTube"),
        ("replacing the stairs, roof", "Hyxx Gaming", "第一章又修屋顶又刷漆，我以为后面大房子能自己装修", "YouTube"),
    ], PALE)


def z10():
    bk = [("3 分钟内", 0, 180), ("3～10 分钟", 180, 600), ("10～25 分钟", 600, 1500), ("25 分钟以上", 1500, 10**9)]
    S["z10"] = {}
    fig, ax = new(5.4, left=0.03, bottom=0.1)
    for k, (nm, P, c) in enumerate((("B 站", B, PINK), ("YouTube", Y, BLUE))):
        for i, (lab, lo, hi) in enumerate(bk):
            p = 100 * sum(lo <= v["duration_sec"] < hi for v in P) / len(P)
            S["z10"][f"{nm} {lab}"] = round(p, 1)
            ax.bar(i + (k - 0.5) * 0.38, p, 0.36, color=c, label=nm if i == 0 else None)
            ax.text(i + (k - 0.5) * 0.38, p + 1, f"{p:.0f}%", ha="center", fontsize=14, color=INK)
    ax.set_xticks(range(4), [b[0] for b in bk], fontsize=14)
    ax.set_yticks([]); ax.tick_params(length=0); ax.set_ylim(0, 60)
    ax.legend(frameon=False, loc="upper right")
    head(fig, "一个像小抄，一个像教材", "样本里不同时长的视频各占多少", 5.4)
    save(fig, "z10_duration.png")


def extras():
    """Numbers quoted in the text only."""
    vs = sorted(B, key=lambda v: -v["views"])
    def share(P):
        t = sum(v["views"] for v in P); c = Counter()
        for v in P: c[v["primary_category"]] += v["views"]
        return {k: round(x / t * 100, 1) for k, x in c.most_common(3)}
    S["B share all / without top10"] = [share(vs), share(vs[10:])]
    S["top_video"] = [vs[0]["title"], vs[0]["views"], round(vs[0]["duration_sec"] / 3600, 1), len(vs[0]["pages"])]
    S["total_views"] = sum(v["views"] for v in D)
    skip = {"Assassin月", "阿Ben频道", "奥特曼大闹哥谭", "叫我国宝就好", "剑舞苍穹丶", "众生观察室"}
    loc = [v for v in B if v["author"] not in skip and not re.search("现代战争|OST", v["title"]) and
           re.search(r"原作者|原标题|原视频|熟肉|youtube\.com|youtu\.be", ((v.get("description") or "") + v["title"]).lower())]
    S["attributed_reposts"] = [len(loc), round(len(loc) / len(B) * 100, 1)]
    S["bili money by day"] = {d: sum(v["date_cn"].endswith(d) and v["primary_category"] == "money_economy" for v in B) for d in [f"11-{i}" for i in range(18, 31)]}
    h = next(v for v in Y if v["author"] == "Hyxx Gaming")
    S["hyxx"] = [h["title"], h["views"], h["date_cn"]]


rows = audited()
z1(); z2(rows); z3(rows); z4(); z5(); z6(); z789(); z10(); extras()
(DATA / "zhihu_gameplay_stats.json").write_text(json.dumps(S, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
print(json.dumps(S, ensure_ascii=False, indent=None, default=str))
# Multi-part uploads count every part's plays, which deflates favorites/plays. Check single-part only.
single = [v for v in rows if len(v.get("pages") or []) <= 1]
print("single-part medians", {c: (round(float(np.median([v["fav_rate_pct"] for v in single if v["cat"] == c])), 2),
                                  sum(v["cat"] == c for v in single)) for c in CAT})

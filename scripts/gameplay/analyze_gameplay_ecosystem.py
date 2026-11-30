"""Clean, classify, and quantitatively analyze Bilibili & YouTube GTA 6 gameplay-sharing videos."""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data" / "gameplay"

CN_TZ = timezone(timedelta(hours=8))

CAT_LABELS = {
    "money_economy": "刷钱/致富与犯罪经济",
    "secrets_quests": "隐藏任务/彩蛋与秘密探索",
    "walkthrough_endings": "主线流程/多结局与章节防错过",
    "weapons_vehicles": "稀有载具/传说武器与改装",
    "tips_settings": "新手技巧/隐藏机制与画质设置",
    "collectibles_platinum": "全收集/白金奖杯与高难挑战",
    "sandbox_police": "沙盒物理实测/流言与6星通缉",
}


def parse_bili_duration(dur_str: str, dur_sec: int | None = None) -> int:
    if dur_sec and dur_sec > 0:
        return int(dur_sec)
    if not dur_str:
        return 0
    parts = [int(p) for p in re.findall(r"\d+", str(dur_str))]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    return parts[0] if parts else 0


def is_non_gameplay_noise(v: dict[str, Any]) -> str | None:
    title = (v.get("title") or "").strip()
    tl = title.lower()
    desc = (v.get("description") or "").lower()

    # Pure industry critique / review / drama / controversy
    if re.search(
        r"exposed a big problem|exposed the gaming industry|biggest lie|has a massive problem|metacritic|user score|woke|dei\b|"
        r"评测|测评|风评|差评|口碑|烂作|跌落神坛|ign\s*99|m站|媒体评分|值不值得买|为什么这么多人骂",
        tl,
    ):
        if not re.search(r"攻略|技巧|刷钱|教程|指南|tips|guide|glitch|location|how to", tl):
            return "review_controversy"

    # Pure romance / cutscene / trailer / reaction / IRL memes / fails
    if re.search(
        r"滚床单|浪漫场景|浴室情节|开场动画|白金汉宫|甲亢哥|ishowspeed.*react|stream highlight|大司马.*警告|"
        r"游戏自由度太高也不是什么好事|最丢脸死法|搞笑名场面|funny moments|fails\s*-?\s*#|cosplay|trailer|预告|"
        r"收租mandy|曼迪浴室|卡内衣|最好看的女npc|最美npc|女角色颜值|身材|夜场这么刺激",
        tl,
    ):
        if not re.search(r"攻略|教程|指南|技巧|全流程|刷钱|收集|隐藏任务|彩蛋|机制|通缉", tl):
            return "meme_cutscene_irl"

    return None


def classify_primary(v: dict[str, Any]) -> str:
    title = (v.get("title") or "").strip()
    tl = title.lower()
    seed = set(v.get("seed_themes") or [])

    scores: dict[str, float] = {k: 0.0 for k in CAT_LABELS}

    # 1. Money & Economy (Glitches, Bank/Jewelry/ATM Robberies, Legal Money, Money Freeze)
    if re.search(
        r"刷钱|赚钱|致富|暴富|百万|刷物资|刷物品|空气包|泰龙|销赃|抢银行|抢遍.*银行|银行抢劫|银行大?劫案|金库|洗劫.*珠宝|珠宝店|抢\s*atm|拉\s*atm|银行账户|冻结.*钱|合法赚钱|守法市民|"
        r"money glitch|make money|get rich|unlimited money|infinite money|money method|money bag|money guide|atm robber|bank robber|rob banks|robberies|"
        r"robbed every vault|every vault|steal everything from a bank|freezes your money|legal ways to get rich|making money|dupe.*money|fastest money|500k|1,000,000|\$100k|\$10m|500% payout|cartel heist.*money|perfect.*heist",
        tl,
    ):
        scores["money_economy"] += 7.0
    if re.search(r"glitch|exploit|邪道|无限刷|复制|bug.*刷", tl):
        scores["money_economy"] += 3.5

    # 2. Hidden Quests, Easter Eggs & Secrets
    if re.search(
        r"隐藏任务|支线任务|随机事件|彩蛋|秘密|神秘|冷战任务|外星人|大脚怪|怪物|怪兽|打破次元壁|意识到自己是游戏|罪恶都市.*彩蛋|水下洞穴|深海洞穴|福瑞|兽装男|臭猿|陌生人和怪胎|丢失的面粉|朗姆酒任务|"
        r"easter egg|secret mission|secret location|hidden location|secrets.*found|every monster|bigfoot|sasquatch|alien abduction|underwater cave|"
        r"strangers.*freaks|side quest|random event|mysteries|creepy|haunted|ghost ship|permanent stat boost|secrets you will regret|secret.*encounter",
        tl,
    ):
        scores["secrets_quests"] += 7.0

    # 3. Walkthrough, Endings, Chapter Missables & Story Missions / Stronghold Loots
    if re.search(
        r"全流程|流程攻略|流程解说|主线|通关|全任务|全剧情|结局|分支|第[一二三四五1-5]章.*(必做|结束前|错过|攻略)|怎么过|卡关|劫案攻略|抢劫任务|原来妮可能救|"
        r"all \d* ?endings|best ending|true ending|good ending|bad ending|secret ending|endings explained|endings breakdown|"
        r"walkthrough|chapter \d+.*(walkthrough|finish|before|must do)|don't finish chapter|don't miss.*chapter|mission guide|heist guide|"
        r"all key valuables|brook.?s? boatworks|kingpin bowling|la cascara|farm fix|safe code|stealth walkthrough|heist.*save everyone",
        tl,
    ):
        scores["walkthrough_endings"] += 7.0
    if re.search(r"missable|错过就", tl):
        scores["walkthrough_endings"] += 3.0

    # 4. Weapons, Vehicles & Customization
    if re.search(
        r"武器|金枪|黄金\s*ak|冲锋枪|狙击|awm|霰弹|手枪|左轮|步枪|枪械|载具|稀有车|跑车|超跑|免费.*车|隐藏车|改装|喷漆|卡马乔|古罗帝|猎豹|车系统|车细节|军用载具|"
        r"secret weapon|gold weapon|legendary weapon|legendary gun|unique weapon|best weapon|free weapon|secret car|rare car|rarest.*car|unique car|best car|custom car|classic car|"
        r"trucks.*vehicles|off-road vehicles|tracker-free|no-tracker|mod shop|customization|tuning|fast & furious|paul walker|vehicle location|garage|stealing.*cars",
        tl,
    ):
        scores["weapons_vehicles"] += 7.0

    # 5. Beginner Tips, Hidden Mechanics, Controls & Settings
    if re.search(
        r"新手|入坑|开荒|必看|必知|实用技巧|进阶教学|隐藏技巧|隐藏按键|按键|操作|设置|优化|补帧|小黄鸭|画质|画面|卡顿|模糊|崩溃|闪退|避坑|大坑|你最好知道|没有.*告诉你|游戏没教|"
        r"\btips\b|\btricks\b|beginners? guide|things.*doesn't tell you|mistakes you shouldn't|hidden mechanics|game changing mechanics|mécaniques cachées|"
        r"wish i knew|things you (need|should) to do|first \d+ things|secret controls|settings guide|best settings|controller settings|graphics settings|features you didn't know|50 new features|perfect start",
        tl,
    ):
        scores["tips_settings"] += 7.0

    # 6. Collectibles, 100% Completion & Platinum Trophies
    if re.search(
        r"全收集|白金|奖杯|成就|100%|百分百|收集品|靶场金牌|冥想位置|冥想点|收藏卡|火烈鸟|无人机小游戏|"
        r"all collectibles|collectible.*location|100%.*guide|trophy guide|achievement guide|platinum|ten pin trophy|gold medal|car parts locations",
        tl,
    ):
        scores["collectibles_platinum"] += 7.5

    # 7. Sandbox Physics, Mythbusters, Details & 6-Star Wanted / Police
    if re.search(
        r"通缉|6星|六星|五星|5星|消星|警察|警局|警追|堵桥|物理|实测|测试|流言|对比|细节.*恐怖|细节有多|想不到的细节|神人测试|自由度|npc.*真实|坦克.*警|f1车手|"
        r"testing everything|busting.*myths|busted.*myths|mythbusters|insane details|things you.d never notice|ridiculous realism|"
        r"6.?star|5.?star|wanted level|police chase|police.*system|cop shootout|car physics|physics comparison|vs gta|can a tank|experiment|military base",
        tl,
    ):
        scores["sandbox_police"] += 7.0

    # Mild tie-breaking via seed_themes
    seed_map = {
        "money_glitch": "money_economy",
        "hidden_secrets": "secrets_quests",
        "mission_walkthrough": "walkthrough_endings",
        "gear_vehicles": "weapons_vehicles",
        "tips_mechanics": "tips_settings",
        "collectibles_100": "collectibles_platinum",
        "sandbox_experiments": "sandbox_police",
    }
    for s in seed:
        if s in seed_map:
            scores[seed_map[s]] += 1.0

    # Disambiguation priorities for hybrid titles
    if re.search(r"all \d* ?endings|真结局|完美结局|隐藏结局|good ending|bad ending", tl):
        scores["walkthrough_endings"] += 4.5
    if re.search(r"补帧|画面.*设置|settings guide|best settings|controller settings|graphics settings", tl):
        scores["tips_settings"] += 4.5
    if re.search(r"全流程|流程攻略|流程通关|故事流程", tl) and not re.search(r"全收集|100%|白金", tl):
        scores["walkthrough_endings"] += 3.5
    if re.search(r"刷钱|money glitch|make money|get rich|抢银行|抢遍.*银行|rob banks|bank robber|atm robber|vault|银行大?劫案|cartel heist.*money|500% payout", tl):
        scores["money_economy"] += 3.0
    if re.search(r"key valuables|safe code|brook.?s? boatworks|kingpin bowling|la cascara|farm fix", tl):
        scores["walkthrough_endings"] += 3.5
    if re.search(r"permanent stat boost|冷战任务|外星人.*任务|alien abduction", tl):
        scores["secrets_quests"] += 3.5
    if re.search(r"50 rarest|50 台稀有车|金色武器全收集|secret.*gold weapons|all 14 mod shops|legendary guns|unique weapons|车系统深度体验", tl):
        scores["weapons_vehicles"] += 4.0
    if re.search(r"6.?star|消6星|六星通缉|通缉系统|mythbusters|busting.*myths|busted.*myths|testing everything|vs gta|物理.*对比", tl):
        scores["sandbox_police"] += 4.0

    best_cat, best_score = max(scores.items(), key=lambda kv: kv[1])
    if best_score < 1.5:
        # Use primary seed theme instead of blindly dumping into sandbox_police
        for s in v.get("seed_themes") or []:
            if s in seed_map:
                return seed_map[s]
        return "sandbox_police"
    return best_cat


SUBTOPICS: list[tuple[str, str, str]] = [
    ("money_glitch_bug", "刷钱BUG/空气包/货车复制", r"刷钱|空气包|泰龙|money glitch|unlimited money|infinite money|money bag|dupe|复制|刷物资|地铁刷钱|存读档"),
    ("bank_jewelry_heist", "银行金库/珠宝店抢劫", r"抢银行|金库|珠宝店|劫案|bank robber|vault|jewelry|heist|armored truck|运钞车"),
    ("atm_robbery", "拖车/绞盘拉ATM抢劫", r"atm|取款机|提款机"),
    ("legal_money", "合法/守法赚钱路线", r"合法赚钱|守法市民|不犯罪|legal ways|no crime|normal life|hunting|fishing|treasure diving"),
    ("money_freeze_limit", "第3/4章资金冻结与银行限额避坑", r"第三章.*刷钱|第四章.*冻结|freezes your money|银行限额|银卡限额|马蒂亚|mattia|family savings"),
    ("multi_endings", "多结局分支与真结局解锁(5→16结局)", r"结局|ending|endings|浪人|光明分支|rocco|true ending|best ending"),
    ("chapter_missables", "章节防错过清单(第1-3章绝版项)", r"错过就|结束前|必做的|missable|don't finish chapter|before finishing chapter|chapter \d+.*must"),
    ("full_walkthrough", "全流程实况/电影式通关合集", r"全流程|流程攻略|流程解说|故事流程|walkthrough|full game|通关解说"),
    ("stronghold_loot_safe", "据点搜刮/保险箱密码与潜行路线", r"保险箱|密码|据点|潜行|key valuables|safe code|brook.?s? boatworks|kingpin bowling|la cascara|farm fix"),
    ("hidden_quests_npcs", "隐藏任务/陌生人与怪胎/随机事件", r"隐藏任务|陌生人和怪胎|随机事件|冷战任务|兽装男|福瑞|secret mission|strangers.*freaks|random event|serial killer|扶老奶奶"),
    ("easter_eggs_monsters", "彩蛋/神秘生物/外星人与罪恶都市致敬", r"彩蛋|外星人|大脚怪|怪物|觉醒|次元壁|罪恶都市|easter egg|alien|bigfoot|sasquatch|monster|red hulk|pentagram|ghost ship|ufo|mr\.? mangrove"),
    ("stat_boost_meditation", "永久属性加成与冥想点/锻炼机制", r"永久属性|冥想|专注值|体力|permanent stat|meditation|stat boost|health|stamina"),
    ("gold_secret_weapons", "传说/金色与隐藏免费武器", r"金枪|黄金\s*ak|金色武器|独特.*武器|隐藏武器|毕业武器|secret.*weapon|gold weapon|legendary weapon|free weapon|sniper|smg|revolver|shotgun"),
    ("rare_free_cars", "稀有/无追踪器豪车与彩蛋载具", r"稀有车|隐藏车|隐藏载具|金色.*载具|超跑|免费.*车|古罗帝|猎豹|卡马乔|rarest.*car|rare car|secret car|unique car|tracker-free|no-tracker|fast & furious|paul walker|emerus|toros|penumbra"),
    ("car_mod_shops", "载具改装店(14家)与车辆细节系统", r"改装|mod shop|customization|tuning|车细节|车系统|handling|turn signal"),
    ("beginner_tips_controls", "新手开荒技巧与隐藏按键机制", r"新手|开荒|实用技巧|隐藏技巧|隐藏按键|游戏没教|没有.*告诉你|tips|tricks|beginner|mistakes|hidden mechanics|secret controls|wish i knew"),
    ("settings_framegen", "画质/操作设置与30帧补帧教程", r"补帧|小黄鸭|画面.*设置|画质.*设置|设置.*优化|卡顿|模糊|崩溃|闪退|best settings|settings guide|controller settings|graphics settings|fix these settings|performance mode|frame gen"),
    ("collectibles_platinum", "全收集(收藏卡/火烈鸟)与白金靶场", r"全收集|白金|奖杯|成就|100%|收藏卡|火烈鸟|靶场|保龄球|无人机|collectible|trophy|achievement|platinum|ten pin"),
    ("wanted_6star_police", "1-6星通缉系统/警察AI与消星挑战", r"6星|六星|五星|5星|通缉|消星|警察|警追|堵桥|6.?star|5.?star|wanted level|police|tank.*chase|cops"),
    ("physics_myths_details", "开放世界流言实测与物理/前作对比", r"流言|物理|实测|对比|细节|myth|testing everything|insane details|physics|vs gta|never notice|underwater cave"),
]


def extract_subtopics(v: dict[str, Any]) -> list[str]:
    text = (
        (v.get("title") or "")
        + " "
        + (v.get("description") or "")[:500]
        + " "
        + " ".join(c.get("label", "") for c in (v.get("chapters") or [])[:15])
    ).lower()
    matched = []
    for code, _label, pattern in SUBTOPICS:
        if re.search(pattern, text):
            matched.append(code)
    return matched


def detect_yt_to_bili_localization(v: dict[str, Any]) -> bool:
    if v["platform"] != "bilibili":
        return False
    desc = (v.get("description") or "").lower()
    title = (v.get("title") or "").lower()
    cmts = " ".join(c.get("text", "") for c in (v.get("top_comments") or [])).lower()
    if re.search(r"原作者|原标题|原视频|搬运|熟肉|中文字幕|作者：|ign中国|youtube\.com|youtu\.be", desc + " " + title):
        return True
    if re.search(r"ai配音|ai偷视频|搬运|抄的|复制的别人的", cmts):
        return True
    return False


def analyze() -> None:
    bili_raw = json.load(open(DATA_DIR / "bilibili_gameplay_enriched.json", encoding="utf-8"))
    yt_raw = json.load(open(DATA_DIR / "youtube_gameplay_enriched.json", encoding="utf-8"))

    all_clean: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []

    for src in (bili_raw, yt_raw):
        for v in src:
            rec = dict(v)
            rec["duration_sec"] = (
                parse_bili_duration(rec.get("duration_str", ""), rec.get("duration_sec"))
                if rec["platform"] == "bilibili"
                else int(rec.get("duration_sec") or 0)
            )
            pub_ts = int(rec.get("pubdate") or 0)
            rec["date_cn"] = datetime.fromtimestamp(pub_ts, tz=CN_TZ).strftime("%Y-%m-%d") if pub_ts else ""
            rec["fav_rate_pct"] = round(rec.get("favorites", 0) / rec["views"] * 100, 3) if rec.get("views") and rec["platform"] == "bilibili" else None
            rec["like_rate_pct"] = round(rec.get("likes", 0) / rec["views"] * 100, 3) if rec.get("views") else 0.0
            rec["comment_rate_pct"] = round(rec.get("comments", 0) / rec["views"] * 100, 3) if rec.get("views") else 0.0

            noise_reason = is_non_gameplay_noise(rec)
            if noise_reason:
                rec["excluded_reason"] = noise_reason
                excluded.append(rec)
                continue

            rec["primary_category"] = classify_primary(rec)
            rec["primary_category_cn"] = CAT_LABELS[rec["primary_category"]]
            rec["subtopics"] = extract_subtopics(rec)
            rec["is_localized_from_yt"] = detect_yt_to_bili_localization(rec)
            all_clean.append(rec)

    bili = [v for v in all_clean if v["platform"] == "bilibili"]
    yt = [v for v in all_clean if v["platform"] == "youtube"]

    def summarize_platform(videos: list[dict[str, Any]], plat: str) -> dict[str, Any]:
        total_n = len(videos)
        total_views = sum(v["views"] for v in videos)
        cat_stats = {}
        for cat, label in CAT_LABELS.items():
            sub = [v for v in videos if v["primary_category"] == cat]
            views_arr = [v["views"] for v in sub]
            durs = [v["duration_sec"] for v in sub if v["duration_sec"] > 0]
            stat: dict[str, Any] = {
                "label": label,
                "count": len(sub),
                "count_pct": round(len(sub) / total_n * 100, 2) if total_n else 0,
                "total_views": sum(views_arr),
                "views_pct": round(sum(views_arr) / total_views * 100, 2) if total_views else 0,
                "median_views": int(np.median(views_arr)) if views_arr else 0,
                "mean_views": int(np.mean(views_arr)) if views_arr else 0,
                "median_duration_min": round(float(np.median(durs)) / 60, 1) if durs else 0,
                "median_like_rate_pct": round(float(np.median([v["like_rate_pct"] for v in sub if v["views"] >= 1000])), 2)
                if any(v["views"] >= 1000 for v in sub)
                else 0,
                "top3": [
                    {
                        "video_id": x["video_id"],
                        "title": x["title"],
                        "author": x["author"],
                        "views": x["views"],
                        "favorites": x.get("favorites", 0),
                        "likes": x.get("likes", 0),
                        "url": x["url"],
                    }
                    for x in sorted(sub, key=lambda x: x["views"], reverse=True)[:5]
                ],
            }
            if plat == "bilibili":
                fav_rates = [v["fav_rate_pct"] for v in sub if v["views"] >= 2000 and v["fav_rate_pct"] is not None]
                total_fav = sum(v.get("favorites", 0) for v in sub)
                stat["total_favorites"] = total_fav
                stat["weighted_fav_rate_pct"] = round(total_fav / sum(views_arr) * 100, 2) if sum(views_arr) else 0
                stat["median_fav_rate_pct"] = round(float(np.median(fav_rates)), 2) if fav_rates else 0
            else:
                total_likes = sum(v.get("likes", 0) for v in sub)
                stat["total_likes"] = total_likes
                stat["weighted_like_rate_pct"] = round(total_likes / sum(views_arr) * 100, 2) if sum(views_arr) else 0
            cat_stats[cat] = stat

        # Subtopic ranking
        subtopic_stats = []
        for code, label, _ in SUBTOPICS:
            sub = [v for v in videos if code in v["subtopics"]]
            if not sub:
                continue
            v_sum = sum(v["views"] for v in sub)
            entry: dict[str, Any] = {
                "code": code,
                "label": label,
                "count": len(sub),
                "count_pct": round(len(sub) / total_n * 100, 2),
                "total_views": v_sum,
                "median_views": int(np.median([v["views"] for v in sub])),
            }
            if plat == "bilibili":
                fr = [v["fav_rate_pct"] for v in sub if v["views"] >= 2000 and v["fav_rate_pct"] is not None]
                entry["median_fav_rate_pct"] = round(float(np.median(fr)), 2) if fr else 0
            else:
                lr = [v["like_rate_pct"] for v in sub if v["views"] >= 2000]
                entry["median_like_rate_pct"] = round(float(np.median(lr)), 2) if lr else 0
            subtopic_stats.append(entry)
        subtopic_stats.sort(key=lambda x: x["count"], reverse=True)

        # Daily evolution (Nov 18 - Nov 30)
        daily: dict[str, dict[str, int]] = defaultdict(lambda: Counter())
        for v in videos:
            d = v["date_cn"]
            if "2026-11-18" <= d <= "2026-11-30":
                daily[d][v["primary_category"]] += 1
        daily_out = {d: dict(daily[d]) for d in sorted(daily.keys())}

        # Top creators
        by_author: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for v in videos:
            if v.get("author"):
                by_author[v["author"]].append(v)
        creators = []
        for author, vids in by_author.items():
            v_sum = sum(x["views"] for x in vids)
            main_cat = Counter(x["primary_category"] for x in vids).most_common(1)[0][0]
            c_entry = {
                "author": author,
                "video_count": len(vids),
                "total_views": v_sum,
                "median_views": int(np.median([x["views"] for x in vids])),
                "main_category": CAT_LABELS[main_cat],
            }
            if plat == "bilibili":
                c_entry["total_favorites"] = sum(x.get("favorites", 0) for x in vids)
                c_entry["fav_rate_pct"] = round(c_entry["total_favorites"] / v_sum * 100, 2) if v_sum else 0
            else:
                c_entry["total_likes"] = sum(x.get("likes", 0) for x in vids)
                c_entry["like_rate_pct"] = round(c_entry["total_likes"] / v_sum * 100, 2) if v_sum else 0
            creators.append(c_entry)
        top_by_count = sorted(creators, key=lambda x: (x["video_count"], x["total_views"]), reverse=True)[:15]
        top_by_views = sorted(creators, key=lambda x: x["total_views"], reverse=True)[:15]

        # Duration buckets
        buckets = [
            ("<3分钟(短视频)", 0, 180),
            ("3-10分钟(精简攻略)", 180, 600),
            ("10-25分钟(深度解析)", 600, 1500),
            ("25-60分钟(长指南/实况)", 1500, 3600),
            ("60分钟+(超长合集)", 3600, 10**9),
        ]
        dur_stats = []
        for bname, lo, hi in buckets:
            sub = [v for v in videos if lo <= v["duration_sec"] < hi and v["duration_sec"] > 0]
            if not sub:
                continue
            row = {
                "bucket": bname,
                "count": len(sub),
                "count_pct": round(len(sub) / total_n * 100, 1),
                "median_views": int(np.median([v["views"] for v in sub])),
                "total_views": sum(v["views"] for v in sub),
            }
            if plat == "bilibili":
                fr = [v["fav_rate_pct"] for v in sub if v["views"] >= 2000 and v["fav_rate_pct"] is not None]
                row["median_fav_rate_pct"] = round(float(np.median(fr)), 2) if fr else 0
            else:
                lr = [v["like_rate_pct"] for v in sub if v["views"] >= 2000]
                row["median_like_rate_pct"] = round(float(np.median(lr)), 2) if lr else 0
            dur_stats.append(row)

        return {
            "total_videos": total_n,
            "total_views": total_views,
            "median_views": int(np.median([v["views"] for v in videos])) if videos else 0,
            "mean_views": int(np.mean([v["views"] for v in videos])) if videos else 0,
            "unique_creators": len(by_author),
            "localized_from_yt_count": sum(1 for v in videos if v.get("is_localized_from_yt")) if plat == "bilibili" else 0,
            "categories": cat_stats,
            "subtopics": subtopic_stats,
            "daily_evolution": daily_out,
            "top_creators_by_count": top_by_count,
            "top_creators_by_views": top_by_views,
            "duration_buckets": dur_stats,
        }

    summary = {
        "generated_at": datetime.now(tz=CN_TZ).isoformat(),
        "raw_postlaunch_counts": {"bilibili": len(bili_raw), "youtube": len(yt_raw)},
        "excluded_counts": {
            "total": len(excluded),
            "bilibili": sum(1 for x in excluded if x["platform"] == "bilibili"),
            "youtube": sum(1 for x in excluded if x["platform"] == "youtube"),
            "by_reason": dict(Counter(x["excluded_reason"] for x in excluded)),
        },
        "bilibili": summarize_platform(bili, "bilibili"),
        "youtube": summarize_platform(yt, "youtube"),
    }

    (DATA_DIR / "gameplay_classified.json").write_text(
        json.dumps(all_clean, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (DATA_DIR / "gameplay_excluded.json").write_text(
        json.dumps(excluded, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (DATA_DIR / "gameplay_analysis_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Print clear audit summary
    print(f"=== CLEANED GAMEPLAY CORPUS ===")
    print(f"Bilibili: {len(bili)} gameplay videos (excluded {summary['excluded_counts']['bilibili']}) | Total views: {summary['bilibili']['total_views']:,} | Unique UP主: {summary['bilibili']['unique_creators']}")
    print(f"YouTube:  {len(yt)} gameplay videos (excluded {summary['excluded_counts']['youtube']}) | Total views: {summary['youtube']['total_views']:,} | Unique Channels: {summary['youtube']['unique_creators']}")
    print(f"Excluded breakdown: {summary['excluded_counts']['by_reason']}")
    print(f"Bilibili localized/translated from YT detected: {summary['bilibili']['localized_from_yt_count']}")

    print("\n=== CATEGORY DISTRIBUTION (BILIBILI vs YOUTUBE) ===")
    print(f"{'Category':<28} | {'Bili N (%)':<14} | {'Bili Views%':<11} | {'Bili Fav%':<9} | {'YT N (%)':<14} | {'YT Views%':<11} | {'YT Like%':<8}")
    print("-" * 112)
    for cat, label in CAT_LABELS.items():
        bc = summary["bilibili"]["categories"][cat]
        yc = summary["youtube"]["categories"][cat]
        print(
            f"{label:<22} | {bc['count']:3d} ({bc['count_pct']:5.1f}%)  | {bc['views_pct']:6.1f}%     | "
            f"{bc['median_fav_rate_pct']:5.2f}%    | {yc['count']:3d} ({yc['count_pct']:5.1f}%)  | "
            f"{yc['views_pct']:6.1f}%     | {yc['median_like_rate_pct']:5.2f}%"
        )

    print("\n=== TOP 15 SUBTOPICS (BILIBILI) ===")
    for s in summary["bilibili"]["subtopics"][:15]:
        print(f"  {s['label']:<26} | n={s['count']:3d} ({s['count_pct']:4.1f}%) | views={s['total_views']:>10,} | med_fav={s['median_fav_rate_pct']:4.2f}%")

    print("\n=== TOP 15 SUBTOPICS (YOUTUBE) ===")
    for s in summary["youtube"]["subtopics"][:15]:
        print(f"  {s['label']:<26} | n={s['count']:3d} ({s['count_pct']:4.1f}%) | views={s['total_views']:>10,} | med_like={s['median_like_rate_pct']:4.2f}%")

    print("\n=== EXCLUDED SAMPLE (TOP 10 BY VIEWS) ===")
    for x in sorted(excluded, key=lambda r: r["views"], reverse=True)[:10]:
        print(f"  [{x['platform']:8s}] ({x['excluded_reason']}) {x['views']:>9,}v | {x['title']}")


if __name__ == "__main__":
    analyze()

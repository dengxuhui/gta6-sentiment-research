"""Multi-dimensional bilingual tagging for GTA 6 comments.

Tags each cleaned comment with:
  - sentiment: positive | negative | mixed | neutral (with score)
  - topics: list of 0..7 controversy topic labels
  - player_identity: hands_on_player | cloud_viewer | pc_waiter | unspecified
  - author_activity_tier: one_off (1) | active (2-4) | heavy_debater (5+ or 3+ videos)
  - bili_level_tier (Bilibili only): lv0_3 | lv4_5 | lv6

Outputs:
  - data/processed/comments_tagged.jsonl
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
IN_CLEAN = ROOT / "data" / "processed" / "comments_clean.jsonl"
OUT_TAGGED = ROOT / "data" / "processed" / "comments_tagged.jsonl"

# --- Sentiment Lexicons (Bilingual, GTA 6 domain-calibrated) ---
# Note: Intentionally exclude bare "满分"/"10/10"/"GOTY"/"insane" because they are
# heavily used when criticizing media scores (e.g. "10/10 from a journalist is a red flag").
POS_CN = [
    "神作", "工业奇迹", "断层领先", "真香", "好玩", "爽玩", "震撼", "艺术品",
    "封神", "天花板", "值回票价", "细节拉满", "细节恐怖", "太顶",
    "绝了", "沉浸", "惊艳", "良心", "满意", "太爽", "牛逼", "牛批", "牛b",
    "无敌", "吹爆", "爱了", "喜欢", "值得", "太强", "顶配",
    "史诗", "传奇", "极品", "享受", "过瘾", "上头", "好听",
    "厉害", "佩服", "牛啊", "很棒", "不错", "很爽", "超神", "起飞", "完美",
    "实至名归", "年度最佳游戏", "确实好玩", "太好玩", "真好玩",
]
NEG_CN = [
    "失望", "无聊", "枯燥", "催眠", "垃圾", "烂作", "拉胯", "拉了", "破防",
    "恶心", "劝退", "龟男", "舔狗", "男友模拟器", "打工模拟器", "女拳", "私货", "觉醒",
    "zzzq", "政治正确", "卡顿", "掉帧", "糊成", "太糊", "晕3d", "走路模拟器",
    "播片", "吹过头", "德不配位", "过誉", "一坨", "难评", "差评", "捂嘴",
    "塞钱", "收钱", "野榜", "虚高", "不行", "太差", "无语", "退钱", "后悔",
    "答辩", "大便", "拉稀", "翻车", "崩了", "辣鸡", "抽象", "折磨", "坐牢",
    "不好玩", "没意思", "讨厌", "反感", "烦人", "弱智", "降智", "离谱",
    "傲慢", "教玩家做事", "教我做事", "难受", "想吐", "太慢", "拖沓",
    "不对劲", "生理性不适", "搬桌子", "刷墙", "修楼梯", "美末2", "最后生还者2",
    "拉完了", "太烂", "烂尾", "屎", "臭", "蠢", "逆天", "受不了",
]

POS_EN_RE = re.compile(
    r"\b("
    r"masterpiece|worth the wait|worth every penny|"
    r"love this|loving it|loved it|love the game|loving the game|best game|"
    r"mind[- ]?blow\w*|stunning|breathtaking|gorgeous|immersive|immersion|addicted|"
    r"having a blast|so good|really good|pretty good|fantastic|brilliant|legendary|"
    r"rockstar delivered|absolute cinema|blown away|awesome|great game|"
    r"generational|enjoying|enjoyed|fun as hell|so fun|super fun|really fun|"
    r"exceeded expectations|lives up to the hype|lived up to the hype|"
    r"incredible game|amazing game|phenomenal game|peak gaming|so much fun"
    r")\b",
    re.I,
)
NEG_EN_RE = re.compile(
    r"\b("
    r"disappoint\w*|boring|bored|overrated|overhyped|trash|garbage|slop|woke|dei|"
    r"mid|awful|terrible|unplayable|choppy|laggy|blurry|tedious|chore|"
    r"walking simulator|paid review|shill\w*|bribed|fake score|not worth|"
    r"waste of|refund\w*|hated it|hate this|sucks?|pathetic|cringe|agenda|"
    r"propaganda|downgrade|step back|worse than|ruined|flop|scam|mediocre|"
    r"snooze\w*|unfun|clunky|outdated|restrictive|linear|annoying|insufferable|"
    r"doesn't live up|didn't live up|fail\w*|disaster|horrible|worst|"
    r"red flag\w*|piece of shit|bullshit|dogshit|horseshit|bait and switch|slop"
    r")\b",
    re.I,
)
NEGATION_CN_RE = re.compile(r"(不|没|别|非|并非|不算|谈不上|不是|没有)(好玩|值得|喜欢|惊艳|神作|失望|无聊|垃圾|差|烂)")
CONTRAST_RE = re.compile(r"(但是|不过|可惜|唯一缺点|美中不足|虽然|尽管|\bbut\b|\bhowever\b|\bexcept\b|\bonly complaint\b|\balthough\b)", re.I)

# --- 7 Core Controversy Topics ---
TOPIC_PATTERNS: dict[str, re.Pattern[str]] = {
    "open_world_craft": re.compile(
        r"(画面|画质|细节|物理|光影|光追|反光|npc|生态|电台|音乐|歌曲|林子祥|地图|罪恶都市|海滩|工业|艺术品|沉浸|真实|拟真|"
        r"\bgraphics?\b|\bdetail\w*|\bphysics\b|\bopen world\b|\bnpc\w*|\bradio\b|\bmusic\b|\bsoundtrack\b|\blighting\b|\bvice city\b|\brealism\b|\bvisual\w*|\bworld\b|\bimmers\w*)",
        re.I,
    ),
    "tech_perf_30fps": re.compile(
        r"(30帧|60帧|帧率|帧数|锁30|优化|卡顿|掉帧|分辨率|模糊|性能模式|画质模式|数毛|ps5\s*pro|ps5|xbox|xsx|xss|fsr|dlss|光追|"
        r"\b30\s*fps\b|\b60\s*fps\b|\bfps\b|\bframe\s*rate\b|\bperformance\b|\boptimi[sz]\w*|\bstutter\w*|\bblurry\b|\bresolution\b|\bdigital foundry\b|\bray\s*trac\w*|\bps5\b|\bxbox\b)",
        re.I,
    ),
    "story_characters_dei": re.compile(
        r"(剧情|故事|结局|剧本|主角|女主|男主|露西娅|杰森|龟男|舔狗|男友模拟器|情侣|大女主|女权|女拳|dei|政治正确|zzzq|觉醒|私货|lgbt|黑人|跨性别|美末2|最后生还者|"
        r"\blucia\b|\bjason\b|\bstory\b|\bending\b|\bwriting\b|\bcharacter\w*|\bprotagonist\w*|\bwoke\b|\bdei\b|\bagenda\b|\bfeminis\w*|\bcouple\b|\brelationship\b|\btlou2\b|\bsweet baby\b|\bpolitical\b)",
        re.I,
    ),
    "gameplay_pacing": re.compile(
        r"(玩法|任务|节奏|慢热|无聊|枯燥|手感|开车|驾驶|枪战|射击|走路模拟器|播片|自由度|线性|大表哥|荒野大镖客|rdr2|gta5|gta4|罪恶都市|圣安地列斯|教我做事|教玩家做事|"
        r"\bgameplay\b|\bmission\w*|\bpacing\b|\bslow\b|\bdriving\b|\bshooting\b|\bcombat\b|\brdr\s*2\b|\bred dead\b|\bgta\s*5\b|\bgta\s*v\b|\bgta\s*4\b|\bgta\s*iv\b|\blinear\b|\brestrictive\b|\bwalking sim\w*|\bmechanics?\b)",
        re.I,
    ),
    "media_vs_player_score": re.compile(
        r"(媒体|评测|评分|m站|metacritic|ign|gamespot|游民|机核|99分|10分|3\.7|5\.4|满分|差评轰炸|刷差评|刷低分|公信力|收钱|塞钱|充值|捂嘴|野榜|虚高|德不配位|"
        r"\breview\w*|\bscore\w*|\brating\w*|\bmetacritic\b|\bign\b|\b99\b|\b10/10\b|\breview\s*bomb\w*|\bcritic\w*|\bjournalist\w*|\bpaid\b|\bshill\w*|\bbiased\b|\buser score\b)",
        re.I,
    ),
    "platform_price_pc": re.compile(
        r"(pc版|上pc|等pc|pc党|电脑版|移植|主机独占|独占|steam|破解|价格|售价|太贵|美元|500|600|700|打折|买不起|租号|显卡|4090|5090|"
        r"\bpc\b|\bpc port\b|\bpc version\b|\bconsole\b|\bexclusive\b|\bsteam\b|\bprice\b|\$\s*[6789]\d|\$\s*100|\bexpensive\b|\bwait for pc\b|\bbuy a ps5\b)",
        re.I,
    ),
    "community_meta_war": re.compile(
        r"(云玩家|云通关|视频通关|没玩过|实机玩家|主播|看直播|孝子|结晶|黑子|串子|反串|带节奏|节奏狗|粉黑|对线|饭圈|二极管|跟风|引战|水军|舆论|口碑|风评|控评|吵架|喷子|"
        r"\bhaven't played\b|\bdidn't play\b|\bnever played\b|\bstreamer\w*|\btwitch\b|\bfanboy\w*|\bhater\w*|\bglaz\w*|\bgrifter\w*|\bdrama\b|\bculture war\b|\btwitter\b|\breview bomb\w*|\btoxic\b|\bbandwagon\b)",
        re.I,
    ),
}

# --- Player Identity ("谁在吵") ---
HANDS_ON_RE = re.compile(
    r"(我玩了|玩了\s*\d+|通关了|刚通关|打通了|买了|首发入|预购了|我用ps5|ps5玩|实机玩|手柄玩|我打到|正在玩|通宵玩|爽玩|玩到第|玩下来|亲自玩|"
    r"\bi[' ]?m playing\b|\bi played\b|\bplayed for\b|\bhours in\b|\bfinished the game\b|\bbeat the game\b|\bi bought\b|\bon my ps5\b|\bon my xbox\b|\bmy playthrough\b|\bcurrently playing\b|\bjust finished\b|\bi own\b)",
    re.I,
)
CLOUD_RE = re.compile(
    r"(我云的|云通关|云完了|看直播|看主播|看视频|视频通关|没玩过|还没玩|没买|准备云|纯云|云一下|"
    r"\bwatching streams?\b|\bwatched a playthrough\b|\bhaven't played\b|\bdidn't play\b|\bwatching on youtube\b|\bwatching twitch\b|\bjust watching\b)",
    re.I,
)
PC_WAITER_RE = re.compile(
    r"(等pc|等电脑版|等steam|pc党|没主机|没有主机|等上pc|不买主机|坐等pc|"
    r"\bwaiting for pc\b|\bwait for pc\b|\bwaiting for the pc\b|\bno console\b|\bdon't own a console\b|\bpc gamer\b|\bpc player\b)",
    re.I,
)


# Multilingual sentiment cues for ES, DE, KO, JA, PT YouTube videos
POS_INTL_RE = re.compile(
    r"(incre[ií]ble|obra maestra|juegazo|espectacular|maravilla|brutal|genial|me encanta|vale la pena|buen[ií]simo|"
    r"krass|meisterwerk|genial|großartig|fantastisch|hammer|liebe es|sehr gut|mega gut|geil|"
    r"갓겜|명작|재밌|재미있|최고|미쳤|대박|감탄|훌륭|만족|추천|인생겜|"
    r"神ゲー|最高|すごい|凄い|面白い|楽しい|素晴らしい|感動|名作|期待以上|"
    r"incr[ií]vel|obra[- ]prima|jog[aã]o|sensacional|absurdo|perfeito|maravilhoso|bom demais|vale muito)",
    re.I,
)
NEG_INTL_RE = re.compile(
    r"(decepci[oó]n|aburrido|basura|sobrevalorado|malo|horrible|estafa|peor|basura woke|progre|30\s*fps|"
    r"entt[aä]usch\w*|langweilig|schlecht|m[uü]ll|[uü]berbewertet|katastrophe|unspielbar|"
    r"노잼|망겜|실망|지루|쓰레기|최악|과대평가|거품|불편|짜증|별로|구림|환불|욕|피씨|pc충|"
    r"クソゲー|つまらない|退屈|がっかり|失望|ひどい|酷い|ポリコレ|微妙|ゴミ|最悪|期待外れ|"
    r"decep[cç][aã]o|chato|lixo|horr[ií]vel|p[eé]ssimo|superestimado|fraco|flop|dinheiro jogado)",
    re.I,
)

def classify_sentiment(text: str, platform: str, region_lang: str = "en") -> tuple[str, int]:
    low = text.lower()
    pos = 0
    neg = 0

    if platform == "bilibili":
        for w in POS_CN:
            if w in low:
                pos += 1
        for w in NEG_CN:
            if w in low:
                neg += 1
        if re.search(r"\b(goat)\b", low):
            pos += 1
        if re.search(r"\b(dei|woke)\b", low):
            neg += 1
        for m in NEGATION_CN_RE.finditer(low):
            word = m.group(2)
            if word in ("好玩", "值得", "喜欢", "惊艳", "神作"):
                pos = max(0, pos - 1)
                neg += 1
            elif word in ("失望", "无聊", "垃圾", "差", "烂"):
                neg = max(0, neg - 1)
                pos += 1
    else:
        pos += len(POS_EN_RE.findall(low))
        neg += len(NEG_EN_RE.findall(low))
        if region_lang != "en":
            pos += len(POS_INTL_RE.findall(low))
            neg += len(NEG_INTL_RE.findall(low))

    if pos == 0 and neg == 0:
        return "neutral", 0
    if pos > 0 and neg > 0:
        if CONTRAST_RE.search(text) or abs(pos - neg) <= 1:
            return "mixed", pos - neg
        return ("positive" if pos > neg else "negative"), pos - neg
    return ("positive" if pos > 0 else "negative"), pos - neg


def classify_topics(text: str) -> list[str]:
    return [name for name, pat in TOPIC_PATTERNS.items() if pat.search(text)]


def classify_identity(text: str) -> str:
    # Priority: explicit hands-on > explicit pc_waiter > explicit cloud_viewer
    if HANDS_ON_RE.search(text):
        return "hands_on_player"
    if PC_WAITER_RE.search(text):
        return "pc_waiter"
    if CLOUD_RE.search(text):
        return "cloud_viewer"
    return "unspecified"


def bili_level_tier(lvl: int | None) -> str | None:
    if lvl is None:
        return None
    if lvl <= 3:
        return "lv0_3"
    if lvl <= 5:
        return "lv4_5"
    return "lv6"


def main() -> None:
    rows = [json.loads(line) for line in IN_CLEAN.read_text(encoding="utf-8").splitlines() if line.strip()]

    # First pass: compute author comment counts & distinct video counts ("谁在吵" activity profile)
    author_cmt_cnt: Counter[str] = Counter()
    author_videos: defaultdict[str, set[str]] = defaultdict(set)
    for r in rows:
        ah = r["author_hash"]
        if not ah.endswith("_anon"):
            author_cmt_cnt[ah] += 1
            author_videos[ah].add(r["video_id"])

    sent_cnt: Counter[str] = Counter()
    id_cnt: Counter[str] = Counter()
    topic_cnt: Counter[str] = Counter()

    with OUT_TAGGED.open("w", encoding="utf-8") as f:
        for r in rows:
            sentiment, score = classify_sentiment(r["text"], r["platform"], r.get("region_lang", "en"))
            topics = classify_topics(r["text"])
            identity = classify_identity(r["text"])

            ah = r["author_hash"]
            acnt = author_cmt_cnt.get(ah, 1)
            avids = len(author_videos.get(ah, {r["video_id"]}))
            if acnt >= 5 or avids >= 3:
                act_tier = "heavy_debater"
            elif acnt >= 2 or avids >= 2:
                act_tier = "active"
            else:
                act_tier = "one_off"

            r["sentiment"] = sentiment
            r["sentiment_score"] = score
            r["topics"] = topics
            r["player_identity"] = identity
            r["author_comment_count"] = acnt
            r["author_video_count"] = avids
            r["author_activity_tier"] = act_tier
            r["bili_level_tier"] = bili_level_tier(r.get("author_level"))

            sent_cnt[sentiment] += 1
            id_cnt[identity] += 1
            for t in topics:
                topic_cnt[t] += 1

            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Tagged {len(rows):,} comments -> {OUT_TAGGED}")
    print("Sentiment:", dict(sent_cnt))
    print("Identity :", dict(id_cnt))
    print("Topics   :", dict(topic_cnt.most_common()))


if __name__ == "__main__":
    main()

"""Bilingual word frequency & positive-vs-negative distinctive keyword analysis.

Uses jieba (with custom GTA 6 domain dictionary) for Bilibili Chinese comments
and clean tokenizing for YouTube English comments. Computes:
  1. Overall Top 30 high-frequency content words (Bilibili CN & YouTube EN)
  2. Positive vs Negative distinctive keywords (lift / share difference)
  3. Two 300-DPI charts:
     - charts/11_word_frequency_top25.png
     - charts/12_pos_vs_neg_keywords.png

Outputs:
  - data/processed/word_frequency.json
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import jieba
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
OUT_JSON = ROOT / "data" / "processed" / "word_frequency.json"
CHART_DIR = ROOT / "charts"
CHART_DIR.mkdir(parents=True, exist_ok=True)

# Register GTA 6 domain terms in jieba so they aren't split apart
DOMAIN_TERMS_CN = [
    "GTA6", "GTA5", "GTA4", "RDR2", "PS5", "PS5Pro", "PC版", "M站", "IGN", "DEI",
    "30帧", "60帧", "锁30帧", "露西娅", "露西亚", "杰森", "龟男", "大表哥2", "大表哥",
    "荒野大镖客", "美末2", "最后生还者2", "赛博朋克", "黑神话", "博德之门3", "野炊",
    "男友模拟器", "打工模拟器", "走路模拟器", "云玩家", "实机玩家", "差评轰炸",
    "政治正确", "工业奇迹", "开放世界", "自由度", "林子祥", "大葱哥", "搬桌子",
    "罪恶都市", "圣安地列斯", "九十九分", "99分", "3.7分", "5.4分", "R星", "r星",
    "女拳", "女权", "大女主", "双主角", "光追", "掉帧", "通关", "预购", "发售",
]
for term in DOMAIN_TERMS_CN:
    jieba.add_word(term, freq=50000)

BILI_EMOJI_RE = re.compile(r"\[[^\]]{1,20}\]")
EN_WORD_RE = re.compile(r"[a-z0-9][a-z0-9'_-]{1,24}")

# Normalize variant spellings to canonical display forms
CN_ALIAS = {
    "露西亚": "露西娅",
    "r星": "R星",
    "gta6": "GTA6",
    "gta5": "GTA5",
    "gta4": "GTA4",
    "ps5": "PS5",
    "pc": "PC版",
    "pc版": "PC版",
    "dei": "DEI",
    "ign": "IGN",
    "m站": "M站",
    "rdr2": "大表哥2",
    "大表哥": "大表哥2",
    "荒野大镖客": "大表哥2",
    "女拳": "女权/女拳",
    "女权": "女权/女拳",
}

CN_STOPWORDS = {
    "的", "了", "是", "我", "你", "他", "她", "它", "们", "在", "有", "就", "不", "都",
    "也", "这", "那", "和", "与", "或", "但", "但是", "不过", "还是", "就是", "一个",
    "这个", "那个", "什么", "怎么", "为什么", "因为", "所以", "如果", "虽然", "觉得",
    "感觉", "真的", "其实", "现在", "已经", "可以", "没有", "不是", "还是", "自己",
    "一样", "时候", "东西", "地方", "知道", "看到", "出来", "起来", "下去", "一下",
    "一点", "一直", "肯定", "应该", "可能", "根本", "完全", "直接", "本来", "大家",
    "别人", "他们", "我们", "你们", "这么", "那么", "这种", "那种", "这些", "那些",
    "非常", "特别", "比较", "还是", "还有", "只是", "只有", "只要", "为了", "关于",
    "而且", "或者", "然后", "之后", "之前", "以后", "以前", "开始", "最后", "问题",
    "游戏", "GTA6", "gta", "玩", "说", "看", "做", "去", "来", "要", "会", "能", "想",
    "打", "给", "把", "被", "让", "对", "跟", "比", "从", "到", "上", "下", "里", "中",
    "人", "吧", "啊", "呢", "吗", "嘛", "呀", "哦", "哈", "哈哈", "哈哈哈", "确实",
    "有点", "太", "很", "更", "最", "挺", "好", "大", "小", "多", "少", "高", "低",
    "真", "纯", "算", "像", "才", "再", "又", "还", "都", "总", "光", "别", "没",
    "不会", "不能", "不想", "不是", "不要", "不好", "没啥", "没用", "东西", "视频",
    "评论", "up", "UP", "一个", "一款", "一部", "这种", "反正", "甚至", "居然", "竟然",
    "简直", "好像", "似乎", "大概", "差不多", "基本上", "至少", "起码", "毕竟", "当然",
    "但是", "然而", "所以", "因此", "于是", "同时", "另外", "此外", "总之", "其实",
    "的话", "来说", "而言", "方面", "部分", "内容", "体验", "效果", "表现", "水平",
    "玩家", "大家", "很多人", "有人", "很多", "不少", "各种", "所有", "一切", "任何",
    "自己", "别人", "人家", "个人", "小时", "分钟", "今天", "昨天", "明天", "今年",
    "明年", "以前", "一代", "前作", "系列", "作品", "里面", "上面",
    "只能", "这样", "那样", "所以", "结果", "一直", "还是", "或者", "其实", "就是",
    "感觉", "觉得", "应该", "可能", "以为", "发现", "出来", "起来", "下去", "回去",
    "过去", "过来", "时候", "东西", "地方", "事情", "情况", "原因", "意思", "样子",
}

EN_STOPWORDS = {
    "the", "be", "to", "of", "and", "a", "in", "that", "have", "i", "it", "for", "not",
    "on", "with", "he", "as", "you", "do", "at", "this", "but", "his", "by", "from",
    "they", "we", "say", "her", "she", "or", "an", "will", "my", "one", "all", "would",
    "there", "their", "what", "so", "up", "out", "if", "about", "who", "get", "which",
    "go", "me", "when", "make", "can", "like", "time", "no", "just", "him", "know",
    "take", "people", "into", "year", "your", "good", "some", "could", "them", "see",
    "other", "than", "then", "now", "look", "only", "come", "its", "over", "think",
    "also", "back", "after", "use", "two", "how", "our", "work", "first", "well", "way",
    "even", "new", "want", "because", "any", "these", "give", "day", "most", "us", "is",
    "are", "was", "were", "been", "being", "has", "had", "does", "did", "don't", "it's",
    "i'm", "that's", "you're", "they're", "can't", "won't", "didn't", "doesn't", "isn't",
    "aren't", "wasn't", "weren't", "haven't", "hasn't", "i've", "you've", "we've", "i'd",
    "i'll", "there's", "what's", "let's", "really", "very", "much", "more", "still",
    "too", "here", "where", "why", "every", "never", "always", "same", "before", "while",
    "actually", "literally", "pretty", "thing", "things", "something", "nothing", "everything",
    "someone", "everyone", "anyone", "man", "bro", "lol", "lmao", "yeah", "yes", "nah",
    "game", "games", "gta", "gta6", "vi", "play", "playing", "played", "player", "players",
    "video", "review", "reviews", "going", "got", "get", "getting", "make", "made",
    "feel", "feels", "felt", "look", "looks", "looking", "think", "thought", "said",
    "saying", "watch", "watching", "watched", "want", "wanted", "need", "needed",
    "years", "hours", "days", "ever", "since", "through", "between", "under", "again",
    "around", "down", "off", "right", "left", "long", "big", "little", "old", "best",
    "better", "bad", "great", "good", "well", "many", "few", "lot", "lots", "kind",
    "part", "point", "fact", "case", "stuff", "shit", "fuck", "fucking", "ass", "hell",
    "damn", "crap", "guys", "dude", "people", "person", "world", "10", "100", "2026",
    "6", "5", "4", "3", "2", "1", "0", "30", "60", "99", "im", "dont", "cant", "didnt",
    "doesnt", "isnt", "wasnt", "thats", "youre", "theyre", "ive", "ill", "hes", "shes",
    "theres", "whats", "wont", "wouldnt", "couldnt", "shouldnt", "aint", "gonna", "wanna",
    "gotta", "kinda", "sorta", "tho", "though", "probably", "definitely", "honestly",
    "basically", "literally", "totally", "completely", "already", "enough", "almost",
    "maybe", "perhaps", "either", "neither", "both", "each", "own", "such", "whole",
    "entire", "full", "real", "true", "sure", "mean", "means", "meant", "tell", "told",
    "talk", "talking", "keep", "kept", "put", "try", "trying", "tried", "start", "started",
    "end", "seem", "seems", "seemed", "call", "called", "come", "came", "take", "took",
    "give", "gave", "find", "found", "show", "shown", "hear", "heard", "believe",
    "understand", "remember", "wait", "waiting", "waited", "buy", "bought", "spend",
    "spent", "release", "released", "launch", "launched", "coming", "next", "last",
    "should", "don", "those", "far", "didn", "doesn", "isn", "wasn", "aren", "won",
    "wouldn", "couldn", "shouldn", "ve", "re", "ll", "having", "doing", "being",
    "literally", "actually", "honestly", "basically", "simply", "literally", "pretty",
    "doesn", "hadn", "hasn", "haven", "must", "might", "else", "anything", "nothing",
}

# Pure sentiment seed words excluded from Chart 12 so distinctive keywords reveal
# concrete *topics, entities, and nouns* rather than circular sentiment adjectives.
SENTIMENT_SEEDS_CN = {
    "神作", "真香", "好玩", "爽玩", "震撼", "艺术品", "封神", "天花板", "太顶", "绝了",
    "沉浸", "惊艳", "良心", "满意", "太爽", "牛逼", "牛批", "无敌", "吹爆", "爱了",
    "喜欢", "值得", "太强", "顶配", "史诗", "传奇", "极品", "享受", "过瘾", "上头",
    "好听", "厉害", "佩服", "牛啊", "很棒", "不错", "很爽", "超神", "起飞", "完美",
    "挺好玩", "真好玩", "确实好玩", "实至名归",
    "失望", "无聊", "枯燥", "催眠", "垃圾", "烂作", "拉胯", "拉了", "破防", "恶心",
    "劝退", "卡顿", "掉帧", "糊成", "太糊", "吹过头", "过誉", "一坨", "难评", "差评",
    "不行", "太差", "无语", "退钱", "后悔", "答辩", "大便", "拉稀", "翻车", "崩了",
    "辣鸡", "抽象", "折磨", "坐牢", "不好玩", "没意思", "讨厌", "反感", "烦人", "弱智",
    "降智", "离谱", "傲慢", "难受", "想吐", "太慢", "拖沓", "不对劲", "太烂", "烂尾",
    "受不了", "拉完了", "逆天", "很差", "不好", "挺差",
}
SENTIMENT_SEEDS_EN = {
    "masterpiece", "awesome", "amazing", "incredible", "phenomenal", "stunning",
    "breathtaking", "gorgeous", "immersive", "immersion", "addicted", "fantastic",
    "brilliant", "legendary", "generational", "enjoying", "enjoyed", "loving", "loved",
    "love", "fun", "great", "peak", "unreal", "blown", "worth", "delivered", "cinema",
    "disappointing", "disappointed", "disappointment", "boring", "bored", "overrated",
    "overhyped", "trash", "garbage", "slop", "mid", "awful", "terrible", "unplayable",
    "choppy", "laggy", "blurry", "tedious", "chore", "shill", "shills", "bribed",
    "waste", "refund", "refunded", "hated", "hate", "sucks", "suck", "pathetic", "cringe",
    "downgrade", "worse", "ruined", "flop", "scam", "mediocre", "clunky", "outdated",
    "restrictive", "annoying", "insufferable", "fail", "failed", "failure", "disaster",
    "horrible", "worst", "bullshit", "dogshit", "bad",
}


def tokenize_cn(text: str) -> list[str]:
    clean = BILI_EMOJI_RE.sub(" ", text)
    tokens: list[str] = []
    for tok in jieba.lcut(clean):
        t = tok.strip()
        if len(t) < 2:
            continue
        low = t.lower()
        t_canon = CN_ALIAS.get(low, CN_ALIAS.get(t, t))
        if t_canon in CN_STOPWORDS or low in CN_STOPWORDS:
            continue
        if t_canon.isdigit():
            continue
        tokens.append(t_canon)
    return tokens


def tokenize_en(text: str) -> list[str]:
    low = text.lower()
    # Preserve key multi-word phrases as single tokens
    low = re.sub(r"\b30\s*fps\b", "30fps", low)
    low = re.sub(r"\b60\s*fps\b", "60fps", low)
    low = re.sub(r"\bgta\s*5\b|\bgta\s*v\b", "gta5", low)
    low = re.sub(r"\bgta\s*4\b|\bgta\s*iv\b", "gta4", low)
    low = re.sub(r"\bps5\s*pro\b", "ps5_pro", low)
    low = re.sub(r"\bred\s*dead\s*2?\b|\brdr\s*2\b", "rdr2", low)
    low = re.sub(r"\bopen\s*world\b", "open_world", low)
    low = re.sub(r"\bvice\s*city\b", "vice_city", low)
    low = re.sub(r"\breview\s*bomb\w*\b", "review_bomb", low)

    tokens: list[str] = []
    for tok in EN_WORD_RE.findall(low):
        if tok in EN_STOPWORDS or tok.isdigit():
            continue
        tokens.append(tok)
    return tokens


def distinctive_keywords(
    pos_cnt: Counter[str],
    neg_cnt: Counter[str],
    pos_docs: int,
    neg_docs: int,
    exclude: set[str],
    min_freq: int = 25,
    top_k: int = 15,
) -> dict[str, list[dict[str, Any]]]:
    """Compute concrete topic/entity words most distinctive to positive vs negative comments."""
    vocab = {
        w
        for w in (set(pos_cnt) | set(neg_cnt))
        if (pos_cnt[w] + neg_cnt[w]) >= min_freq and w not in exclude
    }
    scored = []
    for w in vocab:
        p_rate = (pos_cnt[w] + 1) / (pos_docs + 2)
        n_rate = (neg_cnt[w] + 1) / (neg_docs + 2)
        ratio = p_rate / n_rate
        scored.append(
            {
                "word": w,
                "pos_count": pos_cnt[w],
                "neg_count": neg_cnt[w],
                "pos_pct": round(pos_cnt[w] / max(1, pos_docs) * 100, 2),
                "neg_pct": round(neg_cnt[w] / max(1, neg_docs) * 100, 2),
                "pos_to_neg_ratio": round(ratio, 2),
            }
        )
    top_pos = sorted([x for x in scored if x["pos_count"] >= min_freq // 2], key=lambda x: -x["pos_to_neg_ratio"])[:top_k]
    top_neg = sorted([x for x in scored if x["neg_count"] >= min_freq // 2], key=lambda x: x["pos_to_neg_ratio"])[:top_k]
    return {"positive_distinctive": top_pos, "negative_distinctive": top_neg}


def plot_top25(cn_top: list[tuple[str, int]], en_top: list[tuple[str, int]]) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 8.2))

    # Left: Bilibili CN Top 25
    cn_words = [w for w, _ in cn_top[:25]]
    cn_vals = [c for _, c in cn_top[:25]]
    y1 = np.arange(len(cn_words))
    ax1.barh(y1, cn_vals, color="#FB7299", height=0.72, alpha=0.9)
    for i, v in enumerate(cn_vals):
        ax1.text(v + max(cn_vals) * 0.015, i, f"{v:,}", va="center", fontsize=9, color="#9D174D")
    ax1.set_yticks(y1)
    ax1.set_yticklabels(cn_words, fontsize=10.5)
    ax1.invert_yaxis()
    ax1.set_xlim(0, max(cn_vals) * 1.18)
    ax1.set_xlabel("评论出现次数（去停用词后）", fontsize=10.5)
    ax1.set_title("① B站（中文区，n=46,144）Top 25 高频词", fontsize=12.5, fontweight="bold")

    # Right: YouTube EN Top 25
    en_words = [w.replace("_", " ") for w, _ in en_top[:25]]
    en_vals = [c for _, c in en_top[:25]]
    y2 = np.arange(len(en_words))
    ax2.barh(y2, en_vals, color="#3B82F6", height=0.72, alpha=0.9)
    for i, v in enumerate(en_vals):
        ax2.text(v + max(en_vals) * 0.015, i, f"{v:,}", va="center", fontsize=9, color="#1D4ED8")
    ax2.set_yticks(y2)
    ax2.set_yticklabels(en_words, fontsize=10.5)
    ax2.invert_yaxis()
    ax2.set_xlim(0, max(en_vals) * 1.18)
    ax2.set_xlabel("评论出现次数（去停用词后）", fontsize=10.5)
    ax2.set_title("② YouTube（欧美英语区，n=38,064）Top 25 高频词", fontsize=12.5, fontweight="bold")

    fig.suptitle("GTA 6 全量评论词频分析：中外玩家嘴里出现最多的 25 个关键词", fontsize=14.5, fontweight="bold", y=0.995)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "11_word_frequency_top25.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_pos_vs_neg(cn_diff: dict[str, Any], en_diff: dict[str, Any]) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.8, 7.2))

    for ax, diff, title in [
        (ax1, cn_diff, "① B站：好评专属特征词 vs 差评专属特征词"),
        (ax2, en_diff, "② YouTube(英语)：好评专属特征词 vs 差评专属特征词"),
    ]:
        pos_items = diff["positive_distinctive"][:12]
        neg_items = diff["negative_distinctive"][:12]

        words = [x["word"].replace("_", " ") for x in pos_items] + [x["word"].replace("_", " ") for x in neg_items[::-1]]
        # Plot log2(pos_rate / neg_rate): positive right (green), negative left (red)
        scores = [np.log2(max(x["pos_to_neg_ratio"], 0.05)) for x in pos_items] + [
            np.log2(max(x["pos_to_neg_ratio"], 0.05)) for x in neg_items[::-1]
        ]
        colors = ["#2E9E6B"] * len(pos_items) + ["#D94A4A"] * len(neg_items)

        y = np.arange(len(words))
        ax.barh(y, scores, color=colors, height=0.7, alpha=0.9)
        ax.axvline(0, color="#444444", linewidth=1.1)
        for i, (sc, item) in enumerate(zip(scores, pos_items + neg_items[::-1])):
            cnt = item["pos_count"] if sc >= 0 else item["neg_count"]
            if sc >= 0:
                ax.text(sc + 0.08, i, f"+{sc:.1f} ({cnt}次)", va="center", fontsize=8.8, color="#1F7A4F")
            else:
                ax.text(sc - 0.08, i, f"{sc:.1f} ({cnt}次)", va="center", ha="right", fontsize=8.8, color="#B83232")

        ax.set_yticks(y)
        ax.set_yticklabels(words, fontsize=9.8)
        ax.invert_yaxis()
        lim = max(abs(s) for s in scores) * 1.38
        ax.set_xlim(-lim, lim)
        ax.set_xlabel("← 更偏向差评/吐槽    log₂(好评出现率 / 差评出现率)    更偏向好评 →", fontsize=9.8)
        ax.set_title(title, fontsize=12, fontweight="bold")

    fig.suptitle("夸的人在说什么 vs 骂的人在说什么？正负向评论专属差异词图谱", fontsize=14.5, fontweight="bold", y=0.995)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "12_pos_vs_neg_keywords.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    rows = [json.loads(line) for line in IN_TAGGED.read_text(encoding="utf-8").splitlines() if line.strip()]
    b_rows = [r for r in rows if r["platform"] == "bilibili"]
    y_en = [r for r in rows if r["platform"] == "youtube" and r.get("region_lang", "en") == "en"]

    cn_all: Counter[str] = Counter()
    cn_pos: Counter[str] = Counter()
    cn_neg: Counter[str] = Counter()
    cn_pos_docs = 0
    cn_neg_docs = 0

    for r in b_rows:
        # Use unique tokens per comment (document frequency) so spam repetition doesn't skew counts
        toks = set(tokenize_cn(r["text"]))
        cn_all.update(toks)
        if r["sentiment"] == "positive":
            cn_pos_docs += 1
            cn_pos.update(toks)
        elif r["sentiment"] == "negative":
            cn_neg_docs += 1
            cn_neg.update(toks)

    en_all: Counter[str] = Counter()
    en_pos: Counter[str] = Counter()
    en_neg: Counter[str] = Counter()
    en_pos_docs = 0
    en_neg_docs = 0

    for r in y_en:
        toks = set(tokenize_en(r["text"]))
        en_all.update(toks)
        if r["sentiment"] == "positive":
            en_pos_docs += 1
            en_pos.update(toks)
        elif r["sentiment"] == "negative":
            en_neg_docs += 1
            en_neg.update(toks)

    cn_top30 = cn_all.most_common(30)
    en_top30 = en_all.most_common(30)
    cn_diff = distinctive_keywords(cn_pos, cn_neg, cn_pos_docs, cn_neg_docs, SENTIMENT_SEEDS_CN, min_freq=35, top_k=15)
    en_diff = distinctive_keywords(en_pos, en_neg, en_pos_docs, en_neg_docs, SENTIMENT_SEEDS_EN, min_freq=30, top_k=15)

    out = {
        "bilibili_top30": [{"word": w, "doc_freq": c} for w, c in cn_top30],
        "youtube_en_top30": [{"word": w, "doc_freq": c} for w, c in en_top30],
        "bilibili_distinctive": cn_diff,
        "youtube_en_distinctive": en_diff,
    }
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    plot_top25(cn_top30, en_top30)
    plot_pos_vs_neg(cn_diff, en_diff)

    print("Saved word frequency JSON ->", OUT_JSON)
    print("\n=== BILIBILI TOP 20 ===")
    print(", ".join(f"{w}({c})" for w, c in cn_top30[:20]))
    print("\n=== YOUTUBE EN TOP 20 ===")
    print(", ".join(f"{w}({c})" for w, c in en_top30[:20]))
    print("\n=== BILI POS DISTINCTIVE (top 10) ===")
    print(", ".join(f"{x['word']}({x['pos_to_neg_ratio']}x)" for x in cn_diff["positive_distinctive"][:10]))
    print("=== BILI NEG DISTINCTIVE (top 10) ===")
    print(", ".join(f"{x['word']}({x['pos_to_neg_ratio']}x)" for x in cn_diff["negative_distinctive"][:10]))
    print("\n=== YT POS DISTINCTIVE (top 10) ===")
    print(", ".join(f"{x['word']}({x['pos_to_neg_ratio']}x)" for x in en_diff["positive_distinctive"][:10]))
    print("=== YT NEG DISTINCTIVE (top 10) ===")
    print(", ".join(f"{x['word']}({x['pos_to_neg_ratio']}x)" for x in en_diff["negative_distinctive"][:10]))


if __name__ == "__main__":
    main()

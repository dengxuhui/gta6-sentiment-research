"""Draw the fixed random sample for hand-coding debate stances (30 per debate per platform).

Codes live in data/processed/debate_codes.json (a = first side, b = second side, n = neither/unclear).
"""

from __future__ import annotations

import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import readable_charts as rc  # noqa: E402

# key: (cn filter, en filter)
DEBATES = {
    "story": (r"剧情|编剧|剧本", r"\bstory(line)?\b|\bplot\b|\bwriting\b"),
    "score": (r"媒体.{0,6}分|评分|打分|99分|满分|差评|虚高|用户分|玩家分", r"\bmetacritic\b|\bcritics?\b|\bjournalis\w*|\breviewers?\b|\buser (?:score|review)s?|\breview\s*bomb\w*|\bscores?\b"),
    "real": (r"真实|堆料|搬桌|刷墙|刷漆|家务|打工|上班|细节", r"\brealis\w+|\bchores?\b|\bimmers\w+|\bdetails?\b|\bpaint(ing)?\b|\bhousework\b"),
    "fps": (r"30\s*帧|60\s*帧|帧率|帧数", r"\b30\s*fps\b|\b60\s*fps\b|\bframe\s*rates?\b"),
    "lucia": (r"露西娅|女主|大女主|dei|女拳|女权", r"\blucia\b|\bwoke\b|\bdei\b"),
}
N = 30


def sample():
    out = []
    for plat, rows, j in zip(("B", "Y"), rc.load(), (0, 1)):
        for key, pats in DEBATES.items():
            rx = re.compile(pats[j], re.I)
            pool = sorted((r for r in rows if rx.search(r["text"]) and 12 <= r["text_len"] <= 260), key=lambda r: r["comment_id"])
            for i, r in enumerate(random.Random(f"{plat}-{key}").sample(pool, N)):
                out.append((f"{key}-{plat}-{i:02d}", len(pool), r))
    return out


if __name__ == "__main__":
    for tag, n, r in sample():
        print(tag, r["text"].replace("\n", " ")[:170])

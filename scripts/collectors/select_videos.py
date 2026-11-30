"""Build the curated, stratified sample list of Bilibili and YouTube videos."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

BILIBILI_PICKS: list[tuple[str, str]] = [
    # review (6)
    ("BV1WMsm6zEfn", "review"),
    ("BV1Szsm6EEan", "review"),
    ("BV1SLyfzGE42", "review"),
    ("BV1nHs46gELD", "review"),
    ("BV1oc1yzJEKE", "review"),
    ("BV1MLsY6BEfH", "review"),
    # controversy (5)
    ("BV1Qvss6QEx2", "controversy"),
    ("BV1i1ybzgE9P", "controversy"),
    ("BV1eDy6ziEio", "controversy"),
    ("BV1er17zMEwd", "controversy"),
    ("BV1NcyvzvEEA", "controversy"),
    # official_gameplay (3)
    ("BV1cEsS6rEyJ", "official_gameplay"),
    ("BV1r5yzzGELA", "official_gameplay"),
    ("BV1fEyjzgELS", "official_gameplay"),
    # tech_perf (3)
    ("BV1HWWV6qEeD", "tech_perf"),
    ("BV14VW36iEFR", "tech_perf"),
    ("BV1hZyQzhEq3", "tech_perf"),
    # clips_memes (3)
    ("BV12ayYzvEDv", "clips_memes"),
    ("BV1CEypzeEBj", "clips_memes"),
    ("BV1Kms46pEkX", "clips_memes"),
]

YOUTUBE_PICKS: list[tuple[str, str]] = [
    # review (5)
    ("agBEh5aZ_Go", "review"),
    ("vVVIWEGciKk", "review"),
    ("QDUDnv3WbqY", "review"),
    ("4AWhD1O_PkA", "review"),
    ("rAhUXOYNuH4", "review"),
    # controversy (4)
    ("Bhti3dZCtXM", "controversy"),
    ("NBV_oeNEaxw", "controversy"),
    ("IQZ7nDLWfWc", "controversy"),
    ("xd5qq8ondzE", "controversy"),
    # tech_perf (3)
    ("qsBU0bcpONA", "tech_perf"),
    ("lhx-NZmGAdQ", "tech_perf"),
    ("zzIwge_vV1o", "tech_perf"),
    # official_gameplay / clips_memes (3)
    ("4WutklK2SS4", "official_gameplay"),
    ("m1HCDm85r3I", "official_gameplay"),
    ("l6viJCimpS4", "clips_memes"),
]


def main() -> None:
    bili_raw = {v["video_id"]: v for v in json.loads((RAW_DIR / "bilibili_candidates.json").read_text(encoding="utf-8"))}
    yt_raw = {v["video_id"]: v for v in json.loads((RAW_DIR / "youtube_candidates.json").read_text(encoding="utf-8"))}

    selected: list[dict] = []
    for vid, cat in BILIBILI_PICKS:
        item = dict(bili_raw[vid])
        item["category"] = cat
        item.pop("category_hint", None)
        item.pop("matched_queries", None)
        selected.append(item)

    for vid, cat in YOUTUBE_PICKS:
        item = dict(yt_raw[vid])
        item["category"] = cat
        item.pop("category_hint", None)
        item.pop("matched_queries", None)
        selected.append(item)

    out_path = PROCESSED_DIR / "selected_videos.json"
    out_path.write_text(json.dumps(selected, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {len(selected)} stratified videos (20 Bilibili + 15 YouTube) to {out_path}")


if __name__ == "__main__":
    main()

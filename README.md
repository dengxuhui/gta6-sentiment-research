# GTA 6 玩家风评研究（5.5 万条 B站 & YouTube 评论量化分析）

本项目是一个开源的数据驱动舆论调查项目，系统分析《侠盗猎车手 6》（GTA 6 / GTA VI）发售初期（2026-11-18 至 2026-11-30）在 **B站（29,981 条有效评论）**、**YouTube（24,510 条有效评论）** 以及 **知乎（43 篇高赞回答）** 中的真实玩家评价、情绪分化与核心争议结构——重点回答两个问题：**大家到底在吵什么？究竟是谁在吵？**

> 📖 **完整深度调查报告**：[reports/gta6-reception-report.md](reports/gta6-reception-report.md)

---

## 核心发现摘要

- **样本规模**：覆盖 35 个五大类分层抽样热门视频（B站 20 个 + YouTube 15 个，总评论池 23.2 万条），实际采集 **55,145 条**原始评论，清洗去噪后保留 **54,491 条**有效评论（41,904 位脱敏独立作者）。
- **声量 vs 赞同度倒挂**：YouTube 表态评论按条数 **65.9% 负向 vs 28.6% 正向**，但按点赞加权后正向拉升近 10 个百分点至 **38.5%**（在媒体评测视频下更是从 31.5% 反转至 **72.7% 正向**）；B站则呈高赞吐槽共振（条数负向 49.4%，点赞加权负向 51.9%）。
- **中外吵点错位**：B站第一大主战场是 **剧情/人设/DEI（21.4%，负向 56.2%）**；YouTube 则是 **30帧与硬件性能（13.5%，负向 69.2%）** 与 **剧情/DEI（13.1%，负向 68.8%）** 并列第一，且对 **媒体99分 vs 玩家评分** 的关注度是 B站的两倍。**开放世界与工业水准**是唯一中外一致认可的正面堡垒。
- **实机玩家 vs 云玩家 / PC等待党**：自述实机上手的玩家是唯一好评率过半/占优的群体（B站点赞加权 **51.2% 好评**，YouTube 点赞加权 **75.8% 好评**）；云玩家与 PC等待党负向率显著更高（YouTube PC等待党负向达 **68.2%**）。
- **证伪“全是新号水军”**：B站 **68.8%** 评论来自 **Lv6 资深老用户**，Lv0–3 仅占 4.8%，且各等级负向率完全持平（49%–50%）；而 YouTube 确实存在跨视频高频负向对线党（单次路人负向 63.7% → 高频对线党 **72.4%**）。

![GTA 6 七大核心争议议题图谱](charts/02_topic_battleground.png)

![不同玩家身份的口碑分化](charts/04_who_is_fighting_identity.png)

---

## 目录结构

```text
gta6-sentiment-research/
├── docs/methodology.md                      # 抽样方法论、情感/主题标注标准、偏差说明
├── scripts/
│   ├── collectors/                          # B站、YouTube 视频抽样与评论采集脚本
│   ├── processors/                          # 清洗脱敏 (clean_and_dedup.py) 与多维标注 (tag_and_classify.py)
│   └── analyzers/                           # 统计汇总 (stats_summary.py) 与高清图表生成 (generate_charts.py)
├── data/
│   ├── raw/                                 # 原始抓取数据（本地保留，.gitignore 不入库）
│   ├── sample/comments_sample_2000.jsonl    # 公开脱敏样本集（B站 1000 + YouTube 1000）
│   └── processed/
│       ├── selected_videos.json             # 35 个分层抽样视频清单
│       └── analysis_summary.json            # 全量 54,491 条评论统计汇总结果
├── charts/                                  # 6 张 300 DPI 高清分析图表
└── reports/gta6-reception-report.md         # 完整深度风评调查报告
```

---

## 快速复现

```bash
# 1. 安装依赖（推荐使用 uv）
uv sync

# 2. 配置本地环境变量（B站 Cookie 与 YouTube Data API v3 Key，.env 不会入库）
cp .env.example .env

# 3. 按阶段运行全流程
uv run python scripts/collectors/bilibili_comments.py
uv run python scripts/collectors/youtube_comments.py
uv run python scripts/processors/clean_and_dedup.py
uv run python scripts/processors/tag_and_classify.py
uv run python scripts/analyzers/stats_summary.py
uv run python scripts/analyzers/generate_charts.py
```

## 开源协议

- 代码部分采用 [MIT License](LICENSE)
- 研究报告、图表与脱敏统计数据采用 CC-BY-4.0 协议，转载请注明出处。

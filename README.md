# GTA 6 玩家风评深度研究（近 10 万条跨国 7 语区评论量化挖掘）

本项目是一个开源的数据驱动舆论调查项目，采集并分析了《侠盗猎车手 6》（GTA 6 / GTA VI）发售初期（2026-11-18 至 2026-11-30）**69 个热门视频**下的 **96,765 条**原始评论（清洗去噪后 **94,320 条**有效评论，覆盖 **72,288 位脱敏独立作者**），横跨 **B站（中文）**、**YouTube（英/西/德/韩/日/葡 6 大语区）** 以及 **知乎（43 篇高赞长评）**，系统拆解：**大家在吵什么？谁在吵？全球 7 大文化圈有何温差？舆论如何随时间接力演变？**

> 📖 **完整深度调查报告（含全部 10 张高清图表）**：[reports/gta6-reception-report.md](reports/gta6-reception-report.md)

---

## 核心深度发现

- **全球 7 大文化圈温差**：欧美英语区（n=38,064）是负向震中（表态评论 **66.5% 负向**），其次是德语欧洲（56.3%）与中文 B站（51.9%）；而 **拉美（西语点赞加权 61.1% 好评、葡语 59.3% 好评）** 与 **东亚日韩（韩语 56.2% 好评 / 点赞加权 71.4%、日语 67.7% 好评）** 接纳度明显更高。B站海外及港澳台华人 IP（53.4% 负向）与国内各省（51.4%–52.5%）高度趋同。
- **12 天舆论“三幕剧议题接力”**：11/18–20 主吵 **30 帧性能（9.6%）** → 11/21 M站 3.7 分引爆 **媒体 99 分公信力（13.1% 峰值）** → 11/22–28 **剧情/露西娅/杰森/DEI 暴涨 5 倍冲上 27.9% 绝对统治地位**（30 帧跌至 2.4%） → 11/29–30 回归玩法与世界细节。
- **参照系心理图谱**：玩家最常对比 **GTA 5（3,303 次）** 与 **RDR2 大表哥 2（2,752 次）**；而提及 **《最后生还者 2》（TLOU2）** 时 B站负向高达 **81.6%**（全榜第一火药味）。
- **谁在吵**：**实机玩家（n=2,028）** 是唯一正向占优的群体（YouTube 点赞加权 **68.9% 好评**，B站 **46.3% 好评**）；**PC 等待党**怨气最重（B站负向 59.9%，YouTube 点赞加权负向 69.3%）。B站近七成评论来自 **Lv6 资深老用户**，证伪“新号水军论”；YouTube 则存在跨视频高频负向对线党（负向升至 **68.1%**）。
- **反直觉行为规律**：① **越短越暴躁、长评更理性**（YouTube `<15字` 负向 83.7% → `150+字` 降至 61.2%；B站 `150+字` 负向降至 40.5%、辩证混合评价升至 26.6%）；② **第一引战磁铁**不是 30 帧，而是 **「媒体 99 分 vs 玩家评分」**（B站场均 5.98 条回复、YouTube 2.53 条回复，双平台第一）。

![全球7大语区与华人地域口碑对比](charts/07_global_regions_comparison.png)

![12天舆论议题接力赛](charts/09_daily_topic_relay.png)

---

## 目录结构

```text
gta6-sentiment-research/
├── docs/methodology.md                      # 抽样方法论、情感/主题标注标准、偏差说明
├── scripts/
│   ├── collectors/                          # B站、YouTube 多语种视频抽样与评论采集脚本
│   ├── processors/                          # 清洗脱敏 (clean_and_dedup.py) 与多语种标注 (tag_and_classify.py)
│   └── analyzers/                           # 统计汇总、深度发现挖掘 (deep_discovery.py) 与 10 图生成
├── data/
│   ├── raw/                                 # 原始抓取数据（本地保留，.gitignore 不入库）
│   ├── sample/comments_sample_2000.jsonl    # 公开脱敏样本集（B站 1000 + YouTube 1000）
│   └── processed/
│       ├── selected_videos.json             # 69 个分层抽样多语种视频清单
│       ├── analysis_summary.json            # 全量 94,320 条评论统计汇总
│       └── deep_discovery.json              # 7语区/参照系/12天议题接力/行为取证挖掘结果
├── charts/                                  # 10 张 300 DPI 高清分析图表 (01–10)
└── reports/gta6-reception-report.md         # 完整深度风评调查报告
```

---

## 快速复现

```bash
uv sync
cp .env.example .env   # 填入本地 BILIBILI_COOKIE 与 YOUTUBE_API_KEY
uv run python scripts/collectors/bilibili_comments.py
uv run python scripts/collectors/youtube_comments.py
uv run python scripts/processors/clean_and_dedup.py
uv run python scripts/processors/tag_and_classify.py
uv run python scripts/analyzers/stats_summary.py
uv run python scripts/analyzers/deep_discovery.py
uv run python scripts/analyzers/generate_charts.py
uv run python scripts/analyzers/generate_discovery_charts.py
```

## 开源协议

- 代码部分采用 [MIT License](LICENSE)
- 研究报告、图表与脱敏统计数据采用 CC-BY-4.0 协议，转载请注明出处。

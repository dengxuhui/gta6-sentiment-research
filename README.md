# GTA 6 玩家风评研究（B站 & YouTube 评论区数据分析）

本项目是一个开源的数据驱动舆论调查项目，旨在系统分析《侠盗猎车手 6》（GTA 6 / GTA VI）在 **B站（Bilibili）** 与 **YouTube** 热门视频评论区中的真实玩家评价、情绪分化与核心争议议题。

## 项目目标

- **打破单一信息茧房**：通过对官方宣传/实机、媒体评测、硬件帧率测试、争议讨论、整活二创五大类热门视频进行分层抽样，还原更立体的社区全貌。
- **双口径交叉验证**：同时对比 **评论条数占比（声量）** 与 **点赞数加权占比（赞同度）**，区分高频发声者与沉默大多数的态度。
- **中外跨平台对照**：对比 B站中文社区与 YouTube 全球社区在关注重点、情绪极性、争议议题上的异同。
- **完全可复现与隐私保护**：开源全部采集、清洗、标注与绘图脚本；公开数据均经过用户 ID 哈希脱敏处理。

## 目录结构

```text
gta6-sentiment-research/
├── docs/methodology.md          # 抽样方法论、情感/主题标注标准、偏差说明
├── scripts/
│   ├── collectors/              # B站与 YouTube 视频检索及评论采集脚本
│   ├── processors/              # 清洗、去重、脱敏与多维标注脚本
│   └── analyzers/               # 统计汇总与高清图表生成脚本
├── data/
│   ├── raw/                     # 原始抓取数据（本地保留，不入库）
│   ├── sample/                  # 公开脱敏样本集
│   └── processed/               # 清洗和标注后的汇总结构化数据
├── charts/                      # 生成的可视化图表
└── reports/                     # 最终深度调查报告
```

## 快速开始

```bash
# 1. 安装依赖（推荐使用 uv）
uv sync

# 2. （可选）配置本地环境变量（如需抓取 B站深层分页评论）
cp .env.example .env

# 3. 按阶段运行流水线
uv run python scripts/collectors/bilibili_search.py
uv run python scripts/collectors/youtube_search.py
```

## 开源协议

- 代码部分采用 [MIT License](LICENSE)
- 研究报告与脱敏统计数据采用 CC-BY-4.0 协议，转载请注明出处。

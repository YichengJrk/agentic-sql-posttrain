# Experiment Log — `agentic-sql-posttrain`

> 记录 13 周 Agentic SQL 后训练与推理部署全链路实验、环境配置、量化对比与真实 Bad Case 归因。

每天一个文件，命名规则：`dayNN_YYYY-MM-DD.md`。当天的原始数据（`errors.jsonl`、归因表等）放在上一级 `logs/`，脚本依赖这些路径，不要移动。

| 日期 | 文件 | 一句话 |
| :-- | :-- | :-- |
| Day 1 · 12.14 | [day01_2026-12-14.md](day01_2026-12-14.md) | 本地跑通 `Qwen3.5-0.8B`，解剖 Tool Chat Template |
| Day 2 · 12.15 | [day02_2026-12-15.md](day02_2026-12-15.md) | Spider 评测脚本；0.8B 基线 EX 36%；20 条 Bad Case 归因 |
| Day 3 · 12.16（实际 12.17–18） | [day03_2026-12-16.md](day03_2026-12-16.md) | 云端环境 + 无卡预检；排 3 个环境坑；992 条无泄漏 SFT 数据 |

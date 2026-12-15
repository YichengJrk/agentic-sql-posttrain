# Experiment Log — `agentic-sql-posttrain`

> 记录 13 周 Agentic SQL 后训练与推理部署全链路实验、环境配置、量化对比与真实 Bad Case 归因。

---

## Day 1 (2026-12-14) — 本地环境搭建、`Qwen3.5-0.8B` 推理与 Tool Chat Template 解剖

### 1. 环境与基座配置
- **硬件**：MacBook Pro 14" (Apple M2 Pro, 16GB 统一内存，MPS 加速)
- **软件栈**：Python `3.11.18` (`uv` 管理) ｜ PyTorch `2.15.0` (MPS) ｜ Transformers `5.27.1`
- **烟雾测试模型**：`Qwen/Qwen3.5-0.8B` (`torch.float16`)
- **验证脚本**：`scripts/day1_qwen_tool_template.py`

### 2. 本机基础推理验证（Part A）
- **生成速度**：`32 tokens in 2.84s`（约 `11.3 tok/s`，含首次 MPS 推理开销）
- **结束符观察**：开启 `skip_special_tokens=False` 后，回复末尾依次输出 `<|im_end|>` 与 `<|endoftext|>`。后续评测与多轮 Agent 解析应明确以 `<|im_end|>` 作为单轮对话停止符，避免多解码冗余 token。
- **0.8B 知识边界体感**：解释 `LEFT JOIN` 时表述略模糊（写成“匹配所有表中的行”而非“保留左表所有行”），印证 0.8B 仅适合本地烟雾测试，正式后训练主基座锁定云端 `Qwen3.5-4B`。

### 3. `Qwen3.5` Tool Chat Template 核心发现（Part B-1 & B-2）
通过打印 `tokenizer.apply_chat_template(messages, tools=SQL_TOOLS, tokenize=False)`，确认以下 4 个关键工程细节（直接决定后续解析器、SFT Loss Mask 与多轮 GRPO 实现）：

1. **Tool Call 协议为 XML 标签格式（非旧版 JSON）**：
   - 模板强制要求格式：
     ```xml
     <tool_call>
     <function=example_function_name>
     <parameter=example_parameter_1>
     value_1
     </parameter>
     </function>
     </tool_call>
     ```
   - 相比 JSON 传参，XML `<parameter=...>` 原生兼容多行文本与 SQL 中的单/双引号，避免 `JSONDecodeError`。Phase 2 的工具解析器与 Phase 3 的 GRPO Format Reward 必须按此 XML 格式编写。
2. **Tools 注入位置与 Prefix Caching 对齐**：
   - `SQL_TOOLS` 被自动序列化并插入 `<|im_start|>system` 最前段，自定义 System Prompt 拼在末尾。保持 `tools` 定义与 System Prompt 静态不变，可在 Phase 4 的 vLLM `--enable-prefix-caching` 中最大化前缀 KV Cache 命中率。
3. **默认关闭 Thinking 的隐藏模板行为**：
   - `add_generation_prompt=True` 在末尾自动拼接了空的 `<think>\n\n</think>\n\n`。后续 Phase 3 做带推理链的 SFT / RLVR (GRPO) 时，需显式验证并开启 `enable_thinking=True`。
4. **多轮 `<tool_response>` 归属 `<|im_start|>user` 角色（Loss Mask 关键避坑）**：
   - 输入中 `{"role": "tool", ...}` 经模板渲染后变为：
     ```text
     <|im_start|>user
     <tool_response>
     ["courses", "enrollments"]
     </tool_response><|im_end|>
     ```
   - **训练约束**：它并未生成 `<|im_start|>tool` 标签。后续 SFT 只需对 `<|im_start|>assistant` 至对应 `<|im_end|>` 算 Loss，所有 `system` 与 `user`（自然涵盖 `<tool_response>`）统一设 `labels = -100`；Phase 3B 多轮 `verl` GRPO 必须确保 `<tool_response>` 的 **Observation Loss Mask = 0**，防止把沙盒返回/报错当作模型动作计算策略梯度。

### 4. 首条 Zero-shot Bad Case 记录（Part B-3，项目后训练动机实证）
- **Prompt 约束**：`Always inspect schema before writing SQL.`
- **用户问题**：`找出所有学生人数大于 100 的学院名称。`
- **模型实际输出**：
  ```xml
  <tool_call>
  <function=execute_sql>
  <parameter=query>
  SELECT 学院名称 FROM 学生表 GROUP BY 学院名称 HAVING 学生人数 > 100
  </parameter>
  </function>
  </tool_call><|im_end|>
  ```
- **错误归因**：
  - ✅ **格式遵循正确**：严格符合 Qwen3.5 XML 工具调用规范，无多余后缀。
  - ❌ **规划跳步（指令未遵循）**：忽略“先查 Schema”要求，跳过 `list_tables` / `describe_schema` 直接调用 `execute_sql`。
  - ❌ **Schema 幻觉**：凭空编造表名 `学生表` 与列名 `学院名称`、`学生人数`。
  - ❌ **SQL 聚合逻辑错误**：`GROUP BY 学院名称 HAVING 学生人数 > 100` 缺少聚合函数（如 `COUNT(*)`）。
- **后续改进方向**：通过 Phase 2 SQLite/MCP 沙盒报错反馈 + Phase 3 轨迹拒绝采样 SFT（建立先查表范式）+ 多轮 Agentic GRPO（学会看报错自修复）解决上述问题。

### 5. 今日打卡
- [x] 建立 GitHub 仓库 `agentic-sql-posttrain` 与工程骨架
- [x] M2 Pro `uv` Python 3.11 环境配通并成功运行 `Qwen3.5-0.8B`
- [x] 完成单轮/多轮 Tool Chat Template 解剖并沉淀日志
- [ ] 完成每日 LeetCode 1–2 题（LC 1 + LC 49）

---

## Day 2 (2026-12-15) — Spider 评测脚本 + `Qwen3.5-0.8B` 零样本基线 + 20 条 Bad Case 归因

### 1. 数据与评测设置
- **数据**：Spider dev（1034 题），随机抽 **100 题**（`random.Random(42)`，下标存于 `data/dev100_ids.json`，覆盖 18 个库）。Day 4 的 `Qwen3.5-4B` 基线与后续微调前后对比必须复用这一份。
  - 不取前 100 题的原因：dev 集按库排序，前 100 题只覆盖 3 个库（`concert_singer` 45 / `pets_1` 42 / `car_1` 13）。
- **评测脚本**：`scripts/eval_spider.py`。Prompt 为 `CREATE TABLE` 全量 schema + 问题，`enable_thinking=False`，贪心解码（`do_sample=False`，`max_new_tokens=256`），MPS fp16，batch=8。
- **判分规则**：只读打开 SQLite（`mode=ro`）；5 秒超时中断；gold 含 `ORDER BY` 时按顺序比较，否则按多重集（`Counter`）比较；多输出列/少输出列均判错（与 Spider 官方 Execution Accuracy 一致）。
- **评测器自检**：`scripts/check_eval.py` 4 项全部 PASS（结果不同判错 / 慢 SQL 5s 超时 / 写操作被拒且文件 MD5 不变 / 重复行与排序比对正确）。

### 2. 基线结果（100 题）

| 指标 | 数值 | 说明 |
| :-- | :-: | :-- |
| 可提取 SQL 比例 | 100/100 | 含无代码块时的兜底正则 |
| 可执行率 | 68/100 = 68% | 32 条 SQLite 报错 |
| **Execution Accuracy** | **36/100 = 36%** | 另 32 条能执行但结果与 gold 不一致 |
| 生成耗时 | 85.9s | 100 题不到 1.5 分钟，评测成本极低 |

- 漏斗：100 → 68（过格式+可执行）→ 36（结果正确）。n=100 时 EX 的 95% 置信区间约 ±9.5 个百分点（26%~46%），后续对比需明显大于该区间才可信。
- **分库表现**：`flight_2` 7/10、`cre_Doc_Template_Mgt` 6/9 较好；`car_1` 0/10、`poker_player` 0/5、`student_transcripts_tracking` 0/6 全错。表数量多、外键复杂、跨表列名相近的库更容易出错。`battle_death`、`voter_1` 仅 1 题，不具统计意义。
- **格式遵循的真实情况**：错题 64 条中仅 5 条使用 ```` ```sql ```` 代码块，其余 59 条是裸 SQL，靠兜底正则才被提取。因此“100%”只代表“能提取”，不代表严格遵循格式。正确题的代码块使用率未统计（TODO）。

### 3. 20 条 Bad Case 归因（`random.Random(0)` 从 64 条错题中抽样）
完整逐条记录见 `logs/bad_cases_20.md`（含 schema、gold/pred SQL、执行结果、一句话原因）。

| 类别 | 条数 | 占比 | 典型例子 |
| :-- | :-: | :-: | :-- |
| **幻觉**（表/列不存在、列放错表） | 8 | 40% | #103 `car_names.Year` 不存在；#677 `p.Nationality` 在 `people` 表而非 `poker_player`；#714 在 `city` 表查 `LifeExpectancy`；#223 编造表 `cities` |
| **JOIN 错** | 4 | 20% | #501 只需 `battle`，多连 `ship`/`death` 结果变空；#996 用 `breed_code = size_code` 连两张无关系的表；#214 漏连 `airlines`；#718 多连 `countrylanguage` 使平均值偏差 |
| **语义理解错** | 3 | 15% | #828 多输出列；#270 把“产品数最多”理解成“雇员最多”；#686 数了 `People_ID` 而非 `Nationality` |
| **语法别名错** | 2 | 10% | #1020 两张表都起别名 `s`；#6 起别名 `s2` 却写 `singer.Age` |
| 题目噪声 | 1 | 5% | #470 gold 按 `first_name` 分组会合并同名球员，模型按 `player_id` 分组反而更合理 |
| 输出截断 | 1 | 5% | #777 陷入罗列语言名的复读，触发 `max_new_tokens=256` 截断，报 `incomplete input` |
| 聚合分组错 | 1 | 5% | #80 缺少 `COUNT`，输出了整张学生表 |

**交叉观察**
1. **“过度 JOIN”是贯穿多类错误的共性**：#501、#344、#270、#718、#6 都额外连了与问题无关的表，其中 #501、#718 直接导致结果错误，其余在幻觉或语义错误中同时出现。小模型倾向把“能连的表都连上”。
2. **执行报错 vs. 结果错误的成因明显不同**：
   - 20 条中 `exec_error` 11 条：幻觉 8、语法别名错 2、输出截断 1。
   - `wrong_result` 9 条：JOIN 错 4、语义理解错 3、聚合分组错 1、题目噪声 1。
3. **题目噪声**：#223 所在库 `flight_2` 的 `flights` 表为空，gold 返回空集；#470 的 gold 本身有歧义。此类题不应计入“模型能力不足”。

### 4. 结论：什么方法解决什么问题
- **最大错误类别是“幻觉”（40%），且全部表现为执行报错**。schema 已完整放在 prompt 里，0.8B 仍会张冠李戴，说明是容量/注意力问题，而不是信息缺失。这一类最适合用 **沙盒报错反馈**（Phase 2 Agent 循环：看到 `no such column` → 调用 `describe_schema` → 自我修正）。
- **执行报错合计占 55%（11/20），整体错题中占 50%（32/64）**，这部分通过多轮报错反馈有望显著回收。
- **另一半“能跑但结果错”没有任何报错信号**（JOIN 错、语义理解错、聚合分组错），沙盒报错帮不上，需要更强基座（`Qwen3.5-4B`）、**SFT**（学习正确的 JOIN 范式、少连无关表）以及 **RLVR / GRPO 的结果级奖励**，才能让模型在“跑通但答错”时获得学习信号。
- **输出截断 / 格式不稳**可通过 SFT 固定输出格式、控制长度，并在 GRPO 的格式奖励与长度惩罚里解决。
- 20 条样本较小，类别占比仅作方向性参考；后续用同一套归因规则对 `Qwen3.5-4B` 基线与微调后模型各做一轮，对比“哪类错误被消除”。

### 5. 评测脚本相关发现
- **gold 为空的题无区分度**：`flight_2.flights` 为空表，凡涉及航班的题 gold 都返回 `[]`，模型只要输出非空即判错。归因时需单独标注。
- **`used_code_block` 只记录了错题**，无法计算整体严格格式遵循率。如需，可在 Day 3 之前给 `eval_spider.py` 增加全量统计（注意：重跑会覆盖 `errors.jsonl`，需保持贪心解码以保证与本次归因的 20 条一致）。

### 6. 今日打卡
- [x] 100 题基线：可提取 100% / 可执行 68% / EX 36%
- [x] 20 条 Bad Case 归因表（`logs/bad_cases_20.md`）
- [ ] LeetCode：LC 1、LC 49、LC 242

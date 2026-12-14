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

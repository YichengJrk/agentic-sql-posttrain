import time
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL_ID = "Qwen/Qwen3.5-0.8B"


def get_device_and_dtype():
    if torch.backends.mps.is_available():
        return "mps", torch.float16
    return "cpu", torch.float32


# 提前对齐旗舰项目的 3 个 Spider 数据库工具 Schema
SQL_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_tables",
            "description": "List all table names in the current SQLite database.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "describe_schema",
            "description": "Return CREATE TABLE DDL and column info for a given table.",
            "parameters": {
                "type": "object",
                "properties": {
                    "table_name": {"type": "string", "description": "Exact table name"}
                },
                "required": ["table_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "execute_sql",
            "description": "Execute a read-only SQLite SELECT query and return rows or error.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Valid SQLite SELECT query"}
                },
                "required": ["query"],
            },
        },
    },
]


def main():
    device, dtype = get_device_and_dtype()
    print(f"[1] Loading {MODEL_ID} on {device} ({dtype})...")

    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    model = AutoModelForCausalLM.from_pretrained(MODEL_ID, dtype=dtype).to(device)
    model.eval()

    # ==========================================================
    # Part A: 跑通基础对话生成
    # ==========================================================
    basic_messages = [
        {"role": "system", "content": "You are a helpful SQL assistant."},
        {"role": "user", "content": "用一句话解释 SQL 中 INNER JOIN 和 LEFT JOIN 的区别。"},
    ]
    prompt_text = tokenizer.apply_chat_template(
        basic_messages, tokenize=False, add_generation_prompt=True
    )
    inputs = tokenizer([prompt_text], return_tensors="pt").to(device)

    t0 = time.time()
    with torch.inference_mode():
        output_ids = model.generate(
            **inputs,
            max_new_tokens=128,
            do_sample=False,
        )
    elapsed = time.time() - t0
    new_tokens = output_ids[0][inputs["input_ids"].shape[1]:]
    reply = tokenizer.decode(new_tokens, skip_special_tokens=False)

    print("\n================ [Part A] 基础生成结果 ================")
    print(reply)
    print(f"\n[Speed] {len(new_tokens)} tokens in {elapsed:.2f}s ({len(new_tokens)/elapsed:.1f} tok/s)")

    # ==========================================================
    # Part B: 解剖带 tools= 的单轮 & 多轮 Tool-Use Chat Template
    # ==========================================================
    single_turn_tool_msgs = [
        {"role": "system", "content": "You are a SQL Agent. Always inspect schema before writing SQL."},
        {"role": "user", "content": "找出所有学生人数大于 100 的学院名称。"},
    ]
    single_rendered = tokenizer.apply_chat_template(
        single_turn_tool_msgs,
        tools=SQL_TOOLS,
        tokenize=False,
        add_generation_prompt=True,
    )
    print("\n================ [Part B-1] 单轮 Tool Prompt 原始文本 ================")
    print(single_rendered)

    # 模拟真实多轮 Agent 轨迹：用户提问 -> 模型调工具 -> 沙盒返回报错/观测 -> 模型修正
    multi_turn_tool_msgs = [
        {"role": "system", "content": "You are a SQL Agent."},
        {"role": "user", "content": "查询选课人数最多的课程名。"},
        {
            "role": "assistant",
            "content": "我先查看数据库里有哪些表。",
            "tool_calls": [
                {
                    "type": "function",
                    "function": {"name": "list_tables", "arguments": {}},
                }
            ],
        },
        {
            "role": "tool",
            "name": "list_tables",
            "content": '["courses", "enrollments"]',
        },
        {
            "role": "assistant",
            "content": "表名已获取，接下来查看表结构。",
            "tool_calls": [
                {
                    "type": "function",
                    "function": {"name": "describe_schema", "arguments": {"table_name": "courses"}},
                }
            ],
        },
    ]
    multi_rendered = tokenizer.apply_chat_template(
        multi_turn_tool_msgs,
        tools=SQL_TOOLS,
        tokenize=False,
        add_generation_prompt=False,
    )
    print("\n================ [Part B-2] 多轮 Tool 轨迹原始文本 ================")
    print(multi_rendered)

    # 让模型基于 single_turn_tool_msgs 实际生成一次工具调用试试
    tool_inputs = tokenizer([single_rendered], return_tensors="pt").to(device)
    with torch.inference_mode():
        tool_out = model.generate(**tool_inputs, max_new_tokens=160, do_sample=False)
    tool_new = tool_out[0][tool_inputs["input_ids"].shape[1]:]
    print("\n================ [Part B-3] 模型实际生成的 Tool Call（保留特殊 Token） ================")
    print(tokenizer.decode(tool_new, skip_special_tokens=False))


if __name__ == "__main__":
    main()
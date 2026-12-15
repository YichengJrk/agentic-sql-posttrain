"""把随机抽到的 20 条错题整理成易读的 Markdown，供人工归因。

用法: .venv/bin/python scripts/dump_bad_cases.py
输出: logs/bad_cases_20.md
"""
import json
import random
from pathlib import Path

import eval_spider as e

ROOT = Path(__file__).resolve().parent.parent
rows = [json.loads(line) for line in open(ROOT / "logs" / "errors.jsonl")]
picked = random.Random(0).sample(rows, 20)

ATTR_PATH = ROOT / "logs" / "bad_case_attribution.json"
attr = json.loads(ATTR_PATH.read_text()) if ATTR_PATH.exists() else {}


def compact_schema(db_id):
    conn = e.connect_ro(db_id)
    try:
        tables = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        parts = []
        for t in tables:
            cols = [c[1] for c in conn.execute(f'PRAGMA table_info("{t}")')]
            parts.append(f"{t}({', '.join(cols)})")
        return "\n".join(parts)
    finally:
        conn.close()


def preview(rows_, limit=3):
    if rows_ is None:
        return "None"
    shown = rows_[:limit]
    more = f" ... 共 {len(rows_)} 行" if len(rows_) > limit else f"（共 {len(rows_)} 行）"
    return f"{shown}{more}"


out = ["# 20 条随机错题（seed=0），请逐条自己归因\n"]
for n, r in enumerate(picked, 1):
    gold_rows, _ = e.run_sql(r["db_id"], r["gold_sql"])
    pred_rows, _ = (None, None) if r["pred_sql"] is None else e.run_sql(r["db_id"], r["pred_sql"])
    noise = "  ⚠️ gold 结果为空，可能是题目噪声" if gold_rows == [] else ""
    out += [
        f"## #{n}  idx={r['idx']}  db={r['db_id']}  脚本粗标={r['error_type_hint']}{noise}",
        f"**问题**：{r['question']}\n",
        f"**Schema**：\n```\n{compact_schema(r['db_id'])}\n```",
        f"**标准答案 SQL**：\n```sql\n{r['gold_sql']}\n```",
        f"**模型 SQL**：\n```sql\n{r['pred_sql']}\n```",
        f"- 标准答案结果：{preview(gold_rows)}",
        f"- 模型结果：{preview(pred_rows)}",
        f"- 报错：{r['exec_error']}",
    ]
    a = attr.get(str(r["idx"]))
    if a:
        sec = f"（兼 {a['secondary']}）" if a.get("secondary") else ""
        out += [f"- **归因**：{a['category']}{sec}", f"- **一句话原因**：{a['reason']}\n"]
    else:
        out += ["- **归因**：（待填）", "- **一句话原因**：\n"]
    out.append("---\n")

if attr:
    from collections import Counter

    cnt = Counter(attr[str(r["idx"])]["category"] for r in picked)
    out += ["## 汇总\n", "| 类别 | 条数 | 占比 |", "| :-- | :-: | :-: |"]
    out += [f"| {k} | {v} | {v / 20:.0%} |" for k, v in cnt.most_common()]

path = ROOT / "logs" / "bad_cases_20.md"
path.write_text("\n".join(out))
print(f"已生成 {path}")

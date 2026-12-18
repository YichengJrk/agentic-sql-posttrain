"""Spider dev 子集评测：Execution Accuracy 基线。

用法：
    .venv/bin/python scripts/eval_spider.py --n 5      # 冒烟
    .venv/bin/python scripts/eval_spider.py            # 100 题
"""
import argparse
import json
import re
import sqlite3
import time
from collections import Counter, defaultdict
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = Path(__file__).resolve().parent.parent
SPIDER_DIR = ROOT / "data" / "raw" / "spider_data"
IDS_PATH = ROOT / "data" / "dev100_ids.json"
SQL_TIMEOUT_S = 5

SYSTEM_PROMPT = "你是 SQLite 专家，只输出一条 SQL，放在 ```sql 代码块里，不要解释。"

ORDER_BY_RE = re.compile(r"\border\s+by\b", re.IGNORECASE)
FENCED_RE = re.compile(r"```sql\s*(.*?)```", re.IGNORECASE | re.DOTALL)
UNCLOSED_RE = re.compile(r"```sql\s*(.*)$", re.IGNORECASE | re.DOTALL)
BARE_RE = re.compile(r"\b((?:SELECT|WITH)\b.*)", re.IGNORECASE | re.DOTALL)


def db_path(db_id):
    return SPIDER_DIR / "database" / db_id / f"{db_id}.sqlite"


def connect_ro(db_id):
    conn = sqlite3.connect(f"file:{db_path(db_id)}?mode=ro", uri=True)
    conn.text_factory = lambda b: b.decode(errors="ignore")
    return conn


def get_schema(db_id):
    conn = connect_ro(db_id)
    try:
        rows = conn.execute(
            "SELECT sql FROM sqlite_master "
            "WHERE type='table' AND name NOT LIKE 'sqlite_%' AND sql IS NOT NULL"
        ).fetchall()
    finally:
        conn.close()
    return "\n".join(r[0].strip() + ";" for r in rows)


def load_ids(dev):
    if IDS_PATH.exists():
        return json.loads(IDS_PATH.read_text())
    import random

    ids = random.Random(42).sample(range(len(dev)), 100)
    IDS_PATH.parent.mkdir(parents=True, exist_ok=True)
    IDS_PATH.write_text(json.dumps(ids))
    return ids


def build_user_message(schema, question):
    return f"数据库 schema:\n{schema}\n\n问题: {question}"


def build_prompt(tokenizer, schema, question):
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_message(schema, question)},
    ]
    return tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True, enable_thinking=False
    )


@torch.inference_mode()
def generate(model, tokenizer, prompts, batch_size, max_new_tokens, device):
    eos_ids = [tokenizer.eos_token_id, tokenizer.convert_tokens_to_ids("<|im_end|>")]
    eos_ids = sorted({i for i in eos_ids if i is not None})
    outputs = [None] * len(prompts)
    # 按长度排序减少 padding，结果仍按原下标回填
    order = sorted(range(len(prompts)), key=lambda i: len(prompts[i]))
    for start in range(0, len(order), batch_size):
        batch_idx = order[start : start + batch_size]
        enc = tokenizer(
            [prompts[i] for i in batch_idx], return_tensors="pt", padding=True
        ).to(device)
        out = model.generate(
            **enc,
            do_sample=False,
            max_new_tokens=max_new_tokens,
            eos_token_id=eos_ids,
            pad_token_id=tokenizer.pad_token_id,
        )
        new_tokens = out[:, enc["input_ids"].shape[1] :]
        texts = tokenizer.batch_decode(new_tokens, skip_special_tokens=True)
        for i, t in zip(batch_idx, texts):
            outputs[i] = t
        print(f"  generated {min(start + batch_size, len(order))}/{len(order)}", flush=True)
    return outputs


def extract_sql(raw):
    """返回 (sql 或 None, 是否来自代码块)。"""
    for pattern, fenced in ((FENCED_RE, True), (UNCLOSED_RE, True), (BARE_RE, False)):
        m = pattern.search(raw)
        if m:
            sql = m.group(1).strip().rstrip(";").strip()
            if sql:
                return sql, fenced
    return None, False


def run_sql(db_id, sql):
    """返回 (rows, error)。每次独立连接，只读，超时中断。"""
    conn = connect_ro(db_id)
    deadline = time.monotonic() + SQL_TIMEOUT_S

    def on_progress():
        return 1 if time.monotonic() > deadline else 0

    conn.set_progress_handler(on_progress, 10000)
    try:
        return conn.execute(sql).fetchall(), None
    except Exception as e:
        msg = str(e)
        if "interrupted" in msg.lower():
            msg = f"timeout after {SQL_TIMEOUT_S}s"
        return None, f"{type(e).__name__}: {msg}"
    finally:
        conn.close()


def norm_value(v):
    if isinstance(v, (int, float)):
        return round(float(v), 6)
    return v


def norm_rows(rows):
    return [tuple(norm_value(v) for v in row) for row in rows]


def same_result(pred_rows, gold_rows, ordered):
    pred, gold = norm_rows(pred_rows), norm_rows(gold_rows)
    if ordered:
        return pred == gold
    return Counter(pred) == Counter(gold)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="Qwen/Qwen3.5-0.8B")
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--batch-size", type=int, default=8)
    ap.add_argument("--out", default=str(ROOT / "logs" / "errors.jsonl"))
    ap.add_argument("--summary", default=str(ROOT / "logs" / "eval_summary.json"))
    ap.add_argument("--max-new-tokens", type=int, default=256)
    ap.add_argument("--dtype", default="float16", choices=["float16", "bfloat16", "float32"])
    args = ap.parse_args()

    dev = json.loads((SPIDER_DIR / "dev.json").read_text())
    ids = load_ids(dev)[: args.n]
    items = [(i, dev[i]) for i in ids]

    device = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")
    dtype = getattr(torch, args.dtype)
    print(f"[1] Loading {args.model} on {device} ({args.dtype})...")
    tokenizer = AutoTokenizer.from_pretrained(args.model, padding_side="left")
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(args.model, dtype=dtype).to(device).eval()

    prompts = [
        build_prompt(tokenizer, get_schema(ex["db_id"]), ex["question"]) for _, ex in items
    ]

    print(f"[2] Generating {len(prompts)} samples (batch={args.batch_size})...")
    t0 = time.time()
    raws = generate(model, tokenizer, prompts, args.batch_size, args.max_new_tokens, device)
    gen_seconds = time.time() - t0

    print("[3] Executing and comparing...")
    n_format = n_exec = n_correct = 0
    per_db = defaultdict(lambda: [0, 0])
    errors = []
    for (idx, ex), raw in zip(items, raws):
        db_id = ex["db_id"]
        gold_sql = ex["query"]
        pred_sql, fenced = extract_sql(raw)
        record = {
            "idx": idx,
            "db_id": db_id,
            "question": ex["question"],
            "gold_sql": gold_sql,
            "pred_sql": pred_sql,
            "raw_output": raw,
            "used_code_block": fenced,
            "error_type_hint": None,
            "exec_error": None,
        }
        per_db[db_id][1] += 1

        if pred_sql is None:
            record["error_type_hint"] = "no_sql"
            errors.append(record)
            continue
        n_format += 1

        pred_rows, pred_err = run_sql(db_id, pred_sql)
        if pred_err:
            record["error_type_hint"] = "exec_error"
            record["exec_error"] = pred_err
            errors.append(record)
            continue
        n_exec += 1

        gold_rows, gold_err = run_sql(db_id, gold_sql)
        if gold_err:
            record["error_type_hint"] = "wrong_result"
            record["exec_error"] = f"gold failed: {gold_err}"
            errors.append(record)
            continue

        if same_result(pred_rows, gold_rows, bool(ORDER_BY_RE.search(gold_sql))):
            n_correct += 1
            per_db[db_id][0] += 1
        else:
            record["error_type_hint"] = "wrong_result"
            errors.append(record)

    n = len(items)
    metrics = {
        "format_ok_rate": n_format / n,
        "exec_ok_rate": n_exec / n,
        "execution_accuracy": n_correct / n,
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w") as f:
        for r in errors:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    summary = {
        "model": args.model,
        "n": n,
        "dtype": args.dtype,
        "batch_size": args.batch_size,
        **metrics,
        "gen_seconds": round(gen_seconds, 1),
    }
    summary_path = Path(args.summary)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2))

    print("\n===== Results =====")
    print(f"format_ok_rate     : {n_format}/{n} = {metrics['format_ok_rate']:.1%}")
    print(f"exec_ok_rate       : {n_exec}/{n} = {metrics['exec_ok_rate']:.1%}")
    print(f"execution_accuracy : {n_correct}/{n} = {metrics['execution_accuracy']:.1%}")
    print(f"generation time    : {gen_seconds:.1f}s")
    print("\nPer-db accuracy:")
    for db_id, (c, t) in sorted(per_db.items()):
        print(f"  {db_id:<28} {c}/{t} = {c / t:.0%}")
    print(f"\nErrors -> {out_path} ({len(errors)} rows)\nSummary -> {summary_path}")


if __name__ == "__main__":
    main()

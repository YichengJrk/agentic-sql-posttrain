"""构建无泄漏的 Spider SFT 数据（LLaMA-Factory sharegpt 格式）。

用法：
    .venv/bin/python scripts/build_sft_data.py            # 1000 条
    .venv/bin/python scripts/build_sft_data.py --no-token-check   # 不加载 tokenizer

规则：只用 train_spider.json；剔除与 dev 题面相同的题；训练库与 dev 库必须不相交；
gold SQL 必须能在只读库上执行；每个库最多 --per-db 条，再按 seed 抽样。
"""
import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_spider import SPIDER_DIR, SYSTEM_PROMPT, build_user_message, get_schema, run_sql  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "sft"


def norm_q(q):
    return " ".join(q.lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--per-db", type=int, default=8)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--max-tokens", type=int, default=2048)
    ap.add_argument("--tokenizer", default="Qwen/Qwen3.5-0.8B")
    ap.add_argument("--no-token-check", action="store_true")
    ap.add_argument("--name", default="spider_sft_1000")
    args = ap.parse_args()

    train = json.loads((SPIDER_DIR / "train_spider.json").read_text())
    dev = json.loads((SPIDER_DIR / "dev.json").read_text())

    dev_dbs = {ex["db_id"] for ex in dev}
    train_dbs = {ex["db_id"] for ex in train}
    overlap = dev_dbs & train_dbs
    assert not overlap, f"训练库与 dev 库有重叠: {sorted(overlap)}"

    dev_questions = {norm_q(ex["question"]) for ex in dev}
    report = {"train_total": len(train), "dropped_dev_question_dup": 0, "dropped_gold_error": 0,
              "gold_empty_result_kept": 0}

    candidates = defaultdict(list)
    for ex in train:
        if norm_q(ex["question"]) in dev_questions:
            report["dropped_dev_question_dup"] += 1
            continue
        rows, err = run_sql(ex["db_id"], ex["query"])
        if err:
            report["dropped_gold_error"] += 1
            continue
        if not rows:
            report["gold_empty_result_kept"] += 1
        candidates[ex["db_id"]].append(ex)

    rng = random.Random(args.seed)
    capped = []
    for db_id in sorted(candidates):
        items = candidates[db_id][:]
        rng.shuffle(items)
        capped.extend(items[: args.per_db])
    rng.shuffle(capped)
    chosen = capped[: args.n]

    tokenizer = None
    if not args.no_token_check:
        from transformers import AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(args.tokenizer)

    samples, too_long, lengths = [], 0, []
    schema_cache = {}
    for ex in chosen:
        db_id = ex["db_id"]
        if db_id not in schema_cache:
            schema_cache[db_id] = get_schema(db_id)
        user = build_user_message(schema_cache[db_id], ex["question"])
        answer = f"```sql\n{ex['query'].strip().rstrip(';').strip()}\n```"
        if tokenizer is not None:
            n_tok = len(tokenizer(SYSTEM_PROMPT + user + answer)["input_ids"])
            if n_tok > args.max_tokens:
                too_long += 1
                continue
            lengths.append(n_tok)
        samples.append({
            "system": SYSTEM_PROMPT,
            "conversations": [
                {"from": "human", "value": user},
                {"from": "gpt", "value": answer},
            ],
            "db_id": db_id,
        })

    sample_dbs = {s["db_id"] for s in samples}
    assert not (sample_dbs & dev_dbs), "SFT 样本中出现 dev 库"
    assert not any(norm_q(s["conversations"][0]["value"].split("问题: ", 1)[1]) in dev_questions
                   for s in samples), "SFT 样本中出现 dev 题面"

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / f"{args.name}.json").write_text(json.dumps(samples, ensure_ascii=False, indent=1))
    (OUT_DIR / "dataset_info.json").write_text(json.dumps({
        args.name: {
            "file_name": f"{args.name}.json",
            "formatting": "sharegpt",
            "columns": {"messages": "conversations", "system": "system"},
        }
    }, ensure_ascii=False, indent=2))

    per_db = Counter(s["db_id"] for s in samples)
    report.update({
        "seed": args.seed, "per_db_cap": args.per_db, "requested": args.n,
        "final_samples": len(samples), "dropped_too_long": too_long,
        "num_dbs": len(per_db), "max_per_db": max(per_db.values()),
        "dev_db_overlap": 0,
        "token_len": {"mean": round(sum(lengths) / len(lengths), 1), "max": max(lengths)} if lengths else None,
    })
    (OUT_DIR / "build_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

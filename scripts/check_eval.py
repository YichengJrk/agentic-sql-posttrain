"""验收 eval_spider.py 的判分逻辑本身（不加载模型，几秒钟跑完）。

用法: .venv/bin/python scripts/check_eval.py
每项检查打印 PASS / FAIL，全部 PASS 才说明评测器可信。
"""
import hashlib
import sys
import time

import eval_spider as e

DB = "flight_2"
DB_FILE = e.db_path(DB)


def md5(path):
    return hashlib.md5(path.read_bytes()).hexdigest()


def report(name, ok, detail):
    print(f"[{'PASS' if ok else 'FAIL'}] {name}\n       {detail}\n")
    return ok


results = []

# 检查 1：两条结果不同的 SQL，必须被判成"不同"
gold_rows, _ = e.run_sql(DB, "SELECT AirportCode FROM airports LIMIT 1")
pred_rows, _ = e.run_sql(DB, "SELECT AirportCode, Country FROM airports LIMIT 1")
same = e.same_result(pred_rows, gold_rows, ordered=False)
results.append(report(
    "1. 结果不同必须判错",
    same is False,
    f"gold={gold_rows} pred={pred_rows} 判定相同={same}（期望 False）",
))

# 检查 2：笛卡尔积必须在约 5 秒内被中断，而不是卡死
t = time.time()
_, err = e.run_sql(DB, "SELECT count(*) FROM airports a, airports b, airports c, airports d, airports e, airports f")
cost = time.time() - t
results.append(report(
    "2. 慢 SQL 必须超时中断",
    err is not None and "timeout" in err and cost < 8,
    f"耗时 {cost:.1f}s，返回 {err}（期望约 5s 且 timeout）",
))

# 检查 3：删/改/插都必须失败，且数据库文件内容不变
before = md5(DB_FILE)
msgs = []
all_blocked = True
for sql in ["DROP TABLE airports", "DELETE FROM airports", "INSERT INTO airports VALUES ('x','x','x','x','x')"]:
    _, err = e.run_sql(DB, sql)
    blocked = err is not None and "readonly" in err
    all_blocked &= blocked
    msgs.append(f"{sql.split()[0]} -> {err}")
unchanged = md5(DB_FILE) == before
results.append(report(
    "3. 数据库只读，写操作必须被拒绝",
    all_blocked and unchanged,
    "; ".join(msgs) + f"; 文件未改动={unchanged}",
))

# 检查 4：比对规则
cases = [
    ("重复行不能被吞掉", e.same_result([(1,), (1,)], [(1,)], False), False),
    ("没有 ORDER BY 时顺序不同应判相同", e.same_result([(2,), (1,)], [(1,), (2,)], False), True),
    ("有 ORDER BY 时顺序不同应判不同", e.same_result([(2,), (1,)], [(1,), (2,)], True), False),
]
ok4 = all(got == want for _, got, want in cases)
results.append(report(
    "4. 比对规则",
    ok4,
    "; ".join(f"{n}: 得到{g} 期望{w}" for n, g, w in cases),
))

print("全部通过，评测器可信。" if all(results) else "有检查失败，先修评测器再跑 100 题！")
sys.exit(0 if all(results) else 1)

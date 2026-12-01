"""把整板走线计划按段数拆成小批，降低 connector 单次写入压力。

用法: python -I reconcile\\split_plan_batches.py <plan.json> <max_segs_per_batch> <out_prefix>
产出: <out_prefix>00.json ... 每个批是一个合法的 plan 数组（每条线计 1，每个 via 计 2）。
"""
import json
import sys

plan_path = sys.argv[1]
max_n = int(sys.argv[2]) if len(sys.argv) > 2 else 300
prefix = sys.argv[3] if len(sys.argv) > 3 else "batch"

plan = json.load(open(plan_path, encoding="utf-8"))
# 保持原顺序（v7 已按短网优先排好），仅按成本切片
batches, cur, cost = [], [], 0
for e in plan:
    w = len(e.get("lines") or []) + 2 * len(e.get("vias") or [])
    if cur and cost + w > max_n:
        batches.append(cur)
        cur, cost = [], 0
    cur.append(e)
    cost += w
if cur:
    batches.append(cur)

for i, b in enumerate(batches):
    out = f"{prefix}{i:02d}.json"
    json.dump(b, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{out}: nets={len(b)} lines={sum(len(x.get('lines') or []) for x in b)} vias={sum(len(x.get('vias') or []) for x in b)}")
print("batches", len(batches), "total_nets", len(plan))

#!/usr/bin/env python3
"""生成"删除旧板"的精确清单 —— 只删该删的，绝不动保留板。

判定逻辑（三层）：
  1. **保留集（KEEP）**：v3 拆分方案覆盖 B04-B10；B01/B02/B03/B11/B12/B13
     不在拆分范围内，是原系统的一部分，一块都不能删。
  2. **旧拆分冗余（DELETE）**：名字带 `_N` 后缀且 N>1 的，
     以及 `B04-2A/B`、`B10-1A`、`B04-4`、`B04-6` 这类早期尝试产物。
  3. **待定（REVIEW）**：名字能对上 v3 目标但内容不符的 —— 这些将来要用，
     但现在内容是旧拆分的残留，落地新内容时会覆盖，暂不删。

用法：
  python -I reconcile/plan_cleanup.py                 # 打印清单
  python -I reconcile/plan_cleanup.py --json out.json # 落地清单
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))

# v3 拆分只覆盖这些组；其余组原样保留
SPLIT_GROUPS = ("B04", "B06", "B07", "B08", "B09", "B10")
KEEP_GROUPS = ("B01", "B02", "B03", "B11", "B12", "B13")


def load_boards(path):
    s = open(path, encoding="utf-8").read()
    i = s.find("{")
    d = json.JSONDecoder().raw_decode(s[i:])[0]
    return (d.get("result") or {}).get("boards") or []


def group_of(name):
    m = re.match(r"^(B\d+)", name)
    return m.group(1) if m else None


def suffix_num(name):
    """取 `_N` 结尾的 N（B08-3_FC1_6 -> 6；B06-4_CONV2 -> 0）。"""
    m = re.search(r"_(\d+)$", name)
    return int(m.group(1)) if m else 0


def classify(b):
    name = b["name"]
    g = group_of(name)
    # 1) 保留组：完全不碰
    if g in KEEP_GROUPS:
        return "KEEP", "原始系统板（不在 v3 拆分范围）"
    # 非 B04-B10 的其它命名（B13_LUT_REF 已覆盖，防御性兜底）
    if g not in SPLIT_GROUPS:
        return "KEEP", "非拆分组"

    n = suffix_num(name)
    # 2) 高位后缀 = 旧拆分的多余副本
    if n >= 2:
        return "DELETE", "旧拆分多余副本（后缀 _%d）" % n
    # 3) 早期尝试命名
    if re.match(r"^B04-2[AB]_|^B10-1A_", name):
        return "DELETE", "早期尝试产物（A/B 后缀）"
    # 4) 组内无后缀但组本身在 v3 里被完全替换（B04-4/B04-6 等）
    if re.match(r"^B04-[456]_", name):
        return "DELETE", "v3 方案中不存在的 B04 子板"
    return "REVIEW", "名字对得上 v3 目标，内容待落地"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--boards", default=os.path.join(ROOT, ".work", "boards.json"))
    ap.add_argument("--json")
    a = ap.parse_args()

    bs = load_boards(a.boards)
    out = {"KEEP": [], "DELETE": [], "REVIEW": []}
    for b in bs:
        k, why = classify(b)
        out[k].append({"name": b["name"], "pcb": b.get("pcbName"),
                       "pcbUuid": b.get("pcbUuid"),
                       "sch": b.get("schematicName"),
                       "schUuid": b.get("schematicUuid"), "why": why})

    for k in ("KEEP", "DELETE", "REVIEW"):
        print("\n=== %s (%d) ===" % (k, len(out[k])))
        for x in out[k]:
            print("  %-22s pcb=%-12s  %s" % (x["name"], x["pcb"], x["why"]))

    print("\n合计: 保留 %d / 删除 %d / 待定 %d  (总 %d)"
          % (len(out["KEEP"]), len(out["DELETE"]),
             len(out["REVIEW"]), len(bs)))
    if a.json:
        json.dump(out, open(a.json, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        print("-> %s" % a.json)


if __name__ == "__main__":
    main()

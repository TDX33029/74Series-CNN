#!/usr/bin/env python3
"""把 RESPLIT_V3 方案转成 gen_composition.py 需要的 partition JSON。

gen_composition.py 的 --partition 只用于两件事：
  1. 校验/取出 --board 对应子板的 members（器件位号清单）
  2. 提供 new_boards[].name / signal_nets 等元信息

V3 的权威器件清单在 RESPLIT_V3_20261128.json 的 finalBoards[].designators。
本脚本把它转成同样的 schema，一个文件覆盖全部 44 块板。

用法：
  python -I -m reconcile.gen_v3_partition
输出：
  partitions/V3_ALL_20261128.json
"""
from __future__ import annotations

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
PLAN = os.path.join(ROOT, "reports", "RESPLIT_V3_20261128.json")
OUT = os.path.join(ROOT, "partitions", "V3_ALL_20261128.json")


def main():
    plan = json.load(open(PLAN, encoding="utf-8"))

    # source board -> 该源板的全部器件（用于 gen_composition 判断 source）
    src_members = {}
    for g in plan["groups"]:
        for sb in g["subboards"]:
            src_members.setdefault(g["source"], set()).update(sb["designators"])

    new_boards = []
    for bd in plan["finalBoards"]:
        new_boards.append({
            "source": bd["source"],
            "name": bd["name"],
            "members": list(bd["designators"]),
            "signal_nets": len(bd.get("crossNets") or []),
            "headers": 1,
            "pin_nets": list(bd.get("crossNets") or []),
        })

    doc = {
        "group": "V3_ALL",
        "source_boards": sorted({g["source"] for g in plan["groups"]}),
        "headers_per_board": "exactly 1 x Conn_02x32 (64 pins): 4GND+4x5V+2VLED+54 data",
        "new_boards": new_boards,
    }

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")

    print("写入 %s" % OUT)
    print("源板 %d 块，新板 %d 块" % (len(doc["source_boards"]), len(new_boards)))
    for nb in new_boards:
        print("  %-22s src=%-16s members=%3d data=%2d"
              % (nb["name"], nb["source"], len(nb["members"]), nb["signal_nets"]))


if __name__ == "__main__":
    main()

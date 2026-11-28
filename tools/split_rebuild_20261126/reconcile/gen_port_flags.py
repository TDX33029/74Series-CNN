#!/usr/bin/env python3
"""为 V3 composition 的每个引脚生成 net_port flag，使 sch compose 能通过
net-labels 模式的"每个已连引脚必须到达同名标记"完整设计校验。

背景：
  `gen_composition.py` 只产 connectivity + placements，`wires/flags` 留空
  （见其 454 行注释「no wires/flags」）。但 `sch compose --connection-mode
  net-labels` 的验收门要求：每个已连接的物理引脚必须经真实引线到达同名标记。
  因此必须显式给出 flags。

flag 规则（对齐 plans/B04-2A_CONV1/composition_compact.json 的已通过样例）：
  * kind = net_port_bi
  * anchor = 该引脚的 {componentId, pinNumber, net}
  * pinX/pinY = 引脚坐标
  * direction: 引脚在器件 bbox 上半部 -> "up"（向上伸出），下半部 -> "down"
  * offset = 10（与样例一致，非零短线）

用法：
  python -I -m reconcile.gen_port_flags
输入：  v3_compositions_patched/<board>.json
输出：  v3_compositions_ready/<board>.json
"""
from __future__ import annotations

import glob
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
IN = os.path.join(ROOT, "v3_compositions_patched")
OUT = os.path.join(ROOT, "v3_compositions_ready")
OFFSET = 10


def main():
    os.makedirs(OUT, exist_ok=True)
    files = []
    for p in sorted(glob.glob(os.path.join(IN, "*.json"))):
        base = os.path.basename(p)
        if base.startswith("_") or os.path.getsize(p) == 0:
            continue
        try:
            with open(p, encoding="utf-8") as f:
                json.load(f)
        except Exception:
            continue
        files.append(p)

    tot_flags = 0
    for path in files:
        board = os.path.basename(path)[:-5]
        doc = json.load(open(path, encoding="utf-8"))
        for mod in doc["modules"]:
            flags = []
            for pl in mod["placements"]:
                bbox = pl.get("bbox") or {}
                midy = (float(bbox.get("minY", 0)) + float(bbox.get("maxY", 0))) / 2.0
                for pin in pl.get("pins") or []:
                    net = pin.get("net")
                    if not net:
                        continue
                    py = float(pin.get("y", 0))
                    direction = "up" if py >= midy else "down"
                    flags.append({
                        "net": net,
                        "kind": "net_port_bi",
                        "pinX": pin.get("x"),
                        "pinY": pin.get("y"),
                        "direction": direction,
                        "offset": OFFSET,
                        "anchor": {
                            "type": "pin",
                            "componentId": pl["primitiveId"],
                            "pinNumber": pin.get("number"),
                            "net": net,
                        },
                    })
            mod["flags"] = flags
            tot_flags += len(flags)

        json.dump(doc, open(os.path.join(OUT, board + ".json"), "w",
                            encoding="utf-8", newline="\n"),
                  ensure_ascii=False)
        print("  %-22s placements=%3d flags=%4d" % (board, len(mod["placements"]),
                                                    len(mod["flags"])))

    print("\n共 %d 块板，%d 个 net_port flag" % (len(files), tot_flags))


if __name__ == "__main__":
    main()

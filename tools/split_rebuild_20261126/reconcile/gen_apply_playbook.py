#!/usr/bin/env python3
"""为一块 V3 板生成 `sch apply` playbook：一次提交「放器件 + 逐脚接网络标签」。

为什么走 playbook 而不是逐条 CLI：
  * 逐条 `easyeda sch place` / `sch connect` 每板要 300+ 次进程启动 + 300+ 次
    daemon 往返，实测 EDA 在这种高频写下会崩（`connector did not respond`
    与 `a write/document transition is being verified`）。
  * `sch apply` 是单一进程内的有序队列，带 journal：
    崩溃后用 `--resume` 从断点继续，不重复已完成步骤。

为什么不用 compose / layout-plan：
  已实测两条都不可行（见 reports/LAYOUT_PLAN_CONTRACT_20261128.md）：
  * compose 的 net-labels 几何门连工程历史产物都通不过；
  * layout-plan 的 net-labels 对 28 脚 DIP 标记空间不足（数学上不可行），
    direct 模式 A* 长时间不收敛。

本方案用 `schematic.power.connect_pin` + `kind:"net_label"`：
每个已连接引脚拉一段非零短线并在末端放同名 net label，等价于手工画图的
"扇出 + 网络标签"，正是原工程大量使用的画法。

步骤形态：
  {"action":"schematic.component.place", ...}        每器件一步
  {"action":"schematic.power.connect_pin", ...}      每引脚一步

用法：
  python -I -m reconcile.gen_apply_playbook --board B04-3_CONV1-1
输出：
  v3_playbooks/<board>.json
"""
from __future__ import annotations

import argparse
import glob
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
SRC = os.path.join(ROOT, "v3_compositions_full")
OUT = os.path.join(ROOT, "v3_playbooks")
IDENT = os.path.join(ROOT, "v3_device_identity.json")
NETDIR = os.path.join(ROOT, "split_netlists_v3")

GRID = 5
COL_W = 260
ROW_H = 320
COLS = 7
START_X = 220
START_Y = 260
CONN_X = 380
CONN_Y = 700

CONN_FP = "HDR-TH_64P-P2.54-V-M-R2-C32-S2.54-2"
CONN_LIB = "0819f05c4eef4c71ace90d822a990e87"
CONN_DEV = "0b58c6d6f14741e481378bf157344802"


def snap(v):
    return int(round(float(v) / GRID) * GRID)


def netlist_parttypes(board):
    p = os.path.join(NETDIR, board + ".txt")
    out = {}
    if not os.path.isfile(p):
        return out
    import re
    t = open(p, encoding="utf-8", errors="replace").read()
    for m in re.finditer(
            r"\[\nDESIGNATOR\n(.+?)\nFOOTPRINT\n(.+?)\nPARTTYPE\n(.+?)\n", t):
        out[m.group(1).strip()] = (m.group(3).strip(), m.group(2).strip())
    return out


def pick_offset(pin_count):
    """给引线挑一个非零 offset，避开 10 倍数（DIP 引脚间距 10）。"""
    return 25 if pin_count % 2 else 15


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    a = ap.parse_args()

    os.makedirs(OUT, exist_ok=True)
    ident = json.load(open(IDENT, encoding="utf-8"))
    doc = json.load(open(os.path.join(SRC, a.board + ".json"), encoding="utf-8"))
    mm = doc["modules"][0]
    ref2pf = netlist_parttypes(a.board)

    steps = []
    # 记录每个器件最终落点，用于后续 connect 步骤的坐标无关性（connect_pin
    # 用 "REF:PIN" 定位引脚，不需要坐标）
    idx = 0
    for pl in mm["placements"]:
        ref = pl["designator"]
        dev = (pl.get("device") or {})
        du = dev.get("deviceUuid") or ""
        lu = dev.get("libraryUuid") or CONN_LIB
        pf = (pl.get("footprintRef") or {}).get("name") or ""
        if not pf:
            pf = (ref2pf.get(ref) or ("", ""))[1]

        if ref.startswith("J_") or pf == CONN_FP:
            du = CONN_DEV
            lu = CONN_LIB
        if len(du) != 32:
            hit = None
            pt = (ref2pf.get(ref) or ("", ""))[0]
            if pt:
                hit = ident.get("%s|%s" % (pt, pf))
            if not hit:
                cands = [v for k, v in ident.items() if k.endswith("|" + pf)]
                if len({c["deviceUuid"] for c in cands}) == 1:
                    hit = cands[0]
            if not hit:
                print("!! %s 无法解析库身份（PARTTYPE=%s FP=%s），跳过" % (ref, pt, pf))
                continue
            du = hit["deviceUuid"]
            lu = hit["libraryUuid"]

        if ref.startswith("J_"):
            x, y = CONN_X, CONN_Y
        else:
            x = START_X + (idx % COLS) * COL_W
            y = START_Y + (idx // COLS) * ROW_H
            idx += 1
        steps.append({
            "id": "place-%s" % ref,
            "action": "schematic.component.place",
            "payload": {"libraryUuid": lu, "uuid": du,
                        "x": snap(x), "y": snap(y),
                        "rotation": 0, "designator": ref},
        })

    n_conn = 0
    for pl in mm["placements"]:
        ref = pl["designator"]
        pins = pl.get("pins") or []
        for i, p in enumerate(pins):
            net = p.get("net")
            if not net:
                continue
            kind = "net_label"
            steps.append({
                "id": "conn-%s-%s" % (ref, p["number"]),
                "action": "schematic.power.connect_pin",
                "payload": {"pin": "%s:%s" % (ref, p["number"]),
                            "kind": kind, "net": net},
            })
            n_conn += 1

    play = {
        "version": 1,
        "meta": {"name": "V3 rebuild %s" % a.board, "project": "74CNN-BRD"},
        "steps": steps,
    }
    path = os.path.join(OUT, a.board + ".json")
    json.dump(play, open(path, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    print("%-22s place=%3d connect=%4d total=%4d -> %s"
          % (a.board, len(steps) - n_conn, n_conn, len(steps), path))


if __name__ == "__main__":
    main()

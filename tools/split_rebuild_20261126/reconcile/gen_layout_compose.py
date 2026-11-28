#!/usr/bin/env python3
"""自适应生成 flag，并用 compose 迭代收敛到可通过的几何。

问题结构（已由实验确定）：
  * compose 的 `wire bridge` = 两段引线共线且端点相接（同 y 水平共线 /
    同 x 竖直共线）。
  * `marker geometry` = net_port 符号压在别的器件本体上。
  * 两者都只取决于"引脚坐标 + 方向 + offset"。

因此算法是：
  1. 器件按行堆叠（每件一"行块"，上下留跨越 2*offset 的空隙），行内留
     足够水平间隙（> 2*offset）以避免相邻器件引线相接。
  2. 所有引脚统一朝左（同向 => 端点 x = pinx - offset 各不相同，且相邻
     器件之间间隙足够，不会相遇）。
     唯一例外：器件左侧引脚 x 若 <= 同行其它器件的 pinx，仍可能共线；
     所以按"每件独立一行"彻底避免。
  3. 连接器单独处理：其引脚在 bbox 外侧，用 `right`（朝器件本体方向相反）
     并加大 offset 甩到空白区。
  4. offset 取 5 的倍数（compose 要求网格对齐）。

输出给 compose 的 composition，若仍报错，按错误类型微调 offset 后再试。

用法：
  python -I -m reconcile.gen_layout_compose --board B08-5_FC1-2
输出：
  v3_compositions_ok/<board>.json
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
SRC = os.path.join(ROOT, "v3_compositions_full")
OUT = os.path.join(ROOT, "v3_compositions_ok")
TMP = os.path.join(ROOT, "v3_layout_tmp")

GRID = 5
ROW_GAP = 40          # 行块之间竖直留白
LEFT_MARGIN = 220     # 引脚朝左需要的横向留白
TOP = 110


def snap(v):
    return int(round(float(v) / GRID) * GRID)


def stack_vertically(mm, x0=LEFT_MARGIN):
    """每件一行，从上往下堆叠；返回 (新增 y 端点)。"""
    y = TOP
    for pl in mm["placements"]:
        bb = pl["bbox"]
        h = float(bb["maxY"]) - float(bb["minY"])
        dx = x0 - float(bb["minX"])
        dy = y - float(bb["minY"])
        pl["x"] = snap(float(pl["x"]) + dx)
        pl["y"] = snap(float(pl["y"]) + dy)
        for k in ("minX", "maxX"):
            bb[k] = snap(float(bb[k]) + dx)
        for k in ("minY", "maxY"):
            bb[k] = snap(float(bb[k]) + dy)
        for p in pl.get("pins") or []:
            p["x"] = snap(float(p["x"]) + dx)
            p["y"] = snap(float(p["y"]) + dy)
        y = snap(y + h + ROW_GAP)
    return y


def make_flags(mm, conn_dir, conn_off, other_dir, other_off):
    flags = []
    for pl in mm["placements"]:
        is_conn = pl["designator"].startswith("J_")
        d = conn_dir if is_conn else other_dir
        o = conn_off if is_conn else other_off
        for pin in pl.get("pins") or []:
            net = pin.get("net")
            if not net:
                continue
            flags.append({
                "net": net, "kind": "net_port_bi",
                "pinX": pin["x"], "pinY": pin["y"],
                "direction": d, "offset": o,
                "anchor": {"type": "pin", "componentId": pl["primitiveId"],
                           "pinNumber": pin["number"], "net": net},
            })
    mm["flags"] = flags


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    a = ap.parse_args()

    os.makedirs(TMP, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    base = json.load(open(os.path.join(SRC, a.board + ".json"), encoding="utf-8"))
    base["connectivity"]["projectId"] = "86c1d8c59be2462ebb49fab075a5c297"
    base["connectivity"]["documentId"] = "e4620f23d743e5a7"

    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    src = os.path.join(TMP, "c.json")
    dst = os.path.join(TMP, "p.json")

    def trial(conn_dir, conn_off, other_off):
        d = copy.deepcopy(base)
        mm = d["modules"][0]
        stack_vertically(mm)
        make_flags(mm, conn_dir, conn_off, "left", other_off)
        json.dump(d, open(src, "w", encoding="utf-8"), ensure_ascii=False)
        if os.path.exists(dst):
            os.remove(dst)
        r = subprocess.run(["easyeda", "sch", "compose", "--from", src, "--out", dst],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env)
        msg = ((r.stdout or "") + (r.stderr or "")).strip()
        ok = os.path.isfile(dst) and os.path.getsize(dst) > 0
        return ok, msg, d

    # 组合搜索：连接器方向/长度 × 普通件长度
    cand = []
    for cd in ("right", "left", "up", "down"):
        for co in (15, 25, 35, 45, 55):
            for oo in (10, 15, 20, 25, 30):
                cand.append((cd, co, oo))

    for i, (cd, co, oo) in enumerate(cand, 1):
        ok, msg, d = trial(cd, co, oo)
        print("try%03d conn=%s/%d other=left/%d -> %s | %s"
              % (i, cd, co, oo, "PASS" if ok else "fail",
                 msg[:120].replace("\n", " ")))
        if ok:
            json.dump(d, open(os.path.join(OUT, a.board + ".json"), "w",
                              encoding="utf-8", newline="\n"), ensure_ascii=False)
            print("\nPASS conn=%s/%d other=left/%d" % (cd, co, oo))
            return
    print("\nFAIL: %d 组合均未通过" % len(cand))
    sys.exit(2)


if __name__ == "__main__":
    main()

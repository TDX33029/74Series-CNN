#!/usr/bin/env python3
"""把规划器的装箱坐标搬到 PCB —— 这是唯一正确的 PCB 布局来源。

为什么不用原理图坐标：
  原理图布局是给人看的（器件间距 200~300 单位 = 2000~3000 mil），
  ×10 后是 12000×16400 mil，比板框（3937×3228）大 3~7 倍。
  PCB 必须用「按真实封装尺寸装箱」的坐标，即 B04_plan_v7.json 的 place。

坐标来源：
  B04_plan_v7.json  每板的 place: [{u: 单元号, x, y, w, h}]，单位 mil
  B04_build.json    每板 front/back: [{ref, u: 单元号, ...}]
  → 用单元号 u 把 place 坐标和器件位号对上

PCB 坐标：板框左下角 (0,0)，y 轴向上。
规划坐标：原点在左上角，y 向下。所以要 y 翻转。

用法：
  python -I reconcile/pcb_place.py --board 1 --window <id> --dry-run
  python -I reconcile/pcb_place.py --board 1 --window <id>
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")

BOARD_W = 3937      # 100mm
BOARD_H = 3228      # 82mm
EDGE = 40           # 板边留白
MARGIN_X = (BOARD_W - 3773) // 2     # 水平居中
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def cli(args, timeout=600):
    r = subprocess.run(["easyeda"] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV, timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def parse_json(t):
    i = t.find("{")
    if i < 0:
        return None
    depth = 0
    for j in range(i, len(t)):
        if t[j] == "{":
            depth += 1
        elif t[j] == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(t[i:j + 1])
                except Exception:
                    return None
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, required=True)
    ap.add_argument("--window", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--conn-only", action="store_true",
                    help="只摆 4 个连接器（贴板边上/下缘）")
    a = ap.parse_args()

    boards = json.load(open(os.path.join(AUTH, "b04a_boards.json"), encoding="utf-8"))
    pcb = boards["B04A-%d_CONV1" % a.board]["p"]

    plan = json.load(open(os.path.join(AUTH, "B04_plan_v7.json"), encoding="utf-8"))
    build = json.load(open(os.path.join(AUTH, "B04_build.json"), encoding="utf-8"))
    pbd = plan["boards"][a.board - 1]
    bbd = build["boards"][a.board - 1]

    # 单元号 -> place 坐标
    upos = {q["u"]: q for q in pbd["place"]}
    ys = [q["y"] + q["h"] for q in pbd["place"]]
    content_h = max(ys) if ys else 0
    xs = [q["x"] + q["w"] for q in pbd["place"]]
    content_w = max(xs) if xs else 0

    # 内容在板上的纵向位置：顶部和底部各留 430 mil 给连接器（390 + 余量）
    CONN_H = 390
    conn_zone = CONN_H + 45
    top_zone = conn_zone
    bot_zone = conn_zone
    avail_h = BOARD_H - top_zone - bot_zone
    if content_h > avail_h:
        print("!! 内容高 %d > 可用 %d，会溢出" % (content_h, avail_h))
    y0 = bot_zone + max(0, (avail_h - content_h) // 2)
    x0 = MARGIN_X

    targets = {}
    # 同一单元（LED 组）里会有 1 个正面件 + 2~3 个背面件，共用一个 place
    # 坐标。必须展开成小簇，否则 Q/R 会和 LED 完全重叠。
    # 做法：LED 本身在簇中心，Q/R 在它周围按背面件的固定偏移摆开。
    # 簇内布局：LED 是 290x120、Q 是 124x126、R0402 是 80x45，
    # 间距必须大于最大尺寸才能不重叠。LED 组在 PCB 上排成 2x2 小方块。
    CLUSTER = {
        "led":   (0, 0),        #  290x120
        "rled":  (0, 260),      #  80x45，在 LED 上方
        "q":     (-260, 0),     #  124x126，在 LED 左侧
        "rbase": (0, -260),     #  80x45，在 LED 下方
        "extra": (-260, -260),
    }
    seen_u = {}
    for x in bbd["front"] + bbd["back"]:
        u = x.get("u")
        q = upos.get(u)
        if not q:
            continue
        seen_u.setdefault(u, []).append(x)

    for u, lst in seen_u.items():
        q = upos[u]
        cx0 = x0 + q["x"] + q["w"] // 2
        cy0 = y0 + q["y"] + q["h"] // 2
        # 按 kind 分配簇内偏移
        slots = ["led", "rled", "q", "rbase", "extra"]
        k = 0
        for x in lst:
            kind = x.get("kind")
            if kind == "LED":
                s = "led"
            elif kind == "Q":
                s = "q"
            elif kind == "R":
                # 第一个 R 当 rled，第二个当 rbase，多余给 extra
                used = [y.get("_slot") for y in lst if y.get("_slot")]
                s = "rled" if "rled" not in used else (
                    "rbase" if "rbase" not in used else "extra")
            else:
                s = "led"
            x["_slot"] = s
        for x in lst:
            s = x.get("_slot") or "led"
            dx, dy = CLUSTER.get(s, (0, 0))
            px = cx0 + dx
            py = BOARD_H - (cy0 + dy)
            px = max(EDGE, min(BOARD_W - EDGE, px))
            py = max(EDGE, min(BOARD_H - EDGE, py))
            targets[x["ref"]] = (int(px), int(py))

    # 不在任何 place 单元里的器件（孤儿背面件），按顺序排到内容区右下角空位
    orphans = [x for x in bbd["front"] + bbd["back"]
               if x["ref"] not in targets]
    if orphans:
        ox = BOARD_W - EDGE - 200
        oy = BOARD_H - top_zone - 300
        for i, x in enumerate(orphans):
            px = ox - (i % 3) * 320
            py = oy - (i // 3) * 300
            targets[x["ref"]] = (int(max(EDGE, px)), int(max(bot_zone, py)))
        print("      孤儿件 %d 个另行安置" % len(orphans))

    print("板%d  规划内容 %dx%d  mil" % (a.board, content_w, content_h))
    print("      板上可用 %dx%d  内容原点 (%d,%d)"
          % (BOARD_W - EDGE * 2, avail_h, x0, y0))
    print("      连接器区: 上 %d  下 %d" % (top_zone, bot_zone))
    print("      器件 %d 个" % len(targets))

    # 连接器位置 —— 用户的架构（必须严格遵循）：
    #   4 个连接器分置正反两面，每面两个，同面上下各一个。
    #   正反同一物理位置成对，叠板时面对面 / 背对背都能咬合。
    #   连接器封装 3005x390 mil 横放，板宽 3937 放得下；
    #   同面上下各一个只占 780 mil 高，板高 3228 完全够。
    #   J1/J2 = 向上接缝（J1 正面、J2 背面，同 x 同 y）
    #   J3/J4 = 向下接缝（J3 正面、J4 背面，同 x 同 y）
    cx = BOARD_W // 2
    y_top = BOARD_H - 40 - 195      # 顶边内侧
    y_bot = 40 + 195                # 底边内侧
    conns = {
        "J1": (cx, y_top, "top"),
        "J2": (cx, y_top, "bottom"),
        "J3": (cx, y_bot, "top"),
        "J4": (cx, y_bot, "bottom"),
    }
    print("      连接器（正反成对）:")
    for k, (x, y, ly) in conns.items():
        print("        %s (%d,%d) layer=%s" % (k, x, y, ly))

    # ---- 当前 PCB ----
    rc, out = cli(["pcb", "list", "--window", a.window, "--doc", pcb])
    d = parse_json(out)
    comps = (d or {}).get("result", {}).get("components") or []
    byref = {c["designator"]: c for c in comps}
    print("      PCB 现有 %d 个器件" % len(comps))
    print()

    todo = dict(conns) if a.conn_only else {**{k: (v[0], v[1], "top")
                                              for k, v in targets.items()}, **conns}
    ok = fail = 0
    for ref in sorted(todo):
        val = todo[ref]
        x, y = val[0], val[1]
        layer = val[2] if len(val) > 2 else "top"
        c = byref.get(ref)
        if not c:
            print("  !! PCB 无 %s" % ref)
            fail += 1
            continue
        if a.dry_run:
            print("  %-8s -> (%5d,%5d) layer=%s" % (ref, x, y, layer))
            ok += 1
            continue
        # 连接器要分正反面；普通器件一律正面
        cur_layer = c.get("layer")
        want_layer = 1 if layer == "top" else 2
        if cur_layer != want_layer:
            rc0, o0 = cli(["pcb", "modify", "--window", a.window, "--doc", pcb,
                           "--id", c["primitiveId"], "--patch",
                           json.dumps({"layer": want_layer})], timeout=180)
            if rc0 != 0:
                print("  !! %s 设层失败 %s" % (ref, o0[-140:]))
        rc2, o2 = cli(["pcb", "modify", "--window", a.window, "--doc", pcb,
                       "--id", c["primitiveId"], "--center",
                       "--x", str(x), "--y", str(y)], timeout=180)
        if rc2 == 0:
            ok += 1
        else:
            fail += 1
            print("  !! %s 失败 %s" % (ref, o2[-140:]))

    print()
    print("摆放 %d 成功 / %d 失败%s" % (ok, fail, "（dry-run）" if a.dry_run else ""))
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""把一块板的权威网表 + 封装几何 组装成可布线的板级模型。

数据来源全部离线：
  split_netlists_v3/<board>.txt   PROTEL 网表（器件 + 封装 + 网络）
  pcbgeom/footprints.py           封装名 -> 真实尺寸/引脚坐标

输出 PCB 的**关键约束**（用户给定）：
  板框  82mm (Y) × 100mm (X) = 8200 mm²，再扣排针占地 -> 实际可用 ~95×82
  正面  芯片 + LED
  背面  LED 模块附属的三极管(S8050) 与电阻(R0402)
  排针  贴最左侧，竖排，占用一条窄带

用法：
  python -I -m pcbgeom.board --board B08-5_FC1-2
  python -I -m pcbgeom.board --all --json out.json
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
NETDIR = os.path.join(ROOT, "split_netlists_v3")

sys.path.insert(0, HERE)                                      # noqa: E402
from footprints import parse as parse_fp, DEFAULT              # noqa: E402

# 板框与可用区（mm）
BOARD_X = 100.0
BOARD_Y = 82.0
# 排针：64 脚 2×32，贴最左，长 32*2.54 = 81.3mm 竖排
HDR_BAND = 8.0          # 排针占用的 X 向宽度（含禁布区）

# 工艺（嘉立创 6 层 1.6mm 常规工艺，最保守档）
TRACK_W = 0.20          # 信号线宽
TRACK_CLR = 0.20        # 线-线间距
VIA_D = 0.45            # 过孔外径
VIA_DRILL = 0.25
PAD_CLR = 0.25          # 焊盘周边间距
ANNULAR = 0.15


class Node:
    """一个器件实例。"""

    __slots__ = ("ref", "parttype", "fp", "side", "x", "y", "rot",
                 "pins")

    def __init__(self, ref, parttype, fp, side="front"):
        self.ref = ref
        self.parttype = parttype
        self.fp = fp
        self.side = side
        self.x = 0.0
        self.y = 0.0
        self.rot = 0          # 0/90/180/270
        self.pins = {}        # pin -> (abs_x, abs_y)

    def pin_xy(self, n):
        dx, dy = self.fp.pins
        return self.pins.get(str(n))

    def place(self, x, y, rot=0):
        self.x, self.y, self.rot = x, y, rot
        self.pins = {}
        r = rot % 360
        for num, dx, dy in self.fp.pin_list():
            if r == 0:
                ax, ay = dx, dy
            elif r == 90:
                ax, ay = -dy, dx
            elif r == 180:
                ax, ay = -dx, -dy
            else:
                ax, ay = dy, -dx
            self.pins[str(num)] = (x + ax, y + ay)


def _fp_pin_list(self):
    return self.pins if isinstance(self.pins, list) else []


def load_netlist(path):
    """解析 PROTEL 网表 -> ({ref: (parttype, footprint)}, [ (netname, [(ref,pin)]) ])"""
    t = open(path, encoding="utf-8", errors="replace").read()
    devs = {}
    for m in re.finditer(
            r"\[\nDESIGNATOR\n(.+?)\nFOOTPRINT\n(.+?)\nPARTTYPE\n(.+?)\n", t):
        devs[m.group(1).strip()] = (m.group(3).strip(), m.group(2).strip())
    nets = []
    # 网块格式： "(\n<netname>\n<REF-PIN> <PARTTYPE-PIN>\n...\n)\n"
    # 必须用非贪婪 + 明确的 ")\n" 收尾，否则会把后续网块一起吞进来。
    for m in re.finditer(r"\(\n([^\n()]+)\n((?:[^\n()]+\n)*?)\)\n", t):
        name = m.group(1).strip()
        members = []
        for line in m.group(2).split("\n"):
            parts = line.strip().split()
            if not parts:
                continue
            rp = parts[0]
            if "-" not in rp:
                continue
            ref, pin = rp.rsplit("-", 1)
            members.append((ref, pin))
        if members:
            nets.append((name, members))
    return devs, nets


def classify(ref, parttype, fp):
    """决定器件在正面还是背面。

    用户要求：所有 LED 和芯片在正面；LED 模块附属的三极管和电阻在背面。
    判据（不靠位号猜，靠封装 + 是否属于 LED 模块）：
      * DIP/PDIP 芯片       -> 正面
      * LED（LED-TH）       -> 正面
      * 排针 HDR            -> 正面（贴最左）
      * SOT-23 (S8050)      -> 背面
      * R0402               -> 背面
    """
    k = fp.kind if fp else "unknown"
    if k in ("dip", "led", "hdr"):
        return "front"
    if k in ("sot23", "chip2"):
        return "back"
    return "front"


def build(board, netdir=NETDIR):
    p = os.path.join(netdir, board + ".txt")
    if not os.path.isfile(p):
        return None
    devs, nets = load_netlist(p)
    nodes = {}
    for ref, (pt, pfname) in devs.items():
        fp = parse_fp(pfname)
        side = classify(ref, pt, fp)
        nodes[ref] = Node(ref, pt, fp, side)

    # 网络：只保留本板内的连接；单脚网（NC_*）丢弃
    netlist = []
    for name, members in nets:
        mem = [(r, pn) for r, pn in members if r in nodes]
        if len(mem) < 2:
            continue
        netlist.append({"name": name, "pins": mem})

    # 算面积占用
    area_front = sum(n.fp.body_l * n.fp.body_w for n in nodes.values()
                     if n.side == "front" and n.fp)
    area_back = sum(n.fp.body_l * n.fp.body_w for n in nodes.values()
                    if n.side == "back" and n.fp)
    hdr = [n for n in nodes.values() if n.fp and n.fp.kind == "hdr"]
    usable = (BOARD_X - HDR_BAND) * BOARD_Y

    return {
        "board": board,
        "nodes": nodes,
        "nets": netlist,
        "stats": {
            "devs": len(nodes),
            "nets": len(netlist),
            "pins_total": sum(len(v) for _, v in
                              ((k, m) for k, m in netlist)),
            "front_devs": sum(1 for n in nodes.values() if n.side == "front"),
            "back_devs": sum(1 for n in nodes.values() if n.side == "back"),
            "area_front_mm2": round(area_front, 1),
            "area_back_mm2": round(area_back, 1),
            "usable_mm2": round(usable, 1),
            "fill_front": round(area_front / usable, 3),
            "fill_back": round(area_back / usable, 3),
            "biggest": max((n.fp.body_l * n.fp.body_w for n in nodes.values()
                            if n.fp), default=0),
        },
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args()

    if a.board:
        boards = [a.board]
    else:
        boards = [os.path.splitext(os.path.basename(p))[0]
                  for p in sorted(glob.glob(os.path.join(NETDIR, "*.txt")))]
    rows = []
    outj = {}
    for b in boards:
        m = build(b)
        if not m:
            print("!! %s 无网表" % b)
            continue
        s = m["stats"]
        rows.append((b, s))
        outj[b] = s
    rows.sort(key=lambda r: -r[1]["fill_front"])
    print("%-22s %5s %5s %6s %6s %7s %7s" %
          ("board", "devs", "nets", "front", "back", "fillF", "fillB"))
    for b, s in rows:
        print("%-22s %5d %5d %6d %6d %7.1f%% %6.1f%%"
              % (b, s["devs"], s["nets"], s["front_devs"], s["back_devs"],
                 s["fill_front"] * 100, s["fill_back"] * 100))
    if a.json:
        json.dump(outj, open(a.json, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print("\n-> %s" % a.json)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""对 .epru 提取出的**原始板**直接跑六层布线验证 —— 判定到底要不要拆。

为什么必须先做这一步：
  之前 v3 方案是"机械对半拆"，44 片板全部布通。但那不代表原始板布不通 ——
  也可能原始板本来就能布下，根本不需要拆。

  判据很简单：把原始板的真实网表直接喂给布线器。
    布通  => 这块板不用拆
    布不通 => 才知道必须拆，且能算出至少要拆几片

数据来源全是离线提取的真实数据（PAD_NET），不是估算。

用法：
  python -I reconcile/route_originals.py --netlists ../BACKUP/netlists_epru
  python -I reconcile/route_originals.py --netlists ... --board 69883b70d43d1c78
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "pcbgeom"))

from board import BOARD_X, BOARD_Y, HDR_BAND            # noqa: E402
import router as R                                      # noqa: E402
from footprints import parse as parse_fp                # noqa: E402

# epru 里 COMPONENT 的 partId 指向库器件；封装名要从别处拿。
# 这里用保守默认：按引脚数猜封装（多数是 DIP）。
DIP_BY_PINS = {14: "DIP-14_L19.2-W6.6-P2.54-LS7.6-BL",
               16: "DIP-16_L19.2-W6.6-P2.54-LS7.6-BL",
               20: "PDIP-20_L25.4-W6.4-P2.54-LS7.6-BL",
               28: "PDIP-28_L37.0-W13.5-P2.54-LS15.6-BL",
               8: "DIP-8_L9.2-W6.4-P2.54-LS7.6-BL",
               2: "R0402",
               3: "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR",
               64: "HDR-TH_64P-P2.54-V-M-R2-C32-S2.54-2"}


class Node:
    """最小器件模型（与 pcbgeom.board.Node 接口一致）。"""

    def __init__(self, ref, fp, side="front"):
        self.ref = ref
        self.parttype = ""
        self.fp = fp
        self.side = side
        self.x = self.y = 0.0
        self.rot = 0
        self.pins = {}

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


def build_model(path):
    """从 epru_netlist 输出构造布线模型。"""
    d = json.load(open(path, encoding="utf-8"))
    comps = d["comps"]           # {instanceId: {partId,x,y,rotation}}
    nets = d["nets"]             # {netId: ["comp-pin", ...]}

    # 每个实例的引脚数 = 它出现过的最大脚号
    pinmax = {}
    for net, members in nets.items():
        for m in members:
            cid, pin = m.rsplit("-", 1)
            try:
                n = int(pin)
            except ValueError:
                n = 0
            pinmax[cid] = max(pinmax.get(cid, 0), n)

    nodes = {}
    for cid, meta in comps.items():
        npins = pinmax.get(cid, 2)
        fpname = DIP_BY_PINS.get(npins)
        if not fpname:
            # 未知引脚数：取最接近的标准封装
            cand = min(DIP_BY_PINS, key=lambda k: abs(k - npins))
            fpname = DIP_BY_PINS[cand]
        fp = parse_fp(fpname)
        # 分类：2 脚片式 / SOT-23 放背面，其余正面
        side = "back" if fp.kind in ("chip2", "sot23") else "front"
        nodes[cid] = Node(cid, fp, side)

    netlist = []
    for net, members in nets.items():
        mem = []
        for m in members:
            cid, pin = m.rsplit("-", 1)
            if cid in nodes:
                mem.append((cid, pin))
        if len(mem) >= 2:
            netlist.append({"name": net, "pins": mem})

    area_front = sum(n.fp.body_l * n.fp.body_w for n in nodes.values()
                     if n.side == "front")
    area_back = sum(n.fp.body_l * n.fp.body_w for n in nodes.values()
                    if n.side == "back")
    usable = (BOARD_X - HDR_BAND) * BOARD_Y
    return {
        "board": d["uuid"],
        "nodes": nodes,
        "nets": netlist,
        "stats": {"devs": len(nodes), "nets": len(netlist),
                  "fill_front": area_front / usable,
                  "fill_back": area_back / usable},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--netlists", required=True)
    ap.add_argument("--board")
    ap.add_argument("--iters", type=int, default=14)
    ap.add_argument("--budget", type=float, default=200.0)
    ap.add_argument("--json")
    a = ap.parse_args()

    fs = sorted(f for f in os.listdir(a.netlists) if f.endswith(".json")
                and not f.startswith("_"))
    if a.board:
        fs = [f for f in fs if f.startswith(a.board)]

    jl = os.path.join(a.netlists, "_route_results.jsonl")
    done = {}
    if os.path.isfile(jl):
        for line in open(jl, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
                done[r["board"]] = r
            except Exception:
                pass

    out = {}
    print("%-18s %5s %5s %5s %7s %8s %s"
          % ("pcbUuid", "devs", "jobs", "ok", "rate", "overlap", "verdict"))
    for f in fs:
        uuid = f[:-5]
        if uuid in done:
            r = done[uuid]
        else:
            m = build_model(os.path.join(a.netlists, f))
            r = R.route_board(m, iters=a.iters, budget_s=a.budget)
            r["board"] = uuid
            r["fill_front"] = m["stats"]["fill_front"]
            with open(jl, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        out[uuid] = r
        print("%-18s %5d %5d %5d %6.1f%% %8d %s"
              % (uuid, r["devs"], r["jobs"], r["routed"],
                 100.0 * r["routed"] / max(1, r["jobs"]),
                 r["overlap"],
                 "OK 不用拆" if r["ok"] else "需拆"))
        sys.stdout.flush()

    nok = sum(1 for r in out.values() if r["ok"])
    print("\n%d/%d 块原始板能直接布通（不需要拆分）" % (nok, len(out)))
    if a.json:
        json.dump(out, open(a.json, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()

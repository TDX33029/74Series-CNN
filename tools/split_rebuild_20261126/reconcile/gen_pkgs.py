#!/usr/bin/env python3
"""按 `.work/auth/B04_alloc.json` 生成每张新板的完整数据包。

每包含：
  devices   : IC + 随行 LED/Q/R，带真实器件身份（deviceUuid/libraryUuid/footprint）
  nets      : 本板内部网（全部成员在本板）
  cross_nets: 需要上连接器的网（跨板网 + 原背板网），按连接器脚位分配
  conn_pins : 64 脚 -> 网名（1-4 GND, 5-8 +5V, 9-10 +VLED, 11-64 信号）

引脚分配沿用原板规则（pin1-4 GND / 5-8 +5V / 9-10 +VLED / 11-64 信号），
这样背板线序与原板保持兼容。
"""
from __future__ import annotations

import collections
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(ROOT, ".work", "auth", "B04_model.json")
ALLOC = os.path.join(ROOT, ".work", "auth", "B04_alloc.json")
OUTDIR = os.path.join(ROOT, ".work", "auth", "pkgs")

PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}
CONN_PWR = {1: "GND", 2: "GND", 3: "GND", 4: "GND",
            5: "+5V", 6: "+5V", 7: "+5V", 8: "+5V",
            9: "+VLED", 10: "+VLED"}


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def main():
    M = json.load(open(MODEL, encoding="utf-8"))
    A = json.load(open(ALLOC, encoding="utf-8"))
    dev, own, dp, nets = M["devices"], M["owner"], M["dev_pins"], M["nets"]

    ics = [g for g, d in enumerate(dev) if d["kind"] == "IC"]
    ic2c = {g: i for i, g in enumerate(ics)}
    for g, d in enumerate(dev):
        if d["kind"] != "IC" and own[g] < 0 and d["kind"] in ("R", "Q", "LED"):
            for gi in ics:
                if dev[gi]["board"] == d["board"]:
                    own[g] = gi
                    break
    cell_of = {}
    for g, d in enumerate(dev):
        if d["kind"] == "IC":
            cell_of[g] = ic2c[g]
        elif own[g] >= 0:
            cell_of[g] = ic2c[own[g]]

    # 板号 -> 单元集合
    board_cells = {b["board"]: set(b["cells"]) for b in A["boards"]}
    # 单元 -> 板
    cell_board = {}
    for bn, cs in board_cells.items():
        for c in cs:
            cell_board[c] = bn

    os.makedirs(OUTDIR, exist_ok=True)
    summary = []
    for b in A["boards"]:
        bn = b["board"]
        cells = set(b["cells"])
        # 本板器件
        members = [g for g, d in enumerate(dev)
                   if cell_of.get(g) in cells]
        member_set = set(members)

        # 本板内部网（全部成员都在本板）
        inner = {}
        must_conn = set()      # 必须上连接器的网
        base = M["nets"]
        for nm, mem in base.items():
            gs = {g for g, _p in mem if dev[g]["kind"] != "CONN"}
            if not gs or not (gs & member_set):
                continue
            if gs <= member_set:
                inner[nm] = sorted(gs)
            else:
                must_conn.add(nm)          # 跨板 -> 必须引出
        # 原背板网：即使成员全在本板，也必须上连接器（背板要连通）
        for nm, mem in base.items():
            if nm in PWR:
                continue
            if any(dev[g]["kind"] == "CONN" for g, _p in mem):
                gs = {g for g, _p in mem if dev[g]["kind"] != "CONN"}
                if gs & member_set:
                    must_conn.add(nm)

        sig = sorted(must_conn)
        if len(sig) > 54:
            out("!! 板%d 信号网 %d > 54" % (bn, len(sig)))
        conn = dict(CONN_PWR)
        for i, nm in enumerate(sig):
            conn[11 + i] = nm

        rec = {
            "board_no": bn,
            "name": "B04A-%d_CONV1" % bn,
            "src": b["src"],
            "n_ic": b["n_ic"],
            "devices": [],
            "inner_nets": [{"net": n, "members": ms} for n, ms in
                           sorted(inner.items())],
            "cross_nets": sig,
            "conn_pins": {str(k): v for k, v in sorted(conn.items())},
            "pin_need": b["pin_need"],
            "width_mil": b["width_mil"],
        }
        for g in sorted(members):
            d = dev[g]
            rec["devices"].append({
                "uid": d["uid"], "ref": d["ref"], "kind": d["kind"],
                "dev": d["dev"], "lib": "", "name": d["name"],
                "fp": d["fp"], "npin": d["npin"], "src": d["board"],
            })
        p = os.path.join(OUTDIR, "B04A-%02d.json" % bn)
        json.dump(rec, open(p, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        summary.append((bn, len(members), len(inner), len(sig)))
        out("板%-2d %-16s 器件 %2d (IC %2d)  内部网 %3d  连接器信号网 %2d"
            % (bn, rec["name"], len(members), b["n_ic"], len(inner), len(sig)))

    out("")
    out("合计: %d 板  %d 器件  最大信号网 %d"
        % (len(summary), sum(s[1] for s in summary), max(s[3] for s in summary)))
    out("-> %s" % OUTDIR)
    return 0


if __name__ == "__main__":
    sys.exit(main())

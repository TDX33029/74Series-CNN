#!/usr/bin/env python3
"""把 RESPLIT_V3 方案落成每块新板的权威网表（PROTEL NETLIST 2.0）。

输入：
  reports/RESPLIT_V3_20261128.json   —— 43 块板的器件清单 + 跨板信号清单
  Simulation/final_sim_20261121/eda_export/boards/<源板>.txt —— 原工程 47 板网表

输出：
  split_netlists_v3/<新板名>.txt

规则：
  * 每个新板恰好一个 64 脚连接器 J_B<编号>：
      1-4 GND, 5-8 +5V, 9-10 +VLED, 11-64 数据（54 个）
  * 跨板信号按 crossNets 顺序依次占数据脚；不足的补 NC（不接）
  * 板内网（两个器件都在本板）原样保留，不占连接器脚
  * 电源网 GND/+5V/+VLED 直接接固定脚
  * 源板原连接器 J20xxx 丢弃（由新连接器取代）
  * LED/Q/R 等无源件按 finalBoards[].designators 归属

用法：
  python -I -m reconcile.gen_v3_netlists [--dry-run]
"""
import argparse
import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
PROJ = os.path.normpath(os.path.join(ROOT, "..", ".."))
GOLD = os.path.join(PROJ, "Simulation", "final_sim_20261121", "eda_export", "boards")
PLAN = os.path.join(ROOT, "reports", "RESPLIT_V3_20261128.json")
OUT = os.path.join(ROOT, "split_netlists_v3")

PWR = ("GND", "+5V", "+VLED")


def parse_protel(path):
    """-> comps {ref: {parttype, footprint, raw_lines}}, nets {name: [(ref,pin,pintype)]}"""
    text = open(path, encoding="utf-8", errors="replace").read().replace("\r\n", "\n")
    lines = text.split("\n")
    comps = {}
    nets = collections.OrderedDict()
    i, n = 0, len(lines)
    while i < n:
        s = lines[i].strip()
        if s == "[":
            j = i + 1
            blk = []
            while j < n and lines[j].strip() != "]":
                blk.append(lines[j])
                j += 1
            rec = {}
            k = 0
            while k + 1 < len(blk):
                key = blk[k].strip()
                if key in ("DESIGNATOR", "PARTTYPE", "FOOTPRINT"):
                    rec[key] = blk[k + 1].strip()
                k += 2
            ref = rec.get("DESIGNATOR")
            if ref:
                comps[ref] = {
                    "parttype": rec.get("PARTTYPE", ""),
                    "footprint": rec.get("FOOTPRINT", ""),
                    "raw": blk,
                }
            i = j + 1
        elif s == "(":
            name = lines[i + 1].strip() if i + 1 < n else ""
            j = i + 2
            pins = []
            while j < n and lines[j].strip() != ")":
                tok = lines[j].strip().split()
                if tok and "-" in tok[0]:
                    rp = tok[0]
                    k = rp.index("-")
                    pintype = tok[1] if len(tok) > 1 else "Passive"
                    pins.append((rp[:k], rp[k + 1:], pintype))
                j += 1
            if name:
                nets.setdefault(name, []).extend(pins)
            i = j + 1
        else:
            i += 1
    return comps, nets


def conn_designator(board_name):
    """B04-2_CONV1-1 -> J_B0421  (稳定、唯一、可读)"""
    m = re.match(r"^B(\d+)-(\d+)_", board_name)
    if m:
        grp, sub = m.group(1), m.group(2)
    else:
        m2 = re.match(r"^B(\d+)_", board_name)
        grp, sub = (m2.group(1), "0") if m2 else ("0", "0")
    m3 = re.search(r"-(\d+)(?:\+|$)", board_name) or re.search(r"-(\d+)$", board_name)
    seg = m3.group(1) if m3 else "1"
    if "+" in board_name:               # 合并板
        seg = "X"
    return "J_B%s%s%s" % (grp, sub if len(sub) > 1 else "0" + sub, seg)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    plan = json.load(open(PLAN, encoding="utf-8"))
    boards = plan["finalBoards"]

    os.makedirs(OUT, exist_ok=True)
    src_cache = {}
    report = []
    used_conn = {}

    for bd in boards:
        newname = bd["name"]
        desig = set(bd["designators"])
        cross = list(dict.fromkeys(bd.get("crossNets") or []))   # 去重保序

        # 找出涉及哪些源板（合并板可能跨两个源板）
        srcs = []
        for g in plan["groups"]:
            for sb in g["subboards"]:
                if sb["name"] == newname:
                    srcs.append(g["source"])
                    break
        if not srcs:
            srcs = [bd["source"]] if bd.get("source") in \
                [g["source"] for g in plan["groups"]] else []
        if not srcs:
            # 合并板：从 name 里拆
            srcs = [x.split("-")[0] + "-" + x.split("-")[1].split("_")[0] + "_" +
                    x.split("_", 1)[1].split("-")[0] for x in newname.split("+")]

        if len(cross) > 54:
            print("!! %s 跨板信号 %d > 54，跳过" % (newname, len(cross)))
            report.append((newname, "OVER54", len(cross)))
            continue

        # 合并所有源板的 comps / nets
        comps = {}
        nets = collections.OrderedDict()
        for src in srcs:
            if src not in src_cache:
                p = os.path.join(GOLD, src + ".txt")
                if not os.path.exists(p):
                    src_cache[src] = None
                else:
                    src_cache[src] = parse_protel(p)
            got = src_cache[src]
            if not got:
                print("!! 源板网表缺失: %s" % src)
                continue
            sc, sn = got
            for r, v in sc.items():
                if r not in comps:
                    comps[r] = v
            for nm, pins in sn.items():
                nets.setdefault(nm, []).extend(pins)

        if not comps:
            report.append((newname, "NO-SOURCE", 0))
            continue

        conn = conn_designator(newname)
        if conn in used_conn:
            conn = conn + "x"
        used_conn[conn] = newname

        # ---- 输出 ----
        lines = ["PROTEL NETLIST 2.0", "GENERATED BY gen_v3_netlists.py", ""]

        # 器件块
        for r in sorted(desig):
            if r not in comps:
                continue
            v = comps[r]
            lines += ["[", "DESIGNATOR", r, "FOOTPRINT", v["footprint"],
                      "PARTTYPE", v["parttype"], "DESCRIPTION", "", "]"]
        # 新连接器
        lines += ["[", "DESIGNATOR", conn,
                  "FOOTPRINT", "HDR-TH_64P-P2.54-V-M-R2-C32-S2.54-2",
                  "PARTTYPE", "Connector_Generic:Conn_02x32",
                  "DESCRIPTION", "", "]"]

        # 网：电源
        pinmap = {p: "GND" for p in range(1, 5)}
        pinmap.update({p: "+5V" for p in range(5, 9)})
        pinmap.update({p: "+VLED" for p in range(9, 11)})
        for i, nm in enumerate(cross):
            pinmap[11 + i] = nm
        # 未用的数据脚：占位 NC 网（保证 64 脚齐全，且不与任何器件相连）
        for p in range(11 + len(cross), 65):
            pinmap[p] = "NC_%s_%d" % (conn, p)

        bynet = collections.defaultdict(list)
        for p, nm in pinmap.items():
            bynet[nm].append((conn, str(p), "Passive"))

        # 板内网 + 跨板网在本板的器件引脚
        for nm, pins in nets.items():
            if nm in PWR:
                # 电源网：本板所有相关器件的电源脚并到同一网
                for (r, p, t) in pins:
                    if r in desig:
                        bynet[nm].append((r, p, t))
                continue
            keep = [(r, p, t) for (r, p, t) in pins if r in desig]
            if not keep:
                continue
            bynet[nm].extend(keep)

        # 输出网（跳过只剩 0/1 脚的私有 $ 网）
        n_net = 0
        for nm in sorted(bynet):
            pins = bynet[nm]
            if nm.startswith("$") and len(pins) < 2:
                continue
            if nm.startswith("UNCONNECTED"):
                continue
            lines.append("(")
            lines.append(nm)
            for (r, p, t) in pins:
                lines.append("%s-%s %s" % (r, p, t))
            lines.append(")")
            n_net += 1

        txt = "\n".join(lines) + "\n"
        if not a.dry_run:
            open(os.path.join(OUT, newname.replace("+", "_PLUS_") + ".txt"),
                 "w", encoding="utf-8", newline="\n").write(txt)
        report.append((newname, conn, len(desig), len(cross), n_net))

    print("%-24s %-12s %6s %6s %6s" % ("新板", "连接器", "器件", "跨板", "网"))
    for r in report:
        if len(r) == 5:
            print("%-24s %-12s %6d %6d %6d" % r)
        else:
            print("%-24s %s" % (r[0], r[1]))
    print("\n共 %d 块" % len([r for r in report if len(r) == 5]))


if __name__ == "__main__":
    main()

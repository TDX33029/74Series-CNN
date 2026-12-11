# -*- coding: utf-8 -*-
"""Generate the complete "which 64-pin connector pin carries which signal"
map from the fresh 2026-12-11 netlist.

Output format, one line per signal, power rails omitted:

    SIGNAL: B01-1(J20001.13), B02-1(J20101.22), ...

Board names are shortened for readability: "B01-1" means board index 1 of the
B01 group.  The full (board, connector, pin) triple is kept in the JSON.

Usage:
    python Simulation5/work/gen_conn64_map.py
    python Simulation5/work/gen_conn64_map.py --json out.json --md out.md
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audit_netlist import load_all, merge_nets, NETDIR  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
POWER = {"+5V", "GND", "+VLED", "VCC", "VDD", "VSS", "AGND", "DGND"}


def short_board(board):
    """B05A_POOL1_b3 -> B05-3 ; B04R_CONV1-10 -> B04R-10 ; B01_SUPERVISOR -> B01-1"""
    b = board
    # B03-4_MEMORY -> B03-4
    m = re.match(r"^(B\d+)-(\d+)_", b)
    if m:
        return "%s-%s" % (m.group(1), m.group(2))
    # B04R_CONV1-10 -> B04R-10
    m = re.match(r"^(B\d+R)_[A-Z0-9]+-(\d+)$", b)
    if m:
        return "%s-%s" % (m.group(1), m.group(2))
    # B05A_POOL1_b3 -> B05A-3
    m = re.match(r"^(B\d+A)_[A-Z0-9]+_b(\d+)$", b)
    if m:
        return "%s-%s" % (m.group(1), m.group(2))
    # B11-1_BUSFAB -> B11-1 ; B12-2_HOSTIO -> B12-2
    m = re.match(r"^(B\d+)A?-(\d+)_", b)
    if m:
        return "%s-%s" % (m.group(1), m.group(2))
    # B01_SUPERVISOR / B02_TIMING -> B01-1 / B02-1
    m = re.match(r"^(B\d+)_", b)
    if m:
        return "%s-1" % m.group(1)
    return b


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    ap.add_argument("--md")
    ap.add_argument("--txt")
    a = ap.parse_args()

    boards = load_all(NETDIR)

    # ---- locate every 64P through-hole connector ----------------------
    conn64 = {}
    for board, (comps, _) in boards.items():
        for ref, info in comps.items():
            if "TH_64P" in info.get("footprint", ""):
                conn64[(board, ref)] = info.get("parttype", "")

    # ---- collect signal nets on those connectors ----------------------
    sig = collections.defaultdict(set)
    for board, (comps, nets) in boards.items():
        for net, pins in nets.items():
            for ref, pad in pins:
                if (board, ref) in conn64:
                    base = net.split("::")[-1]
                    if base in POWER or not base or base == "?":
                        continue
                    sig[base].add((board, ref, int(pad)))

    # ---- order signals: shared buses first, then alphabetically --------
    def rank(item):
        name, locs = item
        nboards = len({x[0] for x in locs})
        # group by family prefix so related signals sit together
        fam = re.sub(r"\d+$", "", name)
        return (-nboards, fam, name)

    ordered = sorted(sig.items(), key=rank)

    # ---- write ------------------------------------------------------
    lines = []
    lines.append("# 64P 连接器信号映射（来自 netlists_fresh_20261211）")
    lines.append("# 格式：信号名: 板号(连接器.引脚), ...   —— 已忽略 +5V / GND / +VLED")
    lines.append("#")
    lines.append("# 64P 连接器清单（共 %d 个）:" % len(conn64))
    for (board, ref) in sorted(conn64, key=lambda x: (x[0], x[1])):
        used = sum(1 for _n, ls in sig.items()
                   for bb, rr, pp in ls if bb == board and rr == ref)
        lines.append("#   %-18s %-8s %2d 信号引脚  %s"
                     % (short_board(board), ref, used, conn64[(board, ref)]))
    lines.append("")
    for name, locs in ordered:
        parts = []
        for board, ref, pad in sorted(locs, key=lambda x: (x[0], x[2])):
            parts.append("%s(%s.%d)" % (short_board(board), ref, pad))
        lines.append("%s: %s" % (name, ", ".join(parts)))
    text = "\n".join(lines) + "\n"

    print("64P connectors: %d" % len(conn64))
    print("signal nets    : %d" % len(sig))
    print("pin placements : %d" % sum(len(v) for v in sig.values()))

    if a.txt:
        open(a.txt, "w", encoding="utf-8").write(text)
        print("wrote %s" % a.txt)
    if a.json:
        dump = {n: sorted([{"board": b, "conn": r, "pin": p} for b, r, p in ls],
                          key=lambda d: (d["board"], d["pin"]))
                for n, ls in ordered}
        json.dump({"netdir": NETDIR,
                   "connectors": {"%s|%s" % k: v for k, v in conn64.items()},
                   "signals": dump},
                  open(a.json, "w", encoding="utf-8"), indent=1,
                  ensure_ascii=False)
        print("wrote %s" % a.json)
    if a.md:
        open(a.md, "w", encoding="utf-8").write(text)
        print("wrote %s" % a.md)
    if not (a.txt or a.json or a.md):
        print()
        print(text)


if __name__ == "__main__":
    main()

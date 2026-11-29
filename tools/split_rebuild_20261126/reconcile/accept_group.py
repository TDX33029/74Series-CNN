#!/usr/bin/env python3
"""B05~B13 原理图在线验收 —— 引脚级电气核对（不采信渲染器自报）。

检查原则（B04 的血教训）：
  * 比「电气连通性」而不是「网名是否字面相同」——EDA 可能给网改名，
    但只要同期望网的引脚落在同一个 EDA 网里就是对的。
  * 必须查孤立脚：每个引脚都要出现在某个网里。
  * 跨板网必须通过连接器引出（J1~J4 的 11~60 脚）。

四项：
  T1 引脚级：期望网的成员必须同属一个 EDA 网（不检查网名）
             + 本板每个引脚都必须有归属（零孤立脚）
  T2 电源网：GND/+5V/+VLED 必须保持真名
  T3 跨板网：本板 seam_up/seam_dn 的网必须在连接器脚上出现
  T4 器件齐全：网表器件集合 == build 的 front+back

用法：
  python -I reconcile/accept_group.py --group B05 --board 1
  python -I reconcile/accept_group.py --group B05 --all
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")


def norm(t):
    return t.replace("\r\n", "\n").replace("\r", "\n")


def parse_netlist(path):
    """Protel2 -> {netname: [(ref, pin), ...]}"""
    text = norm(open(path, encoding="utf-8", errors="replace").read())
    nets = {}
    cur = None
    members = []
    for line in text.split("\n"):
        s = line.rstrip()
        if s == "(":
            cur, members = None, []
            continue
        if s == ")":
            if cur is not None:
                nets[cur] = members
            cur, members = None, []
            continue
        if cur is None:
            if s and not s.startswith(("PROTEL", "DESIGNATOR", "FOOTPRINT",
                                       "PARTTYPE", "DESCRIPTION", "Component",
                                       "Unique", "Add into", "Convert",
                                       "Device", "PCB", "Standard", "yes",
                                       "[", "]", "{")):
                cur = s.strip()
            continue
        m = re.match(r"^(\S+)-(\S+)\s+", s)
        if m:
            members.append((m.group(1), m.group(2)))
    return nets


def accept(group, bno):
    build = json.load(open(os.path.join(AUTH, "%s_build.json" % group),
                           encoding="utf-8"))
    bd = build["boards"][bno - 1]
    npath = os.path.join(AUTH, "%s_netlist_b%d.net" % (group, bno))
    if not os.path.exists(npath):
        return None, ["缺网表 %s" % os.path.basename(npath)]

    nets = parse_netlist(npath)
    if not nets:
        return None, ["网表解析为空"]

    errs = []
    stat = {}

    # 本板期望器件
    myrefs = {x["ref"] for x in bd["front"] + bd["back"]}
    # 连接器也算（4 个）
    connrefs = {"J1", "J2", "J3", "J4"}
    want_refs = myrefs | connrefs

    # 网表里的器件
    got_refs = set()
    pin2net = {}
    for nm, mem in nets.items():
        for r, p in mem:
            got_refs.add(r)
            pin2net[(r, p)] = nm

    # ---- T4 器件齐全 ----
    missing = sorted(myrefs - got_refs)
    extra = sorted(got_refs - want_refs)
    if missing:
        errs.append("T4 网表缺器件 %d: %s" % (len(missing), missing[:8]))
    if extra:
        errs.append("T4 网表多器件 %d: %s" % (len(extra), extra[:8]))
    stat["T4"] = "%d 器件 / 期望 %d" % (len(got_refs), len(want_refs))

    # ---- T1 引脚级：期望网同属一个 EDA 网 ----
    exp = {nm: [(str(r), str(p)) for r, p in mem]
           for nm, mem in bd["nets"].items()}
    split_nets, lone = [], []
    covered_pins = set()
    for nm, mem in exp.items():
        mine = [(r, p) for r, p in mem if r in myrefs]
        if not mine:
            continue
        eda = set()
        for r, p in mine:
            g = pin2net.get((r, p))
            if g is not None:
                eda.add(g)
                covered_pins.add((r, p))
        if len(eda) > 1:
            split_nets.append((nm, len(eda), sorted(eda)[:3]))

    # 本板全部引脚（从 build nets 反推）
    allpins = {(r, p) for mem in exp.values() for r, p in mem if r in myrefs}
    lone = sorted(allpins - covered_pins)
    if split_nets:
        errs.append("T1 同网被拆 %d 个: %s" % (len(split_nets), split_nets[:5]))
    if lone:
        errs.append("T1 孤立脚 %d 个: %s" % (len(lone), lone[:8]))
    stat["T1"] = "%d 网 / %d 引脚, 拆 %d 孤立 %d" % (
        len(exp), len(allpins), len(split_nets), len(lone))

    # ---- T2 电源网真名 ----
    pwr_bad = []
    for p in bd["power"]:
        if p not in nets:
            pwr_bad.append((p, "未见"))
    if pwr_bad:
        errs.append("T2 电源网丢失 %d: %s" % (len(pwr_bad), pwr_bad))
    stat["T2"] = "电源网 %s" % (bd["power"], )

    # ---- T3 跨板网走连接器 ----
    conn_sig = collections.defaultdict(set)
    for nm, mem in nets.items():
        for r, p in mem:
            if r in connrefs and p.isdigit() and 11 <= int(p) <= 60:
                conn_sig[r].add(nm)
    on_conn = set()
    for s in conn_sig.values():
        on_conn |= s
    seam = set(bd["seam_up"]) | set(bd["seam_dn"])
    unwired = sorted(seam - on_conn)
    if unwired:
        errs.append("T3 接缝网未上连接器 %d: %s" % (len(unwired), unwired[:8]))
    stat["T3"] = "接缝 %d 网, 上连接器 %d" % (len(seam), len(seam & on_conn))

    return stat, errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", required=True)
    ap.add_argument("--board", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()

    sp = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
    g = next((k for k in sp if k.upper().startswith(a.group.upper())), None)
    if not g:
        log("未知组 %s" % a.group)
        return 2
    build = json.load(open(os.path.join(AUTH, "%s_build.json" % g),
                           encoding="utf-8"))
    bnos = range(1, build["n_boards"] + 1) if a.all else [a.board]
    bad = 0
    for bno in bnos:
        stat, errs = accept(g, bno)
        if errs:
            bad += 1
            log("%s 板%-2d FAIL" % (g, bno))
            for e in errs:
                log("   " + e)
        else:
            log("%s 板%-2d PASS  %s" % (g, bno, " | ".join(
                "%s=%s" % kv for kv in stat.items())))
    log("")
    log("%d 板，%d 板 FAIL" % (len(list(bnos)), bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

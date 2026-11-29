#!/usr/bin/env python3
"""严格网表验收 —— 取代会「假 100%」的 verify_net.py。

verify_net.py 只比「本板器件之间的网」，所以即便跨板网被切断它也报 100%。
本脚本补三个致命检查：

  T1 引脚级全比对（同 verify_net，但把电源网也纳入期望）
  T2 **跨板网必须从连接器接出去**：每块板上，凡本板器件参与的跨板网，
     该网必须出现在本板连接器的某个引脚上（否则这板的信号死在板内）
  T3 接缝闭环：接缝 k|k+1 的网在板k 的下连接器 和 板k+1 的上连接器
     必须完全一致（逐网逐脚）

用法:
  python -I reconcile/accept.py --board 1
  python -I reconcile/accept.py --all
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify_net import parse_protel2  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}


def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def load_board(bno):
    build = json.load(open(os.path.join(AUTH, "B04_build.json"), encoding="utf-8"))
    pm = json.load(open(os.path.join(AUTH, "conn_pinmap.json"), encoding="utf-8"))
    return build["boards"][bno - 1], pm["boards"][bno - 1]


def check(bno, build_all, model, renum, alias):
    bd, pm = load_board(bno)
    path = os.path.join(AUTH, "netlist_b%d.net" % bno)
    if not os.path.exists(path):
        log("板%d  !! 缺网表 %s" % (bno, path))
        return False
    got = parse_protel2(open(path, encoding="utf-8", errors="replace").read())

    myrefs = {x["ref"] for x in bd["front"] + bd["back"]}
    # 本板放上的所有引脚（含单脚悬空网）
    mypins = set()
    for nm, mem in bd["nets"].items():
        for r, p in mem:
            mypins.add((r, str(p)))

    # ---------- T1 引脚级 ----------
    # 按「引脚连通性」比对，不按网名比对。
    # 原因：LED 模块内部的两脚连接故意不带网名（user 要求去掉
    # AUTO_2Nxxxx 噪音），EDA 会给它们自动编号成 $1Nxxxx。
    # 名字变了但电气连接不变，这是正确的。所以要验证的是：
    #   「build 里属于同一个网的引脚，在 EDA 网表里也必须属于同一个网」
    #   「build 里属于不同网的引脚，在 EDA 网表里不能混到一起」
    # 电源网单独比（它们必须保留真实名字）。
    miss = []
    mism = []
    exp = {nm: [(str(r), str(p)) for r, p in mem]
           for nm, mem in bd["nets"].items()}

    # 引脚 -> EDA 网名
    pin2net = {}
    for nm, mem in got.items():
        for r, p in mem:
            if r in myrefs:
                pin2net[(r, p)] = nm

    # 1) 同一期望网的引脚，在 EDA 里必须同属一个网
    split_nets = []
    for nm, pins in exp.items():
        nets = {pin2net.get(x) for x in pins}
        if len(pins) < 2:
            continue
        if None in nets:
            miss.append(nm)
        elif len(nets) > 1:
            split_nets.append((nm, pins, sorted(x for x in nets if x)))

    # 2) 不同期望网不能合并
    merged = []
    net_of_group = {}
    for nm, pins in exp.items():
        for x in pins:
            net_of_group.setdefault(pin2net.get(x), set()).add(nm)
    for enm, groups in net_of_group.items():
        if enm and len(groups) > 1:
            merged.append((enm, sorted(groups)))

    # 3) 电源网必须保留真名
    pwr_bad = []
    for nm in bd.get("power", []):
        if nm in bd["nets"] and nm not in got:
            pwr_bad.append(nm)

    lone = mypins - set(pin2net)

    # ---------- T2 跨板网必须接出去 ----------
    # 建 ref -> 规划板，用于判断哪些网跨板
    ref2b = {}
    for bi, b in enumerate(build_all["boards"]):
        for x in b["front"] + b["back"]:
            ref2b[x["ref"]] = bi + 1
    old2new = {}
    for k, v in renum.items():
        bo, u = k.split("|", 1)
        old2new[(bo, u)] = v
    dev = model["devices"]

    # 本板器件参与的跨板网（build 键空间）
    cross_here = set()
    for nm, mem in model["nets"].items():
        if ispwr(nm):
            continue
        pbs = set()
        mine = False
        for i, p in mem:
            d = dev[i]
            nr = old2new.get((d["board"], d["uid"]), d["ref"])
            pb = ref2b.get(nr)
            if pb:
                pbs.add(pb)
                if pb == bno:
                    mine = True
        if mine and len(pbs) > 1:
            cross_here.add(alias.get(nm, nm))

    # 本板连接器上的信号网
    conn_nets = set()
    for w in ("up", "dn"):
        for j, mp in pm[w].items():
            for pin, n in mp.items():
                if not ispwr(n):
                    conn_nets.add(n)

    not_out = sorted(cross_here - conn_nets)

    # ---------- T3 接缝闭环 ----------
    seam_err = None
    if bno < len(build_all["boards"]):
        pmn = json.load(open(os.path.join(AUTH, "conn_pinmap.json"),
                             encoding="utf-8"))["boards"][bno]
        dn = set()
        for mp in pm["dn"].values():
            dn |= {v for v in mp.values() if not ispwr(v)}
        up = set()
        for mp in pmn["up"].values():
            up |= {v for v in mp.values() if not ispwr(v)}
        if dn != up:
            seam_err = ("接缝 %d|%d 不一致 仅下%d 仅上%d"
                        % (bno, bno + 1, len(dn - up), len(up - dn)))

    # ---------- 结论 ----------
    ok = (not miss and not split_nets and not merged and not pwr_bad
          and not lone and not not_out and not seam_err)
    log("板%-2d 网表 %-6d 字节" % (bno, os.path.getsize(path)))
    log("  T1 引脚级   期望网 %-4d 断网 %-3d 被拆 %-3d 被并 %-3d 电源名丢 %-2d 孤立脚 %-3d"
        % (len(exp), len(miss), len(split_nets), len(merged), len(pwr_bad), len(lone)))
    if miss:
        log("     断网(引脚未连): %s" % miss[:5])
    if split_nets:
        log("     被拆(同网分到多个EDA网): %s"
            % [(x[0], len(x[2])) for x in split_nets[:3]])
    if merged:
        log("     被并(不同网混在一起): %s" % merged[:3])
    if pwr_bad:
        log("     电源网名丢失: %s" % pwr_bad[:5])
    if lone:
        log("     孤立: %s" % sorted(lone)[:8])
    log("  T2 跨板接出 本板跨板网 %-3d 未接出 %-3d"
        % (len(cross_here), len(not_out)))
    if not_out:
        log("     未接出: %s" % not_out[:8])
    log("  T3 接缝闭环 %s" % (seam_err or "一致"))
    log("  判定: %s" % ("通过" if ok else "不通过"))
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()

    build_all = json.load(open(os.path.join(AUTH, "B04_build.json"), encoding="utf-8"))
    model = json.load(open(os.path.join(AUTH, "B04_model.json"), encoding="utf-8"))
    renum = json.load(open(os.path.join(AUTH, "renum_map.json"), encoding="utf-8"))
    alias = json.load(open(os.path.join(AUTH, "net_alias.json"), encoding="utf-8"))

    log("=" * 88)
    log("严格网表验收")
    log("=" * 88)
    bnos = range(1, len(build_all["boards"]) + 1) if a.all else [a.board]
    res = [check(b, build_all, model, renum, alias) for b in bnos]
    log("-" * 88)
    log("汇总: %d/%d 通过" % (sum(res), len(res)))
    return 0 if all(res) else 1


if __name__ == "__main__":
    sys.exit(main())

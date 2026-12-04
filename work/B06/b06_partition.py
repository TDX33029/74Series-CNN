#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-5 -> B06A 十板离线重拆：单位划分与接缝增量评估（不碰 EDA）。

目标：B06A 保持 10 块板、19 槽、B06A-1~10 顺序和现有 30p 链；
把 B06-5 的 110 个器件（去掉源 64p J20505）压进 B06A-7~10。
本脚本只做离线图划分，输出候选落位供后续装箱/验证使用。
"""
import json, os, sys, random, math, itertools, collections

ROOT = r"D:\Document\tempPrj\74Series-CNN"
BUILD = os.path.join(ROOT, r"tools\split_rebuild_20261126\.work\auth\B06A_CONV2_build.json")
SRC = os.path.join(ROOT, r"tools\B06_batch\data\B06-5_CONV2_board.json")
SPLIT1 = os.path.join(ROOT, r"tools\split_rebuild_20261126\v3_compositions\B06-5_CONV2-1.json")
SPLIT2 = os.path.join(ROOT, r"tools\split_rebuild_20261126\v3_compositions\B06-5_CONV2-2.json")
OUT = os.path.join(ROOT, r"work\B06")

POWER = {"GND", "+5V", "+VLED"}
IC_CAP = 7100000.0
LED_CAP = 25
SEAM_CAP = 100

def load():
    B = json.load(open(BUILD, encoding="utf-8"))
    S = json.load(open(SRC, encoding="utf-8"))
    c1 = json.load(open(SPLIT1, encoding="utf-8"))["modules"][0]["placements"]
    c2 = json.load(open(SPLIT2, encoding="utf-8"))["modules"][0]["placements"]
    return B, S, c1, c2

def build_units(B, S, c1, c2):
    src = {c["des"]: c for c in S["comps"]}
    cluster = {}
    for p in c1:
        if p["designator"] in src:
            cluster[p["designator"]] = 1
    for p in c2:
        if p["designator"] in src:
            cluster[p["designator"]] = 2
    # exclude source 64p
    devs = [c for c in S["comps"] if c["des"] != "J20505"]
    assert len(devs) == 110, len(devs)
    # signal net membership
    net_dev = collections.defaultdict(set)
    for c in devs:
        for pin in c.get("pins", []):
            n = pin.get("net", "")
            if n and n not in POWER:
                net_dev[n].add(c["des"])
    # driver groups: LED + connected Q/R; BFS on signal nets
    led = [c["des"] for c in devs if c["des"].startswith("LED")]
    assigned = set()
    units = []
    for l in led:
        if l in assigned:
            continue
        group = {l}
        stack = [l]
        while stack:
            u = stack.pop()
            for n in [pin.get("net", "") for pin in src[u].get("pins", []) if pin.get("net", "") and pin.get("net", "") not in POWER]:
                for v in net_dev.get(n, []):
                    if v.startswith("Q") or v.startswith("R") or v.startswith("LED"):
                        if v not in group:
                            group.add(v); stack.append(v)
        # 只收本组：避免通过共享电源/总线把别的 LED 拖进来；若拖进来则按最近邻拆
        if len(group) > 4:
            # 保留与 LED 直接同网的 Q/R，另外的 LED 另起组
            group = {l}
            for n in [pin.get("net", "") for pin in src[l].get("pins", []) if pin.get("net", "") and pin.get("net", "") not in POWER]:
                for v in net_dev.get(n, []):
                    if (v.startswith("Q") or v.startswith("R")) and v not in group:
                        group.add(v)
        assigned |= group
        units.append({"id": "DRV_" + l, "kind": "DRV", "devs": sorted(group), "cluster": cluster[l],
                      "ic_area": 0.0, "led": 1 if l in group else 0})
    # remaining non-IC, non-driver: isolated LED / R
    for c in devs:
        d = c["des"]
        if d.startswith("U") or d in assigned:
            continue
        units.append({"id": "ISO_" + d, "kind": "ISO", "devs": [d], "cluster": cluster[d],
                      "ic_area": 0.0, "led": 1 if d.startswith("LED") else 0})
        assigned.add(d)
    for c in devs:
        d = c["des"]
        if d.startswith("U"):
            units.append({"id": "IC_" + d, "kind": "IC", "devs": [d], "cluster": cluster[d],
                          "ic_area": 0.0, "led": 0})
        elif d not in assigned:
            raise RuntimeError("unassigned " + d)
    # real bbox area for IC
    for u in units:
        if u["kind"] == "IC":
            c = src[u["devs"][0]]
            bb = c["bbox"]
            u["ic_area"] = (bb["maxX"] - bb["minX"]) * (bb["maxY"] - bb["minY"])
    # validation coverage
    allu = sorted(set(x for u in units for x in u["devs"]))
    assert len(allu) == 110, (len(allu), sorted(set(x["des"] for x in devs) - set(allu)))
    assert len(units) == 50, len(units)
    return src, units, net_dev

def baseline_seams(B):
    boards = B["boards"]
    counts = []
    for i in range(1, len(boards)):
        left = set().union(*[set(b["nets"]) for b in boards[:i]])
        right = set().union(*[set(b["nets"]) for b in boards[i:]])
        counts.append(len((left & right) - POWER))
    return counts

def main():
    B, S, c1, c2 = load()
    src, units, net_dev = build_units(B, S, c1, c2)
    boards = B["boards"]
    bno = {b["board"]: i + 1 for i, b in enumerate(boards)}
    net_base = {}
    for b in boards:
        for n in b["nets"]:
            if n not in POWER:
                net_base.setdefault(n, set()).add(bno[b["board"]])
    # units per net
    net_units = collections.defaultdict(set)
    for n, ds in net_dev.items():
        for d in ds:
            uid = next(u["id"] for u in units if d in u["devs"])
            net_units[n].add(uid)
    uid_map = {u["id"]: u for u in units}
    base = baseline_seams(B)
    print("baseline seams", base)
    print("units", collections.Counter(u["kind"] for u in units),
          "clusters", collections.Counter(u["cluster"] for u in units))
    for u in units:
        if u["kind"] == "IC":
            print("IC", u["id"], u["cluster"], round(u["ic_area"]))
    print("DRV cluster counts", collections.Counter(u["cluster"] for u in units if u["kind"] == "DRV"))
    print("ISO", [u["id"] for u in units if u["kind"] == "ISO"])

if __name__ == "__main__":
    main()

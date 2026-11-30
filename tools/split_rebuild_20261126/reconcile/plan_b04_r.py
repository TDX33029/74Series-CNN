#!/usr/bin/env python3
"""B04 方案一（单 64p / 54 信号脚）源板保持式重规划。

数据源：
  tools/b04_batch/data/B04-*_board.json  1129 工程 B04 六块原板的 PCB dump
  .work/auth/B04_build.json              库映射 + 新位号 + anchor_led + w/h
  .work/auth/B04_model.json              LED 功能位号->原始位号签名 + owner

策略：
  * B04-1..5 各二分（best_bisect），B04-6 整块。
  * 被动件跟随 owner IC；LED 先按 2 脚网签名映射到原始位号。
  * 每板 1 个 64p：pin1-4 GND / 5-8 +5V / 9-10 +VLED / 11-64 信号。
"""
from __future__ import annotations

import collections
import hashlib
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
BATCH = os.path.normpath(os.path.join(ROOT, "..", "b04_batch", "data"))
sys.path.insert(0, HERE)

spec = importlib.util.spec_from_file_location("psa", os.path.join(HERE, "plan_split_all.py"))
psa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(psa)

PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}
BW, BH = 3937.008, 3228.3465
USABLE = BW * BH
SIG_PINS = list(range(11, 65))
PWR_PINS = {1: "GND", 2: "GND", 3: "GND", 4: "GND",
            5: "+5V", 6: "+5V", 7: "+5V", 8: "+5V",
            9: "+VLED", 10: "+VLED"}
BOARDS = ["B04-1_CONV1", "B04-2_CONV1", "B04-3_CONV1",
          "B04-4_CONV1", "B04-5_CONV1", "B04-6_CONV1"]

# 2026-11-30 用户裁决：
#   * 删除 3 个无功能件：B04-2/B04-3 的 RP1（1k 跨 5V/GND 假负载）、B04-6 的 R1（无引脚空件）
#   * 4 个 LEDPWR_A 上拉电阻从 Board1 归到 Board2（电源指示 LED 所在板）
DROP_SRC = {("B04-2_CONV1", "RP1"), ("B04-3_CONV1", "RP1"),
            ("B04-6_CONV1", "R1")}
MOVE_TO_B2 = {("B04-1_CONV1", "RP1"), ("B04-4_CONV1", "RP1"),
              ("B04-5_CONV1", "RP1"), ("B04-6_CONV1", "RP1")}


def log(s):
    try:
        print(s, flush=True)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"), flush=True)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def ispwr(n):
    return n.rsplit("/", 1)[-1].upper() in PWR


def main():
    model = load(os.path.join(AUTH, "B04_model.json"))
    build_src = load(os.path.join(AUTH, "B04_build.json"))

    dev_by_key = {}
    for bd in build_src["boards"]:
        for x in bd["front"] + bd["back"]:
            dev_by_key[(x["board"], x["old_ref"])] = dict(x)

    # LED 功能位号 -> 原始位号（按 2 脚网签名）
    led_sig = {}
    for bn in BOARDS:
        sigs = collections.defaultdict(list)
        for i, d in enumerate(model["devices"]):
            if d["board"] == bn and d["kind"] == "LED":
                s = tuple(sorted((str(k), v.split("::", 1)[-1])
                                 for k, v in (model["dev_pins"][i] or {}).items()))
                sigs[s].append(d["ref"])
        led_sig[bn] = sigs

    # 每板 comps / IC / 信号网
    bd = {}
    for bn in BOARDS:
        pd = load(os.path.join(BATCH, "%s_board.json" % bn))
        comps = [c for c in pd["comps"]
                 if str(c.get("des", "")) and (bn, c.get("des")) not in DROP_SRC]
        for c in comps:
            if len(c["pins"]) == 64:
                c["_ref"] = c["des"]
                continue
            if c["des"].startswith("LED"):
                if (bn, c["des"]) in dev_by_key:
                    c["_ref"] = c["des"]
                else:
                    s = tuple(sorted((str(p["n"]), p["net"]) for p in c["pins"]))
                    refs = led_sig[bn].get(s, [])
                    if len(refs) != 1:
                        raise SystemExit("LED %s on %s -> %s" % (c["des"], bn, refs))
                    c["_ref"] = refs[0]
            else:
                c["_ref"] = c["des"]
            if (bn, c["_ref"]) not in dev_by_key:
                raise SystemExit("no build item %s / %s" % (bn, c["_ref"]))
        ics = [c for c in comps if len(c["pins"]) >= 14 and len(c["pins"]) != 64]
        for c in ics:
            c["_kind"] = "IC"
        signets = collections.defaultdict(list)
        for c in ics:
            for p in c["pins"]:
                nm = p.get("net") or ""
                if nm and not ispwr(nm):
                    signets[nm].append(c["des"])
        signets = {k: sorted(set(v)) for k, v in signets.items() if len(set(v)) >= 2}
        bd[bn] = {"comps": comps, "ics": ics, "signets": signets}

    # 分板
    groups = {}
    for bn in BOARDS[:5]:
        d = bd[bn]
        devs = []
        for c in d["ics"]:
            it = dev_by_key[(bn, c["_ref"])]
            devs.append({"cid": c["des"], "body_w": it.get("w", 0),
                         "body_h": it.get("h", 0), "tag": it.get("cname", "")})
        b = psa.best_bisect(devs, d["signets"], seeds=60)
        if not b:
            raise SystemExit("%s bisect failed" % bn)
        A = set(b[1])
        g1 = sorted(c["_ref"] for c in d["ics"] if c["des"] in A)
        g2 = sorted(c["_ref"] for c in d["ics"] if c["des"] not in A)
        groups[bn] = [g1, g2]
        log("%s: %d IC -> %d + %d" % (bn, len(d["ics"]), len(g1), len(g2)))
    groups[BOARDS[5]] = [[c["_ref"] for c in bd[BOARDS[5]]["ics"]]]

    new_boards = []
    for bn in BOARDS:
        for g in groups[bn]:
            new_boards.append({"src": bn, "ic": sorted(g)})
    assert len(new_boards) == 11, len(new_boards)

    ic_board = {}
    for bi, nb in enumerate(new_boards, 1):
        for ref in nb["ic"]:
            ic_board[(nb["src"], ref)] = bi

    # 被动件归属
    passive_board = {}
    for i, d in enumerate(model["devices"]):
        if d["kind"] not in ("R", "Q", "LED"):
            continue
        bn, ref = d["board"], d["ref"]
        o = model["owner"][i]
        bi = None
        if o >= 0 and model["devices"][o]["kind"] == "IC":
            bi = ic_board.get((model["devices"][o]["board"], model["devices"][o]["ref"]))
        if bi is None:
            cand = collections.Counter()
            for nm, mem in model["nets"].items():
                if ispwr(nm):
                    continue
                if any(j == i for j, pin in mem):
                    for j, pin in mem:
                        dj = model["devices"][j]
                        if dj["kind"] == "IC" and (dj["board"], dj["ref"]) in ic_board:
                            cand[ic_board[(dj["board"], dj["ref"])]] += 1
            bi = cand.most_common(1)[0][0] if cand else 1
        passive_board[(bn, ref)] = bi

    # 用户裁决：4 个 LEDPWR_A 上拉归到 Board2（其驱动的电源指示 LED 在 Board2）
    for key in MOVE_TO_B2:
        passive_board[key] = 2

    # 每 comp 的最终板号
    dev_board = {}
    for bn in BOARDS:
        for c in bd[bn]["comps"]:
            if len(c["pins"]) == 64:
                continue
            ref = c["_ref"]
            if (bn, ref) in ic_board:
                dev_board[(bn, ref)] = ic_board[(bn, ref)]
            elif (bn, ref) in passive_board:
                dev_board[(bn, ref)] = passive_board[(bn, ref)]
            else:
                # 不在 B04_model owner 表里的 LED：按本板第一个 IC
                first = next((ic_board[(bn, r)] for r in ic_board if r[0] == bn), 1)
                dev_board[(bn, ref)] = first

    # 网名别名
    raw = set()
    for bn in BOARDS:
        for c in bd[bn]["comps"]:
            if len(c["pins"]) == 64:
                continue
            for p in c["pins"]:
                nm = p.get("net") or ""
                if nm:
                    raw.add(("%s::%s" % (bn, nm)) if nm.startswith("$") else nm)
    alias = {}
    used = set(raw)
    for nm in sorted(raw):
        if "::$" not in nm and not nm.startswith("$"):
            continue
        suffix = nm.split("::", 1)[-1].lstrip("$")
        base = "AUTO_" + suffix
        cand = base
        if cand in used:
            cand = base + "_" + hashlib.sha1(nm.encode("utf-8")).hexdigest()[:6].upper()
            while cand in used:
                cand += "X"
        alias[nm] = cand
        used.add(cand)

    def ename(nm):
        return alias.get(nm, nm)

    # build
    recs = []
    for bi in range(1, 12):
        nb = new_boards[bi - 1]
        front, back = [], []
        for bn in BOARDS:
            for c in bd[bn]["comps"]:
                if len(c["pins"]) == 64:
                    continue
                ref = c["_ref"]
                if dev_board.get((bn, ref)) != bi:
                    continue
                it = dict(dev_by_key[(bn, ref)])
                it["old_ref"] = ref
                if it["kind"] in ("IC", "LED"):
                    front.append(it)
                else:
                    back.append(it)

        mynets = collections.defaultdict(list)
        for bn in BOARDS:
            for c in bd[bn]["comps"]:
                if len(c["pins"]) == 64:
                    continue
                ref = c["_ref"]
                if dev_board.get((bn, ref)) != bi:
                    continue
                outref = dev_by_key[(bn, ref)]["ref"]
                for p in c["pins"]:
                    nm = p.get("net") or ""
                    if not nm:
                        continue
                    g = ("%s::%s" % (bn, nm)) if nm.startswith("$") else nm
                    mynets[ename(g)].append([outref, str(p["n"])])
        power = sorted(n for n in mynets if ispwr(n))
        recs.append({"board": bi, "src": nb["src"], "ic": nb["ic"],
                     "front": front, "back": back,
                     "nets": dict(mynets), "power": power,
                     "all_nets": set(mynets)})

    allnets = [set(r["all_nets"]) for r in recs]
    for bi, r in enumerate(recs, 1):
        ext = []
        for n in sorted(r["all_nets"]):
            if ispwr(n):
                continue
            if any(n in allnets[bj - 1] for bj in range(1, 12) if bj != bi):
                ext.append(n)
        r["external"] = ext
        r.pop("all_nets", None)
        pinmap = dict(PWR_PINS)
        for p, n in zip(SIG_PINS, ext):
            pinmap[p] = n
        r["conn_pinmap"] = {str(k): v for k, v in sorted(pinmap.items())}

    log("")
    log("%-3s %-12s %4s %4s %4s %4s %10s %6s %6s" %
        ("板", "源板", "IC", "LED", "Q", "R", "正面面积", "占比", "外部网"))
    ok = True
    for r in recs:
        area = sum((x.get("w", 0) + 20) * (x.get("h", 0) + 20) for x in r["front"])
        nled = sum(1 for x in r["front"] if x["kind"] == "LED")
        nq = sum(1 for x in r["back"] if x["kind"] == "Q")
        nr = sum(1 for x in r["back"] if x["kind"] == "R")
        frac = area / USABLE
        log("%-3d %-12s %4d %4d %4d %4d %10.0f %5.1f%% %6d" %
            (r["board"], r["src"],
             len([x for x in r["front"] if x["kind"] == "IC"]),
             nled, nq, nr, area, 100 * frac, len(r["external"])))
        if len(r["external"]) > 54:
            ok = False
            log("   !! 外部网超过 54")
        if frac > 0.85:
            ok = False
            log("   !! 正面面积超过 85%")
        if nled > 25:
            ok = False
            log("   !! LED %d > 25" % nled)

    log("")
    log("总板数 %d  可行=%s" % (len(recs), ok))
    out = {"group": "B04R_CONV1", "n_boards": len(recs),
           "connector": {"device": "X6522WV-2x32H-C60D30-E80",
                         "footprint": "HDR-TH_64P-P2.54-V-M-R2-C32-S2.54-2",
                         "pins": 64, "sig": 54},
           "boards": [{"board": r["board"], "src": r["src"], "ic": r["ic"],
                       "front": r["front"], "back": r["back"],
                       "nets": r["nets"], "power": r["power"],
                       "external": r["external"], "conn_pinmap": r["conn_pinmap"]}
                      for r in recs]}
    json.dump(out, open(os.path.join(AUTH, "B04R_build.json"), "w",
                        encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    json.dump({"boards": [{"board": r["board"], "src": r["src"],
                           "ic": r["ic"], "external": r["external"]}
                          for r in recs]},
              open(os.path.join(AUTH, "B04R_plan.json"), "w",
                   encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    json.dump({"boards": [{"board": r["board"], "pinmap": r["conn_pinmap"]}
                          for r in recs]},
              open(os.path.join(AUTH, "B04R_connmap.json"), "w",
                   encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    log("-> B04R_build.json / B04R_plan.json / B04R_connmap.json")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

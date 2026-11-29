#!/usr/bin/env python3
"""把 9 板规划展开成"可直接落进 EDA"的清单。

输出 .work/auth/B04_build.json：
  boards[i] = {
    board, place[]: [{ref, kind, cname, fp, lib_uuid, dev_uuid, x, y, w, h}],
    back[]:        背面件（Q/R），所属 LED 组，跟随对应 LED 的 x
    nets:          {netName: [[ref,pin], ...]}  只含本板内部网 + 跨板网（带接缝标记）
    seam_up/seam_dn: 向上/向下接缝的网名列表
  }

背面件定位：LED 组的 Q + 限流R + 基极R 贴在该 LED 的正下方（背面同一 x）。
"""
from __future__ import annotations

import collections
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAN = os.path.join(ROOT, ".work", "auth", "B04_plan_v7.json")
MODEL = os.path.join(ROOT, ".work", "auth", "B04_model.json")
GEOM = os.path.join(ROOT, ".work", "auth", "geom_real.json")
LEDG = os.path.join(ROOT, ".work", "auth", "led_group.json")
IDENT = os.path.join(ROOT, ".work", "auth", "ident_bu.json")
PLACE = os.path.join(ROOT, ".work", "auth", "place_ident.json")
RENUM = os.path.join(ROOT, ".work", "auth", "renum_map.json")
ALIAS = os.path.join(ROOT, ".work", "auth", "net_alias.json")
OUTP = os.path.join(ROOT, ".work", "auth", "B04_build.json")

PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")


def main():
    plan = json.load(open(PLAN, encoding="utf-8"))
    m = json.load(open(MODEL, encoding="utf-8"))
    g = json.load(open(GEOM, encoding="utf-8"))
    lg = json.load(open(LEDG, encoding="utf-8"))
    ident = json.load(open(IDENT, encoding="utf-8"))
    place = json.load(open(PLACE, encoding="utf-8"))
    renum = json.load(open(RENUM, encoding="utf-8"))
    alias = json.load(open(ALIAS, encoding="utf-8"))

    dev = m["devices"]
    dp = m["dev_pins"]
    nets = m["nets"]
    idx = {(d["board"], d["uid"]): i for i, d in enumerate(dev)}

    # 全局唯一位号：原始 6 板有 117 个位号重复（LEDP1/RP1 各 6 次，399 个器件受影响），
    # 直接用原始位号会导致跨板串网、网表对不上。所有下游都走这个映射。
    def newref(i):
        d = dev[i]
        return renum.get("%s|%s" % (d["board"], d["uid"]), d["ref"])

    # 单元重建（与规划器同口径）
    units, assigned = [], set()

    def add(kind, members, ref):
        for i in members:
            assigned.add(i)
        units.append({"kind": kind, "members": list(members), "ref": ref})

    for v in lg.values():
        mem = [idx[tuple(v[k])] for k in ("led", "q", "r_led", "r_base")
               if v.get(k) and tuple(v[k]) in idx]
        if mem:
            add("LEDG", mem, newref(mem[0]))
    for i, d in enumerate(dev):
        if i not in assigned and d["kind"] != "CONN":
            add(d["kind"], [i], d["ref"])

    u2b = {}
    for bd in plan["boards"]:
        for u in bd["units"]:
            u2b[u] = bd["board"] - 1
    dev2b = {}
    for u, b in u2b.items():
        for i in units[u]["members"]:
            dev2b[i] = b

    out("=" * 96)
    out("展开落板清单")
    out("=" * 96)
    out("  单元 %d  器件 %d  板 %d" % (len(units), len(dev2b), plan["n_boards"]))

    # 器件身份
    def devinfo(i):
        d = dev[i]
        rec = ident.get("%s|%s" % (d["board"], d["uid"])) or {}
        cname = rec.get("cname") or d.get("name") or ""
        fp = d["fp"]
        pi = place.get("%s|%s" % (cname, fp)) or {}
        return {
            "ref": newref(i), "old_ref": d["ref"],
            "kind": d["kind"], "cname": cname, "fp": fp,
            "lib_uuid": pi.get("uuid"), "lib": pi.get("lib"),
            "lcsc": pi.get("lcsc"),
            "board": d["board"], "uid": d["uid"],
        }

    missing_lib = []
    boards = []
    for bi in range(plan["n_boards"]):
        bd = plan["boards"][bi]
        ppos = {p["u"]: p for p in bd["place"]}

        front, back = [], []
        for u in bd["units"]:
            un = units[u]
            if u in ppos:
                p = ppos[u]
                # 正面件：取单元里的 IC 或 LED
                for i in un["members"]:
                    if dev[i]["kind"] in ("IC", "LED"):
                        rec = devinfo(i)
                        rec.update({"u": u, "x": p["x"], "y": p["y"],
                                    "w": p["w"], "h": p["h"]})
                        front.append(rec)
                        break
                # LED 组的背面件
                if un["kind"] == "LEDG":
                    yy = p["y"]
                    for i in un["members"]:
                        if dev[i]["kind"] in ("Q", "R"):
                            rec = devinfo(i)
                            gh = g.get(rec["fp"], {})
                            rec.update({"u": u, "x": p["x"], "y": yy,
                                        "anchor_led": un["ref"]})
                            back.append(rec)
                            yy += (gh.get("h0", 50) + 16)
            else:
                # 零正面件的单元（背面散件）
                for i in un["members"]:
                    rec = devinfo(i)
                    rec.update({"u": u, "x": 0, "y": 0, "anchor_led": None})
                    back.append(rec)

        for r in front + back:
            if not r["lib_uuid"]:
                missing_lib.append((r["ref"], r["cname"], r["fp"]))

        # 本板网表
        bmembers = {i for i, b in dev2b.items() if b == bi}
        bnets = collections.defaultdict(list)
        for i in bmembers:
            for pin, nm in dp[i].items():
                bnets[alias.get(nm, nm)].append([newref(i), pin])

        # 接缝
        seam_up, seam_dn = [], []
        for nm, mem in nets.items():
            if ispwr(nm):
                continue
            bs = sorted({dev2b[i] for i, p in mem if i in dev2b})
            if len(bs) < 2:
                continue
            lo, hi = min(bs), max(bs)
            an = alias.get(nm, nm)
            if lo < bi <= hi:
                seam_up.append(an)      # 本板向上（朝 lo 方向）
            if lo <= bi < hi:
                seam_dn.append(an)      # 本板向下（朝 hi 方向）

        boards.append({
            "board": bi + 1,
            "front": front, "back": back,
            "nets": {k: v for k, v in bnets.items() if not ispwr(k)},
            "power": sorted({nm for nm in bnets if ispwr(nm)}),
            "seam_up": sorted(set(seam_up)),
            "seam_dn": sorted(set(seam_dn)),
            "row_h": bd["row_h"], "area": bd["area"],
        })
        out("  板%d  正面 %3d  背面 %3d  内部网 %4d  上 %3d  下 %3d"
            % (bi + 1, len(front), len(back),
               len(boards[-1]["nets"]), len(boards[-1]["seam_up"]),
               len(boards[-1]["seam_dn"])))

    out("")
    if missing_lib:
        out("  !! %d 个器件缺库 UUID" % len(missing_lib))
        seen = set()
        for r, c, f in missing_lib:
            k = (c, f)
            if k in seen:
                continue
            seen.add(k)
            out("     %-14s %-40s %s" % (r, c, f))
    else:
        out("  全部器件库 UUID 已解析")

    json.dump({
        "n_boards": plan["n_boards"],
        "seams": plan["seams"], "max_seam": plan["max_seam"],
        "uw": plan["uw"], "uh": plan["uh"],
        "boards": boards,
    }, open(OUTP, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    out("")
    out("-> %s" % OUTP)
    return 0


if __name__ == "__main__":
    sys.exit(main())

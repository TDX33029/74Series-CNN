#!/usr/bin/env python3
"""Re-cut the existing chain order into N area-balanced segments and measure
per-board external nets (method-1 54-pin budget test)."""
import json, os
from analyze_arch import AUTH, load_geom, body_area, ispwr, load_plan

PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}


def analyse(gname, Ns):
    model = json.load(open(os.path.join(AUTH, gname + "_model.json"), encoding="utf-8"))
    geom = load_geom()
    boards, d = load_plan(gname)
    order = [i for b in boards for i in b]
    # dedupe (should be all devices)
    order = list(dict.fromkeys(order))
    area = {}
    for i in order:
        dev = model["devices"][i]
        area[i] = body_area(dev, geom) if dev["kind"] == "IC" else 0.0
    # map device -> position
    pos = {i: k for k, i in enumerate(order)}
    netpos = {}
    for nm, mem in model["nets"].items():
        if ispwr(nm): continue
        netpos[nm] = sorted(pos[i] for i, _ in mem if i in pos)
    total = sum(area.values())
    print("%s totalIC=%.2fM" % (gname, total / 1e6))
    for N in Ns:
        # greedy equal-area cuts
        target = total / N
        cuts = [0]
        acc = 0.0
        for k, i in enumerate(order):
            acc += area[i]
            if acc >= target * (len(cuts)) and len(cuts) < N:
                cuts.append(k + 1)
        cuts = cuts[:N] + [len(order)]
        segs = [(cuts[k], cuts[k + 1] - 1) for k in range(N)]
        ext = [0] * N
        for nm, ps in netpos.items():
            if not ps: continue
            touched = set()
            for si, (a, b) in enumerate(segs):
                if any(a <= p <= b for p in ps):
                    touched.add(si)
            if len(touched) > 1:
                for si in touched: ext[si] += 1
        areas = [sum(area[order[k]] for k in range(a, b + 1)) / 1e6 for a, b in segs]
        print("  N=%d areas=%s ext=%s max=%d sum=%d budget=%d" %
              (N, [round(x, 2) for x in areas], ext, max(ext), sum(ext), 54 * N))


if __name__ == "__main__":
    for g, Ns in [("B04", [7, 8, 9]), ("B06A_CONV2", [8, 9, 10]),
                  ("B08A_FC1", [8, 9, 10]), ("B09A_FC2", [8, 9, 10])]:
        analyse(g, Ns)

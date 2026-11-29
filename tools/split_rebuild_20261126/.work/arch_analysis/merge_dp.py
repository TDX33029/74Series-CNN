#!/usr/bin/env python3
"""Board-level merge DP: how few boards can each architecture reach?

Uses the current chain plans as the atom set (each existing board is one atom),
then merges adjacent atoms. This is a conservative estimate: a fresh global
partition could do at least as well.
"""
import json, os
from analyze_arch import (AUTH, BOARD_W, BOARD_H, EDGE, LED_COL, BAND_M2,
                          load_geom, body_area, ispwr, load_plan)

PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}
IC_X0, IC_X1 = EDGE, BOARD_W - EDGE - LED_COL
A2 = (IC_X1 - IC_X0) * (BOARD_H - 2 * BAND_M2)
A1 = (IC_X1 - (IC_X0 + BAND_M2)) * (BOARD_H - 2 * EDGE)


def build(gname, geom):
    model = json.load(open(os.path.join(AUTH, gname + "_model.json"), encoding="utf-8"))
    boards, d = load_plan(gname)
    dev2b = {}
    for bi, b in enumerate(boards):
        for i in b:
            dev2b[i] = bi
    # per-board IC area + LED count
    area = [0.0] * len(boards); led = [0] * len(boards)
    for i, dev in enumerate(model["devices"]):
        bi = dev2b.get(i)
        if bi is None: continue
        if dev["kind"] == "IC": area[bi] += body_area(dev, geom)
        if dev["kind"] == "LED": led[bi] += 1
    # net -> set of boards
    netb = {}
    for nm, mem in model["nets"].items():
        if ispwr(nm): continue
        bs = {dev2b[i] for i, _ in mem if i in dev2b}
        if len(bs) > 1:
            netb[nm] = bs
    return boards, area, led, netb, d


def seg(i, j, area, led, netb):
    a = sum(area[i:j+1]); l = sum(led[i:j+1])
    ext = 0
    for bs in netb.values():
        if any(i <= b <= j for b in bs) and any(b < i or b > j for b in bs):
            ext += 1
    return a, l, ext


def dp(area, led, netb, cap_ic, max_led, max_ext=None, seam_cap=None):
    n = len(area)
    INF = 10**9
    f = [INF]*(n+1); pre = [-1]*(n+1); f[0] = 0
    for i in range(n):
        if f[i] >= INF: continue
        for j in range(i, n):
            a, l, ext = seg(i, j, area, led, netb)
            if a > cap_ic or l > max_led: break
            if max_ext is not None and ext > max_ext: continue
            if seam_cap is not None and j + 1 < n:
                cut = 0
                for bs in netb.values():
                    if any(b <= j for b in bs) and any(b > j for b in bs):
                        cut += 1
                if cut > seam_cap: continue
            if f[i] + 1 < f[j+1]:
                f[j+1] = f[i] + 1; pre[j+1] = i
    if f[n] >= INF: return None
    segs = []; k = n
    while k > 0:
        segs.append((pre[k], k-1)); k = pre[k]
    return list(reversed(segs))


def run(gname, geom, cap1, cap2, led1, led2):
    boards, area, led, netb, d = build(gname, geom)
    n = len(boards)
    res = []
    for tag, fn in [("M1", lambda: dp(area, led, netb, cap1, led1, max_ext=54)),
                    ("M2", lambda: dp(area, led, netb, cap2, led2, seam_cap=100)),
                    ("M1*", lambda: dp(area, led, netb, cap1, 10**6, max_ext=54)),
                    ("M2*", lambda: dp(area, led, netb, cap2, 10**6, seam_cap=100))]:
        r = fn()
        if r is None:
            res.append("%s:X" % tag)
        else:
            segs = [seg(a, b, area, led, netb) for a, b in r]
            res.append("%s:%d[a%s l%s e%s]" % (tag, len(r),
                       [round(s[0]/1e6, 2) for s in segs],
                       [s[1] for s in segs], [s[2] for s in segs]))
    print("%-12s now=%-2d  %s" % (gname, n, "  ".join(res)))


if __name__ == "__main__":
    geom = load_geom()
    cap1, cap2 = A1 * 0.86, A2 * 0.86
    print("A1=%.2fM A2=%.2fM cap1=%.2fM cap2=%.2fM" % (A1/1e6, A2/1e6, cap1/1e6, cap2/1e6))
    for g in ["B04", "B05A_POOL1", "B06A_CONV2", "B07A_POOL2", "B08A_FC1", "B09A_FC2", "B10A_ARGMAX"]:
        run(g, geom, cap1, cap2, 25, 20)

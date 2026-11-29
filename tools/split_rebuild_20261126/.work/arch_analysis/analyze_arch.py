#!/usr/bin/env python3
"""Architecture comparison: star (1x64p per board) vs chain (2x30p per seam).

Reads the module models + current chain plans, computes:
  - module totals (IC area, LED count, device counts)
  - per-board IC area / LED count / external net count
  - segment-merge DP under each architecture's capacity + pin budget
"""
import json, os, sys, math

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AUTH = os.path.join(ROOT, ".work", "auth")
PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}

BOARD_W, BOARD_H = 3937.0, 3228.0
EDGE = 40.0
LED_COL = 600.0
BAND_M2 = 7.4 * 39.3701  # 291.3 mil, SMD 2x30 header body depth
IC_X0 = EDGE
IC_X1 = BOARD_W - EDGE - LED_COL

def load_geom():
    return json.load(open(os.path.join(AUTH, "geom_real.json"), encoding="utf-8"))

BY_PINS = {28: (1468, 685), 20: (1032, 385), 16: (797, 378), 14: (798, 366),
           3: (124, 126), 2: (80, 45), 64: (3005, 390)}

def body_area(d, geom):
    g = geom.get(d["fp"])
    if g:
        return g.get("w0", 400.0) * g.get("h0", 200.0)
    w, h = BY_PINS.get(d.get("npin"), (400, 200))
    return float(w * h)

def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")

def dev_nets(model, i):
    return {nm for nm in model["dev_pins"][i].values() if not ispwr(nm)}

def load_plan(gname):
    """Return ordered board membership (list of list of model device idx)."""
    p = os.path.join(AUTH, gname + "_plan.json")
    if os.path.exists(p):
        d = json.load(open(p, encoding="utf-8"))
        if "n_boards" in d:
            return [[x["idx"] for x in b["devs"]] for b in d["boards"]], d
    # B04 final9 style: map uid -> model idx
    p9 = os.path.join(AUTH, "B04_final9.json")
    if gname == "B04" and os.path.exists(p9):
        d = json.load(open(p9, encoding="utf-8"))
        m = json.load(open(os.path.join(AUTH, "B04_model.json"), encoding="utf-8"))
        uid2idx = {x["uid"]: i for i, x in enumerate(m["devices"])}
        boards = []
        for b in d["boards"]:
            boards.append([uid2idx[x["uid"]] for x in b["devices"]])
        return boards, d
    return None, None

def seg_stats(model, geom, idxs, all_ids):
    ic_area = sum(body_area(model["devices"][i], geom) for i in idxs
                  if model["devices"][i]["kind"] == "IC")
    n_led = sum(1 for i in idxs if model["devices"][i]["kind"] == "LED")
    nets = set()
    for i in idxs:
        nets |= dev_nets(model, i)
    return ic_area, n_led, nets

def external_nets_for_boards(model, boards):
    """For each board, nets that touch another board."""
    dev2b = {}
    for bi, b in enumerate(boards):
        for i in b:
            dev2b[i] = bi
    ext = [set() for _ in boards]
    for nm, mem in model["nets"].items():
        if ispwr(nm):
            continue
        bs = {dev2b[i] for i, _ in mem if i in dev2b}
        if len(bs) > 1:
            for b in bs:
                ext[b].add(nm)
    return ext

def merge_dp(model, geom, order, cap_ic, max_led, per_board_pin=None, seam_cap=None, max_boards=30):
    """DP over consecutive segments of the ordered chain, minimizing board count.
    per_board_pin: max external nets per segment (star budget)
    seam_cap: max nets crossing each cut (chain budget)
    """
    n = len(order)
    all_ids = set(order)
    # precompute nets per device
    dn = [dev_nets(model, i) for i in order]
    # suffix union
    suf = [set() for _ in range(n + 1)]
    for k in range(n - 1, -1, -1):
        suf[k] = suf[k + 1] | dn[k]
    pre = set()
    pre_list = [set()]
    for k in range(n):
        pre = pre | dn[k]
        pre_list.append(set(pre))
    INF = 10 ** 12
    dp = [INF] * (n + 1); prev = [-1] * (n + 1)
    dp[0] = 0
    for i in range(n):
        if dp[i] >= INF:
            continue
        acc_area = 0.0; nled = 0; inside = set()
        for j in range(i, n):
            di = model["devices"][order[j]]
            if di["kind"] == "IC":
                acc_area += body_area(di, geom)
            if di["kind"] == "LED":
                nled += 1
            inside |= dn[j]
            if acc_area > cap_ic or nled > max_led:
                break
            # external nets of segment [i..j]
            ext = set()
            for nm in inside:
                if any((k < i or k > j) for k, _ in model["nets"].get(nm, [])):
                    # membership check by device order index
                    ext.add(nm)
            if per_board_pin is not None and len(ext) > per_board_pin:
                continue
            if seam_cap is not None and j + 1 < n:
                # nets crossing cut j|j+1
                left = pre_list[j + 1]
                right = suf[j + 1]
                if len(left & right) > seam_cap:
                    continue
            if dp[i] + 1 < dp[j + 1]:
                dp[j + 1] = dp[i] + 1
                prev[j + 1] = i
    if dp[n] >= INF:
        return None
    segs = []; k = n
    while k > 0:
        segs.append((prev[k], k - 1)); k = prev[k]
    return list(reversed(segs))

def main():
    geom = load_geom()
    groups = ["B04", "B05A_POOL1", "B06A_CONV2", "B07A_POOL2",
              "B08A_FC1", "B09A_FC2", "B10A_ARGMAX"]
    print("=== module totals ===")
    print("%-13s %5s %5s %5s %5s %5s %9s %5s" % ("group", "dev", "IC", "LED", "Q", "R", "ICareaM", "minB"))
    totals = {}
    for g in groups:
        p = os.path.join(AUTH, g + "_model.json")
        if not os.path.exists(p):
            print(g, "MISSING"); continue
        m = json.load(open(p, encoding="utf-8"))
        cnt = {}
        ic_area = 0.0
        for d in m["devices"]:
            cnt[d["kind"]] = cnt.get(d["kind"], 0) + 1
            if d["kind"] == "IC":
                ic_area += body_area(d, geom)
        totals[g] = (len(m["devices"]), cnt, ic_area)
        a1 = (IC_X1 - (IC_X0 + BAND_M2)) * (BOARD_H - 2 * EDGE)  # left vertical 64p
        a2 = (IC_X1 - IC_X0) * (BOARD_H - 2 * BAND_M2)
        print("%-13s %5d %5d %5d %5d %5d %9.2f  A1=%.2fM A2=%.2fM" %
              (g, len(m["devices"]), cnt.get("IC", 0), cnt.get("LED", 0),
               cnt.get("Q", 0), cnt.get("R", 0), ic_area / 1e6,
               a1 / 1e6, a2 / 1e6))
        print("   min boards by area: M1=%d M2=%d ; by LED(25/col)=%d" %
              (math.ceil(ic_area / a1), math.ceil(ic_area / a2),
               math.ceil(cnt.get("LED", 0) / 25)))

    print("\n=== current plan per board ===")
    for g in ["B04"] + groups[1:]:
        boards, d = load_plan(g)
        if not boards:
            print(g, "no plan"); continue
        m = json.load(open(os.path.join(AUTH, g + "_model.json"), encoding="utf-8"))
        ext = external_nets_for_boards(m, boards)
        areas = []
        leds = []
        for b in boards:
            a, l, _ = seg_stats(m, geom, b, set())
            areas.append(a); leds.append(l)
        seams = [s["n"] for s in d.get("seams", [])]
        print("%-13s boards=%-2d ic=%s" % (g, len(boards), [round(x/1e6,2) for x in areas]))
        print("   led=%s  ext_per_board=%s  seams=%s" %
              (leds, [len(x) for x in ext], seams))

if __name__ == "__main__":
    main()

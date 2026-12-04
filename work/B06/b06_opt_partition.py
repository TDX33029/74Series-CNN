#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-5 -> B06A-7~10 的离线划分搜索（无 EDA）。

方案骨架：
- B06A-7/8 承接 B06-5 全部 21 颗 LED + 20 个 Q + 40 个 R（C2 同 y 的前提）；
- 28 个 IC 分布在 B06A-7/8/9/10；
- 不新增板、不改 30p 链接缝、不改 19 槽、不改 B06A-1~6/10 顺序。
"""
import json, os, sys, random, math, collections, itertools
sys.path.insert(0, os.path.dirname(__file__))
import b06_partition as bp

OUT = os.path.join(bp.OUT, "b06_partition_best.json")
SEAM_CAP = 100
IC_CAP = bp.IC_CAP
LED_CAP = 25

# Board targets: (total IC count, driver group count, isolated count)
# cluster1 IC: B07 4 / B08 10 / B09 1
# cluster2 IC: B09 4 / B10 9
# all 21 LED driver groups: B07 12 / B08 9 (including LEDP1)
TARGETS = {
    "B07": {"ic1": 4, "ic2": 0, "drv": 12, "iso": 0},
    "B08": {"ic1": 10, "ic2": 0, "drv": 9, "iso": 1},
    "B09": {"ic1": 1, "ic2": 4, "drv": 0, "iso": 0},
    "B10": {"ic1": 0, "ic2": 9, "drv": 0, "iso": 0},
}
BNAMES = ["B07", "B08", "B09", "B10"]

def seam_delta(net, boards):
    """net 的 board 集合带来的接缝编号集合（1-based seam i|i+1）。"""
    if len(boards) < 2:
        return set()
    lo, hi = min(boards), max(boards)
    return set(range(lo, hi))

def main():
    B, S, c1, c2 = bp.load()
    src, units, net_dev = bp.build_units(B, S, c1, c2)
    boards = B["boards"]
    bno = {b["board"]: i + 1 for i, b in enumerate(boards)}
    # base board membership and baseline seam counts
    net_base = {}
    for b in boards:
        for n in b["nets"]:
            if n not in bp.POWER:
                net_base.setdefault(n, set()).add(bno[b["board"]])
    base = bp.baseline_seams(B)
    # only nets involving B06-5 units
    uid_of = {}
    for u in units:
        for d in u["devs"]:
            uid_of[d] = u["id"]
    net_units = collections.defaultdict(set)
    for n, ds in net_dev.items():
        for d in ds:
            net_units[n].add(uid_of[d])
    # board metadata
    board_info = {}
    for b in boards:
        no = bno[b["board"]]
        key = "B%02d" % no
        if key in TARGETS:
            board_info[key] = {
                "no": no,
                "ic_area": 0.0,
                "n_led": sum(1 for x in b["front"] if x["kind"] == "LED"),
                "n_dev": len(b["front"]) + len(b["back"]),
            }
    # Use plan ic_area for existing boards; fallback sum bbox from build? plan authoritative.
    plan_p = os.path.join(bp.ROOT, r"tools\split_rebuild_20261126\.work\auth\B06A_CONV2_plan.json")
    plan = json.load(open(plan_p, encoding="utf-8"))
    for pb in plan["boards"]:
        name = "B%02d" % pb["board_no"]
        if name in board_info:
            board_info[name]["ic_area"] = pb["ic_area"]
    # Build unit net group; note units with no net (RP1/LEDP1) don't affect seams.
    unit_by_id = {u["id"]: u for u in units}
    units_by_cluster_kind = {}
    for u in units:
        units_by_cluster_kind.setdefault((u["cluster"], u["kind"]), []).append(u["id"])

    def evaluate(assign):
        counts = list(base)
        for n, us in net_units.items():
            bs = set(net_base.get(n, set()))
            for u in us:
                bs.add(int(assign[u][1:]))
            for s in seam_delta(n, bs):
                counts[s - 1] += 1
            # subtract baseline contribution for this net (if it was present in B06A)
            base_bs = net_base.get(n, set())
            for s in seam_delta(n, base_bs):
                counts[s - 1] -= 1
        excess = sum(max(0, c - SEAM_CAP) for c in counts)
        add = sum(max(0, c - b) for c, b in zip(counts, base))
        # group resource
        ic_over = 0.0
        led_over = 0
        dev_count = collections.Counter()
        ic_count = collections.Counter()
        drv_count = collections.Counter()
        for u in units:
            b = assign[u["id"]]
            dev_count[b] += len(u["devs"])
            if u["kind"] == "IC":
                ic_count[b] += 1
            elif u["kind"] == "DRV":
                drv_count[b] += 1
        for b in BNAMES:
            used = board_info[b]["ic_area"] + sum(unit_by_id[u["id"]]["ic_area"] for u in units if assign[u["id"]] == b and u["kind"] == "IC")
            free = IC_CAP - board_info[b]["ic_area"]
            ic_over += max(0.0, used - IC_CAP)
            led_over += max(0, board_info[b]["n_led"] + sum(1 for u in units if assign[u["id"]] == b and u["led"] > 0) - LED_CAP)
        # count constraints exact
        count_pen = 0
        for b in BNAMES:
            t = TARGETS[b]
            if ic_count[b] != t["ic1"] + t["ic2"]: count_pen += abs(ic_count[b] - (t["ic1"] + t["ic2"])) * 1e6
            if drv_count[b] != t["drv"]: count_pen += abs(drv_count[b] - t["drv"]) * 1e6
        # weighted objective; seam additions are the main offline cost
        obj = (add * 1000.0 + excess * 1e9 + ic_over * 1000.0
               + led_over * 1e6 + count_pen)
        return obj, counts, add, excess, ic_over, led_over

    def initial():
        assign = {}
        # cluster1 IC
        c1_ic = [u["id"] for u in units if u["kind"] == "IC" and u["cluster"] == 1]
        c2_ic = [u["id"] for u in units if u["kind"] == "IC" and u["cluster"] == 2]
        # heuristic seeds: external net alignment; random pick within exact counts
        # U8129 to B09 (many B09 nets), U8002/U8015/U8156/U8043 to B07
        fixed = {"IC_U8129": "B09", "IC_U8002": "B07", "IC_U8015": "B07",
                 "IC_U8156": "B07", "IC_U8043": "B07"}
        for u in c1_ic: assign[u] = fixed.get(u)
        rem1 = [u for u in c1_ic if assign.get(u) is None]
        # fill B07 to 4, B08 to 10
        b07_n = sum(1 for u in c1_ic if assign.get(u) == "B07")
        b09_n = sum(1 for u in c1_ic if assign.get(u) == "B09")
        for u in rem1:
            if b07_n < 4:
                assign[u] = "B07"; b07_n += 1
            elif b09_n < 1:
                assign[u] = "B09"; b09_n += 1
            else:
                assign[u] = "B08"
        # cluster2 IC: put U8125/26/29/30 and U8041/U8049 on B09; rest B10
        b09 = {"IC_U8125", "IC_U8126", "IC_U8129", "IC_U8130", "IC_U8041", "IC_U8049"}
        for u in c2_ic:
            assign[u] = "B09" if u in b09 else "B10"
        # force exact c2 B09=4: choose 4 based on external B09 count; random fallback
        # use fixed set minus U8129 (cluster1) => 5; drop one to B10
        while sum(1 for u in c2_ic if assign[u] == "B09") > 4:
            # drop U8049 first? keep muxes on B09; drop U8041
            drop = next(u for u in c2_ic if assign[u] == "B09" and u != "IC_U8125")
            assign[drop] = "B10"
        # driver groups: assign to B07/B08 by LED net base; exact 12/9
        drv = [u["id"] for u in units if u["kind"] == "DRV"]
        for u in drv: assign[u] = "B07"
        # put 9 drivers with most B08/B09/B10 connectivity on B08
        def ext_score(u):
            sc = 0
            for n in net_units:
                if u in net_units[n]:
                    for b in net_base.get(n, set()):
                        if b == 8: sc += 1
            return sc
        for u in sorted(drv, key=ext_score, reverse=True)[:9]:
            assign[u] = "B08"
        # iso
        for u in units:
            if u["kind"] == "ISO":
                assign[u["id"]] = "B08" if u["id"] == "ISO_RP1" else "B08"
        return assign

    best = None
    for restart in range(12):
        assign = initial()
        if restart > 0:
            # perturb initial ICs and drivers but preserve counts
            for kind in ("IC", "DRV"):
                ids = [u["id"] for u in units if u["kind"] == kind]
                random.shuffle(ids)
            # random exact assignment for ICs by cluster
            for cl in (1, 2):
                ids = [u["id"] for u in units if u["kind"] == "IC" and u["cluster"] == cl]
                random.shuffle(ids)
                if cl == 1:
                    for u in ids[:4]: assign[u] = "B07"
                    for u in ids[4:5]: assign[u] = "B09"
                    for u in ids[5:]: assign[u] = "B08"
                else:
                    for u in ids[:4]: assign[u] = "B09"
                    for u in ids[4:]: assign[u] = "B10"
            drv = [u["id"] for u in units if u["kind"] == "DRV"]
            random.shuffle(drv)
            for u in drv[:12]: assign[u] = "B07"
            for u in drv[12:]: assign[u] = "B08"
        cur = evaluate(assign)[0]
        T = 50.0
        for it in range(25000):
            # choose move type
            if random.random() < 0.55:
                # swap two ICs of same cluster in allowed groups
                cl = random.choice([1, 2])
                ids = [u["id"] for u in units if u["kind"] == "IC" and u["cluster"] == cl]
                a, b = random.sample(ids, 2)
                if assign[a] != assign[b]:
                    tmp = dict(assign)
                    tmp[a], tmp[b] = tmp[b], tmp[a]
                    val = evaluate(tmp)[0]
                    if val < cur or random.random() < math.exp(-(val - cur) / max(T, 1e-9)):
                        assign = tmp; cur = val
            else:
                # swap drivers
                ids = [u["id"] for u in units if u["kind"] == "DRV"]
                a, b = random.sample(ids, 2)
                if assign[a] != assign[b]:
                    tmp = dict(assign)
                    tmp[a], tmp[b] = tmp[b], tmp[a]
                    val = evaluate(tmp)[0]
                    if val < cur or random.random() < math.exp(-(val - cur) / max(T, 1e-9)):
                        assign = tmp; cur = val
            T *= 0.9997
        res = evaluate(assign)
        if best is None or res[0] < best[0]:
            best = (res[0], dict(assign), res)
    obj, assign, res = best
    _, counts, add, excess, ic_over, led_over = res
    print("BEST obj", obj)
    print("seams base", base)
    print("seams new ", counts, "addition", add, "excess", excess)
    print("ic_over", ic_over, "led_over", led_over)
    for b in BNAMES:
        ids = [u["id"] for u in units if assign[u["id"]] == b]
        ic = [u for u in ids if unit_by_id[u]["kind"] == "IC"]
        drv = [u for u in ids if unit_by_id[u]["kind"] == "DRV"]
        area = sum(unit_by_id[u]["ic_area"] for u in ic)
        leds = sum(unit_by_id[u]["led"] for u in ids)
        print(b, "IC", len(ic), [u[3:] for u in ic], "ICarea", round(area),
              "DRV", len(drv), "LED", board_info[b]["n_led"] + leds,
              "devices", sum(len(unit_by_id[u]["devs"]) for u in ids))
    print("B07 ICs", [u["id"][3:] for u in units if unit_by_id[u["id"]]["kind"] == "IC" and assign[u["id"]] == "B07"])
    print("B08 ICs", [u["id"][3:] for u in units if unit_by_id[u["id"]]["kind"] == "IC" and assign[u["id"]] == "B08"])
    print("B09 ICs", [u["id"][3:] for u in units if unit_by_id[u["id"]]["kind"] == "IC" and assign[u["id"]] == "B09"])
    print("B10 ICs", [u["id"][3:] for u in units if unit_by_id[u["id"]]["kind"] == "IC" and assign[u["id"]] == "B10"])
    print("B07 DRV", [u["id"][5:] for u in units if unit_by_id[u["id"]]["kind"] == "DRV" and assign[u["id"]] == "B07"])
    print("B08 DRV", [u["id"][5:] for u in units if unit_by_id[u["id"]]["kind"] == "DRV" and assign[u["id"]] == "B08"])
    json.dump({"objective": obj, "base_seams": base, "new_seams": counts,
               "addition": add, "assign": assign,
               "targets": TARGETS,
               "board_led": {b: board_info[b]["n_led"] for b in BNAMES},
               "ic_area": {b: board_info[b]["ic_area"] for b in BNAMES}},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("written", OUT)

if __name__ == "__main__":
    main()

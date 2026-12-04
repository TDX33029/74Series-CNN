#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为 B06R 重新分配 30p x2 接缝引脚（离线，不碰 EDA）。

保持 10 个电源脚不动，仅把新增信号网填进原 SPARE 脚；
左右两侧（J3/J4 <-> J1/J2）使用同一套 pin->net，保证对插一致。
"""
import json, os, sys, collections
sys.path.insert(0, os.path.dirname(__file__))
import b06_partition as bp

ROOT = bp.ROOT
AUTH = os.path.join(ROOT, r"tools\split_rebuild_20261126\.work\auth")
OUT = bp.OUT
POWER = {"GND", "+5V", "+VLED"}

def main():
    build = json.load(open(os.path.join(OUT, "B06R_build.json"), encoding="utf-8"))
    # baseline maps 6..10
    base = {}
    for b in range(6, 11):
        base[b] = json.load(open(os.path.join(AUTH, "B06A_CONV2_connmap_b%d.json" % b), encoding="utf-8"))
    outmaps = {}
    for b in range(6, 11):
        outmaps[b] = {"board": b, "per_conn_sig": 50,
                      "up": {k: dict(v) for k, v in base[b].get("up", {}).items()},
                      "dn": {k: dict(v) for k, v in base[b].get("dn", {}).items()},
                      "n_up": base[b].get("n_up", 0), "n_dn": base[b].get("n_dn", 0)}
    seam_log = []
    for i in range(6, 10):  # seam i | i+1
        left, right = i, i + 1
        seam = {n for n in build["seam_lists"][i-1] if n not in POWER}
        # 左侧 dn 的 J3/J4 作为 canonical；现有网集合
        canonical = {k: dict(v) for k, v in outmaps[left]["dn"].items()}
        existing = {v for c in canonical.values() for v in c.values() if v not in POWER and not str(v).startswith("SPARE_")}
        missing = seam - existing
        stale = existing - seam
        if stale:
            print("WARN seam %d|%d stale nets in baseline: %s" % (left, right, sorted(stale)[:10]))
        # 清掉 stale 为 SPARE
        for c in canonical.values():
            for p, n in list(c.items()):
                if n in stale:
                    c[p] = "SPARE_" + p
        # 可填槽
        slots = []
        for cname, c in canonical.items():
            for p in range(11, 61):
                if str(c.get(str(p), "")).startswith("SPARE_"):
                    slots.append((cname, str(p)))
        new = sorted(missing)
        if len(new) > len(slots):
            raise RuntimeError("seam %d|%d new nets %d > slots %d" % (left, right, len(new), len(slots)))
        for n, (cname, p) in zip(new, slots):
            canonical[cname][p] = n
        # 右侧 up 使用相同 pin->net，键 J1/J2
        right_up = {"J1": dict(canonical["J3"]), "J2": dict(canonical["J4"])}
        # 左侧 dn 更新
        outmaps[left]["dn"] = canonical
        outmaps[right]["up"] = right_up
        outmaps[left]["n_dn"] = len(seam)
        outmaps[right]["n_up"] = len(seam)
        # 两侧逐脚一致性
        for lk, rk in (("J3", "J1"), ("J4", "J2")):
            if canonical[lk] != right_up[rk]:
                raise RuntimeError("mismatch %d|%d %s/%s" % (left, right, lk, rk))
        seam_log.append({"seam": "%d|%d" % (left, right), "n": len(seam),
                         "new": len(new), "slots": len(slots)})
        print("seam %d|%d n=%d new=%d" % (left, right, len(seam), len(new)))

    # board6 up unchanged; board10 dn empty
    outmaps[6]["n_up"] = outmaps[6].get("n_up", 0)
    outmaps[10]["n_dn"] = 0
    for b in range(6, 11):
        # 统计每侧唯一信号网数（不含电源/SPARE）
        for side in ("up", "dn"):
            nets = set()
            for c in outmaps[b][side].values():
                for v in c.values():
                    if v not in POWER and not str(v).startswith("SPARE_"):
                        nets.add(v)
            if side == "up":
                outmaps[b]["n_up"] = len(nets)
            else:
                outmaps[b]["n_dn"] = len(nets)
        outmaps[b]["seams"] = seam_log
        path = os.path.join(OUT, "B06R_connmap_b%d.json" % b)
        json.dump(outmaps[b], open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print("board", b, "up", outmaps[b]["n_up"], "dn", outmaps[b]["n_dn"], "->", path)

if __name__ == "__main__":
    main()

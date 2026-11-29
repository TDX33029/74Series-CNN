import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcb_land2 as L

DOC = "e24a9142b0f38e03"
G = "B04R_CONV1"
W, H = 3937.008, 3228.346


def main():
    win = L.cur_window()
    plan = L.load(os.path.join(L.AUTH, "%s_pcb_b1.json" % G))
    parts = {p["ref"]: p for p in plan["parts"]}
    cs = L.pcb_comps(win, DOC)
    by = {c["designator"]: c for c in cs}
    print("components", len(cs), flush=True)
    out = []
    for ref, c in by.items():
        b = c.get("bbox") or {}
        if not all(k in b for k in ("minX", "minY", "maxX", "maxY")):
            out.append((ref, "NOBBOX"))
            continue
        if b["minX"] < -0.01 or b["minY"] < -0.01 or b["maxX"] > W + 0.01 or b["maxY"] > H + 0.01:
            out.append((ref, "OUT %.1f %.1f %.1f %.1f" % (b["minX"], b["minY"], b["maxX"], b["maxY"])))
    print("out-of-board", len(out), out[:8], flush=True)

    # 同层本体重叠
    def rect(c):
        b = c["bbox"]
        return (b["minX"], b["minY"], b["maxX"], b["maxY"])

    ov = []
    for lay in (1, 2):
        arr = [(r, rect(c)) for r, c in by.items() if int(c.get("layer") or 1) == lay]
        for i in range(len(arr)):
            for j in range(i + 1, len(arr)):
                a, ra, b, rb = arr[i][0], arr[i][1], arr[j][0], arr[j][1]
                if min(ra[2], rb[2]) - max(ra[0], rb[0]) > 0.01 and min(ra[3], rb[3]) - max(ra[1], rb[1]) > 0.01:
                    ov.append((lay, a, b, round(min(ra[2], rb[2]) - max(ra[0], rb[0]), 2),
                               round(min(ra[3], rb[3]) - max(ra[1], rb[1]), 2)))
    print("same-layer overlaps", len(ov), ov[:8], flush=True)

    # 前后重叠（bbox 级，仅提示；真实判据是焊盘）
    cross = []
    fr = [(r, rect(c)) for r, c in by.items() if int(c.get("layer") or 1) == 1]
    bk = [(r, rect(c)) for r, c in by.items() if int(c.get("layer") or 1) == 2]
    for a, ra in fr:
        for b, rb in bk:
            if min(ra[2], rb[2]) - max(ra[0], rb[0]) > 0 and min(ra[3], rb[3]) - max(ra[1], rb[1]) > 0:
                cross.append((a, b, round(min(ra[2], rb[2]) - max(ra[0], rb[0]), 2),
                              round(min(ra[3], rb[3]) - max(ra[1], rb[1]), 2)))
    print("cross-layer bbox overlaps", len(cross), cross[:8], flush=True)

    # LED 最右 / J1 分离
    leds = [(r, rect(c)) for r, c in by.items() if r.startswith("LED")]
    print("LED", len(leds), "minX %.1f maxX %.1f" % (min(x[1][0] for x in leds), max(x[1][2] for x in leds)), flush=True)
    j = by.get("J1")
    print("J1 bbox", j and j["bbox"], "rot", j and j.get("rotation"), "layer", j and j.get("layer"), flush=True)

    # 背件 y 是否与 LED 同 y（容差 0.01）
    ledy = set(round((rect(c)[1] + rect(c)[3]) / 2, 1) for r, c in by.items() if r.startswith("LED"))
    bady = []
    for r, c in by.items():
        if int(c.get("layer") or 1) == 2:
            y = round((rect(c)[1] + rect(c)[3]) / 2, 1)
            if y not in ledy:
                bady.append((r, y))
    print("back y not LED y", len(bady), bady[:8], flush=True)

    # 背件同层最近间距（Q/R 本体）
    mind = 1e9
    mindpair = None
    for i, (a, ra) in enumerate(bk):
        for b, rb in bk[i + 1:]:
            dx = max(rb[0] - ra[2], ra[0] - rb[2], 0)
            dy = max(rb[1] - ra[3], ra[1] - rb[3], 0)
            d = (dx * dx + dy * dy) ** 0.5
            if d < mind:
                mind, minpair = d, (a, b, round(dx, 2), round(dy, 2))
    print("back min gap", round(mind, 2), minpair, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcb_land2 as L

DOC = "e24a9142b0f38e03"
G = "B04R_CONV1"


def main():
    win = L.cur_window()
    print("window", win)
    plan = L.load(os.path.join(L.AUTH, "%s_pcb_b1.json" % G))
    parts = {p["ref"]: p for p in plan["parts"]}
    conns = plan["conns"]
    comps = L.pcb_comps(win, DOC)
    byref = {c.get("designator"): c for c in comps}
    print("pcb comps", len(comps), "plan", len(parts), "conn", len(conns))
    miss = [r for r in list(parts) + list(conns) if r not in byref]
    if miss:
        print("MISS", miss[:10])
        return 2
    fail = []
    for i, (ref, p) in enumerate(sorted(parts.items())):
        c = byref[ref]
        patch = {}
        if int(c.get("rotation") or 0) % 360 != int(p.get("rot") or 0) % 360:
            patch["rotation"] = int(p["rot"])
        if int(c.get("layer") or 1) != int(p.get("layer") or 1):
            patch["layer"] = int(p["layer"])
        if patch:
            rc, out = L.cli(["pcb", "modify", "--window", win, "--doc", DOC,
                             "--id", c["primitiveId"], "--patch", json.dumps(patch)], 240)
            if rc != 0:
                fail.append((ref, "patch " + out[-80:]))
                continue
        ok, why = L.move_center_exact(win, DOC, ref, p["x"], p["y"])
        if not ok:
            fail.append((ref, why))
        if (i + 1) % 10 == 0:
            print("placed", i + 1, "fail", len(fail))
    print("parts done fail", len(fail), fail[:5])
    for cref, (cx, cy, clay) in conns.items():
        c = byref[cref]
        patch = {}
        if int(c.get("rotation") or 0) % 360 != 90:
            patch["rotation"] = 90
        if int(c.get("layer") or 1) != int(clay):
            patch["layer"] = int(clay)
        if patch:
            rc, out = L.cli(["pcb", "modify", "--window", win, "--doc", DOC,
                             "--id", c["primitiveId"], "--patch", json.dumps(patch)], 240)
            if rc != 0:
                fail.append((cref, "patch " + out[-80:]))
                continue
        ok, why = L.move_anchor_exact(win, DOC, cref, cx, cy)
        print("conn", cref, ok, why)
        if not ok:
            fail.append((cref, why))
    rc, out = L.cli(["doc", "reload", "--window", win, "--doc", DOC], 900)
    print("reload rc", rc, out[-80:].replace("\n", " "))
    comps2 = L.pcb_comps(win, DOC)
    by2 = {c.get("designator"): c for c in comps2}
    drift = []
    for ref in list(parts) + list(conns):
        c = by2.get(ref)
        if not c:
            drift.append((ref, "missing"))
            continue
        ctr = L.bbox_center(c)
        if ctr is None:
            drift.append((ref, "nobox"))
            continue
        if ref in conns:
            tx, ty = conns[ref][0], conns[ref][1]
        else:
            tx, ty = parts[ref]["x"], parts[ref]["y"]
        if abs(ctr[0] - tx) > 2.0 or abs(ctr[1] - ty) > 2.0:
            drift.append((ref, "%.2f,%.2f vs %.2f,%.2f" % (ctr[0], ctr[1], tx, ty)))
    print("verify", len(comps2), "drift", len(drift), drift[:8])
    return 0 if not fail and not drift else 1


if __name__ == "__main__":
    sys.exit(main())

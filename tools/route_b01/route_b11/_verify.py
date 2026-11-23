"""Zero-change + routing + DRC verification for B11-2_BUSFAB before/final dumps."""
import collections
import hashlib
import json
import math
from pathlib import Path

BASE = Path(r"D:\Document\tempPrj\74Series-CNN\tools\route_b01\route_b11")


def canon(o):
    return json.dumps(o, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def sha(o):
    return hashlib.sha256(canon(o).encode("utf-8")).hexdigest()


def comp_map(d):
    out = {}
    for c in d["components"]:
        key = c.get("designator", "") + "|" + str(c.get("primitiveId"))
        out[key] = {k: c.get(k) for k in ("primitiveId", "uniqueId", "designator", "name",
                                         "device", "layer", "x", "y", "rotation", "bbox", "pads")}
    return out


def main():
    b = json.load(open(BASE / "B11-2_BUSFAB_before.json", encoding="utf-8"))
    f = json.load(open(BASE / "B11-2_BUSFAB_final.json", encoding="utf-8"))
    capf = json.load(open(BASE / "B11-2_BUSFAB_final.json.capture.json", encoding="utf-8"))
    print("=== ZERO-CHANGE ===")
    cb, cf = comp_map(b), comp_map(f)
    print("components before/after:", len(cb), len(cf))
    only_b = sorted(set(cb) - set(cf))
    only_f = sorted(set(cf) - set(cb))
    changed = [k for k in set(cb) & set(cf) if canon(cb[k]) != canon(cf[k])]
    print("only-before", len(only_b), only_b[:5])
    print("only-after", len(only_f), only_f[:5])
    print("changed components", len(changed), changed[:10])
    print("component-set sha before/after:", sha(cb)[:16], sha(cf)[:16])
    print("outline before/after:", canon(b["outline"])[:200], "|", canon(f["outline"])[:200])
    print("outline identical:", canon(b["outline"]) == canon(f["outline"]))
    sb = sorted(canon(x) for x in b["silk"])
    sf = sorted(canon(x) for x in f["silk"])
    print("silk count before/after:", len(sb), len(sf))
    print("silk identical:", sb == sf)
    if sb != sf:
        print("  silk only-before:", [x[:120] for x in sb if x not in set(sf)][:3])
        print("  silk only-after:", [x[:120] for x in sf if x not in set(sb)][:3])

    print("=== ROUTING ===")
    print("layers before/after:", b["copperLayers"], f["copperLayers"])
    print("final capture identityVerified:", capf["capture"].get("identityVerified"))
    for key in ("lines", "arcs", "vias", "pours", "poured", "regions", "fills"):
        print("%s before/after:" % key, len(b["copper"][key]), len(f["copper"][key]))
    nets = set()
    for ln in f["copper"]["lines"]:
        if ln.get("net"):
            nets.add(ln["net"])
    bynet = collections.defaultdict(list)
    for c in f["components"]:
        for pad in c.get("pads", []):
            if pad.get("net"):
                bynet[pad["net"]].append(c["designator"])
    power = {"GND", "+5V", "+VLED"}
    sig = {n for n, v in bynet.items() if len(v) >= 2 and n not in power}
    print("signal nets with copper: %d/%d" % (len(sig & nets), len(sig)))
    print("uncovered signal nets:", sorted(sig - nets))
    print("power nets with copper:", sorted((power & nets)))

    # angle audit: H / V / 45 deg only (allow 0/45/90/135/180 tolerance)
    bad = []
    bins = collections.Counter()
    for ln in f["copper"]["lines"]:
        x1, y1 = ln.get("startX", ln.get("x1")), ln.get("startY", ln.get("y1"))
        x2, y2 = ln.get("endX", ln.get("x2")), ln.get("endY", ln.get("y2"))
        if None in (x1, y1, x2, y2):
            continue
        ang = math.degrees(math.atan2(float(y2) - float(y1), float(x2) - float(x1))) % 180
        m = min(ang, abs(ang - 45), abs(ang - 90), abs(ang - 135), abs(ang - 180))
        if m <= 0.6:
            bins["HV45"] += 1
        else:
            bad.append((round(ang, 2), ln.get("net")))
    print("track angle H/V/45:", bins["HV45"], "off-angle:", len(bad), bad[:6])

    print("=== DRC ===")
    for p in ("B11-2_BUSFAB_final_drc.json", "B11-2_BUSFAB_final_drc_window2.json"):
        t = open(BASE / p, encoding="utf-8", errors="replace").read()
        d = json.loads(t[t.find("{"): t.rfind("}") + 1])
        clr = sum(int(v) for k, v in (d.get("counts") or {}).items() if "clearance" in k.lower())
        short = sum(int(v) for k, v in (d.get("counts") or {}).items() if "short" in k.lower())
        print(p, "passed=", d.get("passed"), "total=", d.get("total"),
              "clearance=", clr, "short=", short, "counts=", d.get("counts"),
              "nativeResult=", "nativeResult" in d)
        # remaining connection errors by net
        cnets = collections.Counter()
        for row in d.get("violations", []) or []:
            if "Connection" in str(row.get("rule", "")):
                cnets[row.get("net", "?")] += 1
        if cnets:
            print("  remaining connection errors by net:", dict(cnets))
    so = json.loads((BASE / "_final_save.txt").read_text(encoding="utf-8")
                    [ (BASE / "_final_save.txt").read_text(encoding="utf-8").find("{"): ])
    print("final saved:", (so.get("result") or {}).get("saved"))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""B09-6_FC2 offline read-only verifier: compare before/final dumps + native DRCs.

Usage: python -I _verify_nochange.py
"""
import json
import os
import math
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
BEFORE = os.path.join(HERE, "B09-6_FC2_before.json")
FINAL = os.path.join(HERE, "B09-6_FC2_final.json")
DRCS = [os.path.join(HERE, "B09-6_FC2_final_drc.json"),
        os.path.join(HERE, "B09-6_FC2_final_drc_window2.json")]
PWR = {"GND", "+5V", "+VLED"}


def ispwr(n):
    return any(x == n or n.endswith("/" + x) for x in PWR)


def load(p):
    return json.load(open(p, encoding="utf-8"))


b = load(BEFORE)
f = load(FINAL)
print("===== B09-6_FC2 零变动与硬指标复核 =====")

# components full per-designator dict
def comps(d):
    return {c["designator"]: c for c in d["components"]}


cb, cf = comps(b), comps(f)
diff = [k for k in set(cb) | set(cf) if cb.get(k) != cf.get(k)]
print("元件: before=%d final=%d 全字段差异=%d" % (len(cb), len(cf), len(diff)))
for k in diff[:10]:
    print("  DIFF", k)
    print("   BEFORE", json.dumps(cb.get(k), ensure_ascii=False)[:400])
    print("   FINAL ", json.dumps(cf.get(k), ensure_ascii=False)[:400])

for key in ("outline", "silk", "rules"):
    same = b.get(key) == f.get(key)
    print("%s: 一致=%s" % (key, same))
    if not same:
        print("  BEFORE", json.dumps(b.get(key), ensure_ascii=False)[:500])
        print("  FINAL ", json.dumps(f.get(key), ensure_ascii=False)[:500])

print("铜层数: before=%s final=%s" % (b.get("copperLayers"), f.get("copperLayers")))
cu = f["copper"]
lines = cu["lines"]
print("走线=%d 过孔=%d arcs=%d pours=%d poured=%d fills=%d regions=%d" %
      (len(lines), len(cu.get("vias", [])), len(cu.get("arcs", [])),
       len(cu.get("pours", [])), len(cu.get("poured", [])),
       len(cu.get("fills", [])), len(cu.get("regions", []))))
kinds = Counter()
bad = []
for l in lines:
    dx = float(l["endX"]) - float(l["startX"])
    dy = float(l["endY"]) - float(l["startY"])
    ax, ay = abs(dx), abs(dy)
    if ay < 0.05 and ax > 0.05:
        k = "H"
    elif ax < 0.05 and ay > 0.05:
        k = "V"
    elif abs(ax - ay) < 0.05 and ax > 0.05:
        k = "D45"
    else:
        k = "OTHER"
        bad.append((l.get("net"), round(math.degrees(math.atan2(dy, dx)), 1)))
    kinds[k] += 1
std = kinds["H"] + kinds["V"] + kinds["D45"]
print("角度: H=%d V=%d D45=%d OTHER=%d  标准=%d/%d=%.1f%%" %
      (kinds["H"], kinds["V"], kinds["D45"], kinds["OTHER"], std, len(lines),
       100.0 * std / len(lines) if lines else 0))
for x in bad[:10]:
    print("  OTHER", x)

# components inside outline bbox
bb = f["outline"]["bbox"]
inb = sum(1 for c in f["components"]
          if bb["minX"] <= c["x"] <= bb["maxX"] and bb["minY"] <= c["y"] <= bb["maxY"])
print("元件在板内: %d/%d" % (inb, len(f["components"])))

for p in DRCS:
    if not os.path.exists(p):
        print("[%s] MISSING" % os.path.basename(p))
        continue
    t = open(p, encoding="utf-8", errors="replace").read().lstrip()
    d = json.JSONDecoder().raw_decode(t)[0]
    counts = d.get("counts", {})
    vs = d.get("violations", [])
    sig = [v for v in vs if v.get("net") and not ispwr(v["net"])]
    pwr = [v for v in vs if v.get("net") and ispwr(v["net"])]
    other = [v for v in vs if "net" not in v]
    print("[%s] counts=%s Clearance=%d 信号未连=%d 电源未连=%d 其它=%d" %
          (os.path.basename(p), counts, counts.get("Clearance Error", 0),
           len(sig), len(pwr), len(other)))
    if sig:
        print("  未布通信号网:", dict(Counter(v["net"].split("/")[-1] for v in sig)))

ok = (not diff and b.get("outline") == f.get("outline") and
      b.get("silk") == f.get("silk") and b.get("rules") == f.get("rules") and
      f.get("copperLayers") == 6 and len(cu.get("pours", [])) == 0 and
      len(cu.get("poured", [])) == 0 and len(cu.get("fills", [])) == 0 and
      len(cu.get("regions", [])) == 0 and kinds["OTHER"] == 0)
print("\n零变动+硬指标结论:", "PASS" if ok else "FAIL")

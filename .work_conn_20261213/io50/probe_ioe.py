import subprocess, os, json, time, math, collections

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
def loadj(fn):
    s = open(fn, encoding="utf-8", errors="replace").read()
    i = s.find('{'); d, _ = json.JSONDecoder().raw_decode(s[i:])
    return d.get("result") or d

comps = loadj(os.path.join(OUTDIR, "pcb_orphan_snapshot.json"))["components"]
pads = []
for c in comps:
    for p in c.get("pads") or []:
        w = float(p.get("width") or 63); h = float(p.get("height") or 63)
        if min(w, h) < 5: w = h = max(w, h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w, h) / 2.0, net=p.get("net") or "", pid=p.get("primitiveId") or ""))
lines = loadj(os.path.join(OUTDIR, "tracks_orphan_snapshot.json")).get("lines") or []
vr = loadj(os.path.join(OUTDIR, "vias_orphan_snapshot.json")); vias_list = (vr.get("vias") if isinstance(vr, dict) else vr) or []

def segd(px, py, t):
    x1, y1, x2, y2 = t["startX"], t["startY"], t["endX"], t["endY"]
    dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
    if L2 == 0: return math.hypot(px - x1, py - y1)
    tt = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(px - (x1 + tt * dx), py - (y1 + tt * dy))

ioe = {p["pin"]: p for p in pads if p["ds"] == "IOE"}
p2 = ioe["2"]
print("IOE.P2", p2)
cand = [t for t in lines if segd(p2["x"], p2["y"], t) < 400]
for t in cand:
    d = segd(p2["x"], p2["y"], t)
    lens = math.hypot(t["endX"] - t["startX"], t["endY"] - t["startY"])
    print(f" seg {t['primitiveId'][:10]} net={t.get('net')!r} layer={t['layer']} w={t.get('widthMil') or t.get('width')} len={lens:.0f} dToP2={d:.1f} ({t['startX']},{t['startY']})->({t['endX']},{t['endY']})")
    print(f"   endpoints vs P2: start d={math.hypot(t['startX']-p2['x'], t['startY']-p2['y']):.1f} end d={math.hypot(t['endX']-p2['x'], t['endY']-p2['y']):.1f}")
vcand = [v for v in vias_list if math.hypot(float(v["x"]) - p2["x"], float(v["y"]) - p2["y"]) < 400]
for v in vcand:
    print(f" via {v['primitiveId'][:10]} net={v.get('net')!r} ({v['x']},{v['y']}) d={math.hypot(float(v['x'])-p2['x'], float(v['y'])-p2['y']):.1f}")
print("all pads within 500 of P2:")
for p in pads:
    d = math.hypot(p["x"] - p2["x"], p["y"] - p2["y"])
    if d < 500:
        print(f"  {p['ds']}.{p['pin']} net={p['net']!r} ({p['x']:.0f},{p['y']:.0f}) d={d:.0f} r={p['r']:.0f}")
print("PROBE-DONE")

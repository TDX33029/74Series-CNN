import subprocess, os, json, math, collections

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

def pk(x, y): return (round(float(x), 1), round(float(y), 1))
# nodes per (layer, pt)
def epkey(t, which):
    x = t["startX"] if which == 0 else t["endX"]; y = t["startY"] if which == 0 else t["endY"]
    return (t["layer"], pk(x, y))
def segd(px, py, t):
    x1, y1, x2, y2 = t["startX"], t["startY"], t["endX"], t["endY"]
    dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
    if L2 == 0: return math.hypot(px - x1, py - y1)
    tt = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(px - (x1 + tt * dx), py - (y1 + tt * dy))

# degrees incl. T-touch and via
deg = collections.Counter()
for t in lines:
    deg[epkey(t, 0)] += 1; deg[epkey(t, 1)] += 1
by_layer = collections.defaultdict(list)
for t in lines: by_layer[t["layer"]].append(t)
touch = collections.defaultdict(int)
for t in lines:
    for which in (0, 1):
        x = t["startX"] if which == 0 else t["endX"]; y = t["startY"] if which == 0 else t["endY"]
        for s2 in by_layer[t["layer"]]:
            if s2["primitiveId"] == t["primitiveId"]: continue
            if segd(x, y, s2) < 0.6:
                touch[epkey(t, which)] += 1
via_xy = collections.Counter(pk(v["x"], v["y"]) for v in vias_list)
via_nodes = set()
for v in vias_list:
    for lay in (1, 2, 15, 16, 17, 18):
        via_nodes.add((lay, pk(v["x"], v["y"])))
pads_by_net = collections.defaultdict(list)
for i, p in enumerate(pads): pads_by_net[p["net"]].append(i)

leaves = []
for t in lines:
    for which in (0, 1):
        k = epkey(t, which)
        if deg[k] + touch.get(k, 0) > 1: continue
        if k in via_nodes: continue
        x = t["startX"] if which == 0 else t["endX"]; y = t["startY"] if which == 0 else t["endY"]
        # pad at this endpoint?
        pad_at = None
        for p in pads:
            if math.hypot(p["x"] - x, p["y"] - y) <= max(p["r"], 1.0):
                pad_at = p; break
        leaves.append((t, which, x, y, pad_at))
print(f"leaf endpoints={len(leaves)}  with-pad={sum(1 for z in leaves if z[4])}  BARE={sum(1 for z in leaves if not z[4])}")
bare = [z for z in leaves if not z[4]]
cnt_net = collections.Counter(z[0].get("net") or "" for z in bare)
print("bare leaves by net:", dict(cnt_net.most_common(20)))
for t, which, x, y, pa in bare[:60]:
    print(f" BARE seg {t['primitiveId'][:10]} net={t.get('net')!r} L{t['layer']} end=({x},{y}) seg=({t['startX']},{t['startY']})->({t['endX']},{t['endY']})")
# near-pad bare leaves (within 120 mil of a pad of another net)
near_other = []
for t, which, x, y, pa in bare:
    for p in pads:
        d = math.hypot(p["x"] - x, p["y"] - y)
        if d < 120 and (p["net"] or "") != (t.get("net") or ""):
            near_other.append((t, x, y, p, d)); break
print(f"bare leaves near other-net pad(<120): {len(near_other)}")
for t, x, y, p, d in near_other[:30]:
    print(f"  seg {t['primitiveId'][:10]} net={t.get('net')!r} end=({x},{y}) near {p['ds']}.{p['pin']} net={p['net']!r} d={d:.0f}")
ioe2 = [p for p in pads if p["ds"] == "IOE" and p["pin"] == "2"][0]
print("IOE.P2 bare leaves near:", [(z[0]["primitiveId"][:10], z[0].get("net"), z[1], round(math.hypot(z[2]-ioe2['x'], z[3]-ioe2['y']),1)) for z in bare if math.hypot(z[2]-ioe2['x'], z[3]-ioe2['y']) < 300])
json.dump({"bare": [{"pid": z[0]["primitiveId"], "net": z[0].get("net") or "", "layer": z[0]["layer"], "which": z[1], "x": z[2], "y": z[3]} for z in bare]},
          open(os.path.join(OUTDIR, "dangling_scan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("DANGLE-SCAN-DONE")

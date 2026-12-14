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

def pk(x, y): return (round(float(x), 1), round(float(y), 1))
def segd(px, py, t):
    x1, y1, x2, y2 = t["startX"], t["startY"], t["endX"], t["endY"]
    dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
    if L2 == 0: return math.hypot(px - x1, py - y1)
    tt = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(px - (x1 + tt * dx), py - (y1 + tt * dy))

LAY2PLAN = {1: 0, 2: 1, 15: 2, 16: 3, 17: 4, 18: 5}
# union over endpoints(same layer T) + vias + pads per net
def epkey(t, which):
    x = t["startX"] if which == 0 else t["endX"]; y = t["startY"] if which == 0 else t["endY"]
    return (t["layer"], pk(x, y))
by_net = collections.defaultdict(lambda: {"segs": [], "vias": []})
for t in lines: by_net[t.get("net") or ""]["segs"].append(t)
for v in vias_list: by_net[v.get("net") or ""]["vias"].append(v)
pads_by_net = collections.defaultdict(list)
for i, p in enumerate(pads): pads_by_net[p["net"]].append(i)

results = []
for net, data in sorted(by_net.items()):
    segs, vs = data["segs"], data["vias"]
    if not segs: continue
    parent = {}
    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    def uni(a, b):
        ra, rb = find(a), find(b)
        if ra != rb: parent[ra] = rb
    for t in segs: uni(epkey(t, 0), epkey(t, 1))
    by_layer = collections.defaultdict(list)
    for t in segs: by_layer[t["layer"]].append(t)
    for t in segs:
        for which in (0, 1):
            x = t["startX"] if which == 0 else t["endX"]; y = t["startY"] if which == 0 else t["endY"]
            for s2 in by_layer[t["layer"]]:
                if s2["primitiveId"] == t["primitiveId"]: continue
                if segd(x, y, s2) < 0.6: uni(epkey(t, which), epkey(s2, 0))
    vxy = set(pk(v["x"], v["y"]) for v in vs)
    for v in vs: uni(('v', pk(v["x"], v["y"])), ('vxy', pk(v["x"], v["y"])))
    for t in segs:
        for which in (0, 1):
            x = t["startX"] if which == 0 else t["endX"]; y = t["startY"] if which == 0 else t["endY"]
            if pk(x, y) in vxy: uni(epkey(t, which), ('vxy', pk(x, y)))
    # pads of this net: union to nearest endpoint/via within r
    pad_roots = {}
    for idx in pads_by_net.get(net, []):
        p = pads[idx]
        find(('pad', idx))
        best = None
        for t in segs:
            d = segd(p["x"], p["y"], t)
            if d <= p["r"]:
                uni(('pad', idx), epkey(t, 0))
                if best is None or d < best: best = d
        for v in vs:
            if math.hypot(float(v["x"]) - p["x"], float(v["y"]) - p["y"]) <= p["r"] + 6:
                uni(('pad', idx), ('vxy', pk(v["x"], v["y"])))
        pad_roots[idx] = find(('pad', idx))
    live_roots = set(pad_roots.values())
    # component -> segs
    comp = collections.defaultdict(list)
    for t in segs: comp[find(epkey(t, 0))].append(t)
    live_segs = set()
    for t in segs:
        if find(epkey(t, 0)) in live_roots: live_segs.add(t["primitiveId"])
    dead = [t for t in segs if t["primitiveId"] not in live_segs]
    live_vias = set(v["primitiveId"] for v in vs if find(('vxy', pk(v["x"], v["y"]))) in live_roots)
    dead_v = [v for v in vs if v["primitiveId"] not in live_vias]
    # bridge pruning within live set: iteratively cut leaf-to-leaf? simpler: report dead-only here
    n_pads = len(pads_by_net.get(net, []))
    if dead or dead_v:
        results.append((net, len(segs), len(vs), n_pads, dead, dead_v, live_roots))
        print(f"NET {net!r}: segs={len(segs)} vias={len(vs)} pads={n_pads} DEAD segs={len(dead)} vias={len(dead_v)}")
        for t in dead[:14]:
            print(f"   dead seg {t['primitiveId'][:10]} L{t['layer']} ({t['startX']},{t['startY']})->({t['endX']},{t['endY']}) len={math.hypot(t['endX']-t['startX'],t['endY']-t['startY']):.0f}")
        for v in dead_v[:6]:
            print(f"   dead via {v['primitiveId'][:10]} ({v['x']},{v['y']})")
print("nets with dead copper:", len(results), "total dead segs:", sum(len(r[4]) for r in results), "vias:", sum(len(r[5]) for r in results))
json.dump({"nets": [{"net": r[0], "dead_tracks": [t["primitiveId"] for t in r[4]], "dead_vias": [v["primitiveId"] for v in r[5]]} for r in results]},
          open(os.path.join(OUTDIR, "deadends_scan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("DEADEND-SCAN-DONE")

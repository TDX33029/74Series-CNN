import json, math, collections, os

OUTDIR = r".work_conn_20261213/io50"
def loadj(fn):
    s = open(fn, encoding="utf-8", errors="replace").read()
    i = s.find('{'); d, _ = json.JSONDecoder().raw_decode(s[i:])
    return d.get("result") or d

comps = loadj(os.path.join(OUTDIR, "pcb_orphan_verify_snapshot.json"))["components"]
pads = []
for c in comps:
    for p in c.get("pads") or []:
        w = float(p.get("width") or 63); h = float(p.get("height") or 63)
        if min(w, h) < 5: w = h = max(w, h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w, h) / 2.0, net=p.get("net") or ""))
lines = loadj(os.path.join(OUTDIR, "tracks_orphan_verify_snapshot.json")).get("lines") or []
vr = loadj(os.path.join(OUTDIR, "vias_orphan_verify_snapshot.json")); vias_list = (vr.get("vias") if isinstance(vr, dict) else vr) or []
print(f"pads={len(pads)} segs={len(lines)} vias={len(vias_list)}")

def seglen(t): return math.hypot(float(t["endX"])-float(t["startX"]), float(t["endY"])-float(t["startY"]))
per_net = collections.defaultdict(lambda: {"len": 0.0, "segs": 0, "vias": 0, "pts": []})
for t in lines:
    n = t.get("net") or ""
    d = per_net[n]
    d["len"] += seglen(t); d["segs"] += 1
    d["pts"].append((float(t["startX"]), float(t["startY"]))); d["pts"].append((float(t["endX"]), float(t["endY"])))
for v in vias_list:
    per_net[v.get("net") or ""]["vias"] += 1

sig = {n: d for n, d in per_net.items() if n and n not in ("GND", "+5V", "+VLED")}
print("\n== per-net total copper length (top 25 signal nets), mil/mm ==")
for n, d in sorted(sig.items(), key=lambda kv: -kv[1]["len"])[:25]:
    pts = d["pts"]
    spanx = (max(p[0] for p in pts) - min(p[0] for p in pts)) if pts else 0
    spany = (max(p[1] for p in pts) - min(p[1] for p in pts)) if pts else 0
    span = math.hypot(spanx, spany)
    print(f" {n:45s} total={d['len']:9.0f}mil ({d['len']*0.0254:6.1f}mm) span={span*0.0254:6.1f}mm segs={d['segs']:4d} vias={d['vias']}")

lens = sorted(d["len"] * 0.0254 for d in sig.values())
import statistics
print(f"\nsignal nets={len(sig)} total-len(mm): median={statistics.median(lens):.0f} p90={lens[int(len(lens)*0.9)]:.0f} max={lens[-1]:.0f}")
print(f"nets with total >150mm: {sum(1 for x in lens if x>150)}, >200mm: {sum(1 for x in lens if x>200)}")
vias_sorted = sorted((d["vias"], n) for n, d in sig.items())
print("vias-per-net max:", vias_sorted[-8:])

# pad-to-pad straight span per net
print("\n== widest pad span per net (top 15) ==")
byspan = []
for n in sig:
    pp = [p for p in pads if p["net"] == n]
    if len(pp) < 2: continue
    mx = 0
    for i in range(len(pp)):
        for j in range(i+1, len(pp)):
            mx = max(mx, math.hypot(pp[i]["x"]-pp[j]["x"], pp[i]["y"]-pp[j]["y"]))
    byspan.append((mx * 0.0254, n, len(pp)))
for s, n, k in sorted(byspan, reverse=True)[:15]:
    print(f" {n:45s} max-pad-span={s:6.1f}mm pads={k}")

# ---- same-layer parallel coupling ----
# normalize segment direction; grid index by layer, cell 100mil over bbox expanded
segs = []
for t in lines:
    n = t.get("net") or ""
    if not n or n in ("GND", "+5V", "+VLED"): continue
    x1, y1, x2, y2 = float(t["startX"]), float(t["startY"]), float(t["endX"]), float(t["endY"])
    L = math.hypot(x2-x1, y2-y1)
    if L < 1: continue
    segs.append(dict(net=n, layer=t["layer"], x1=x1, y1=y1, x2=x2, y2=y2, L=L,
                     ux=(x2-x1)/L, uy=(y2-y1)/L, pid=t["primitiveId"]))
by_layer = collections.defaultdict(list)
for s in segs: by_layer[s["layer"]].append(s)

CELL = 200.0
pair_overlap = collections.Counter()   # (netA,netB,layer,distbucket) -> overlap mil
pair_maxsingle = {}
for layer, ss in by_layer.items():
    grid = collections.defaultdict(list)
    for idx, s in enumerate(ss):
        for (x, y) in [(s["x1"], s["y1"]), (s["x2"], s["y2"])]:
            grid[(int(x//CELL), int(y//CELL))].append(idx)
    seen_pairs = set()
    for idx, a in enumerate(ss):
        cand = set()
        for (x, y) in [(a["x1"], a["y1"]), (a["x2"], a["y2"])]:
            ci, cj = int(x//CELL), int(y//CELL)
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    cand.update(grid.get((ci+di, cj+dj), ()))
        for jdx in cand:
            if jdx <= idx: continue
            b = ss[jdx]
            if a["net"] == b["net"]: continue
            key = (idx, jdx)
            if key in seen_pairs: continue
            seen_pairs.add(key)
            # parallel?
            cross = a["ux"]*b["uy"] - a["uy"]*b["ux"]
            if abs(cross) > 0.05: continue
            dot = a["ux"]*b["ux"] + a["uy"]*b["uy"]
            if dot < 0: bx1, by1, bx2, by2 = b["x2"], b["y2"], b["x1"], b["y1"]
            else: bx1, by1, bx2, by2 = b["x1"], b["y1"], b["x2"], b["y2"]
            # perpendicular distance from b start to a line
            vx, vy = bx1 - a["x1"], by1 - a["y1"]
            perp = abs(vx*(-a["uy"]) + vy*(a["ux"]))
            if perp > 40 or perp < 0.1: continue
            # overlap of projections on a axis
            pa1 = 0.0; pa2 = a["L"]
            pb1 = vx*a["ux"] + vy*a["uy"]
            pb2 = pb1 + b["L"] * (1 if dot >= 0 else -1) * (1 if dot >= 0 else 1)
            # recompute b projection properly with (possibly flipped) coords
            pb1 = (bx1-a["x1"])*a["ux"] + (by1-a["y1"])*a["uy"]
            pb2 = (bx2-a["x1"])*a["ux"] + (by2-a["y1"])*a["uy"]
            lo, hi = min(pb1, pb2), max(pb1, pb2)
            ov = min(pa2, hi) - max(pa1, lo)
            if ov <= 0: continue
            db = "d<=13" if perp <= 13.5 else ("13-19" if perp <= 19.5 else "19-40")
            na, nb = sorted([a["net"], b["net"]])
            k = (na, nb, layer, db)
            pair_overlap[k] += ov
            # single-run max: longest single segment-pair overlap
            kk = (na, nb, layer, db, a["pid"][:8], b["pid"][:8])
            if kk not in pair_maxsingle or ov > pair_maxsingle[kk]:
                pair_maxsingle[kk] = ov

print("\n== same-layer parallel coupling: total overlapped length per net-pair (top 20) ==")
agg = collections.Counter()
for (na, nb, layer, db), ov in pair_overlap.items():
    agg[(na, nb, db)] += ov
for (na, nb, db), ov in agg.most_common(20):
    print(f" {na:28s} <-> {nb:28s} {db:6s} total-overlap={ov*0.0254:7.1f}mm")
tight = {k: v for k, v in pair_overlap.items() if k[3] == "d<=13"}
print(f"\npairs(layer,dist<=13.5mil center) count={len(tight)}  total overlap>25mm: {sum(1 for v in tight.values() if v>1000)}  >50mm: {sum(1 for v in tight.values() if v>2000)}")
mx = sorted(pair_overlap.items(), key=lambda kv: -kv[1])[:12]
print("top single (pair,layer,dist) totals:")
for k, v in mx: print(f"  {k} {v*0.0254:.1f}mm")

# spacing distribution of parallel neighbors (center dist for overlapped >200mil pairs)
print("\nSI-ANALYSIS-DONE")

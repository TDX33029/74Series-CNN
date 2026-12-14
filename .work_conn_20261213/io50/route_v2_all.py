import json, math, collections, sys, time
sys.path.insert(0, r".work_subA_v41")
import astar as A
import numpy as np

OUTDIR = r".work_conn_20261213/io50"

def loadj(fn):
    s = open(fn, encoding="utf-8", errors="replace").read()
    i = s.find('{'); d, _ = json.JSONDecoder().raw_decode(s[i:])
    return d.get("result") or d

def seg_rect_edge(x1, y1, x2, y2, cx, cy, hw, hh):
    def seg_pt(px, py, sx, sy, ex, ey):
        dx, dy = ex - sx, ey - sy; L2 = dx * dx + dy * dy
        if L2 == 0: return math.hypot(px - sx, py - sy)
        t = max(0.0, min(1.0, ((px - sx) * dx + (py - sy) * dy) / L2))
        return math.hypot(px - (sx + t * dx), py - (sy + t * dy))
    for (x, y) in [(x1, y1), (x2, y2)]:
        if cx - hw <= x <= cx + hw and cy - hh <= y <= cy + hh: return -3.0
    edges = [(cx - hw, cy - hh, cx + hw, cy - hh), (cx + hw, cy - hh, cx + hw, cy + hh),
             (cx + hw, cy + hh, cx - hw, cy + hh), (cx - hw, cy + hh, cx - hw, cy - hh)]
    def seg_seg(a, b, c, d):
        return min(seg_pt(a[0], a[1], c[0], c[1], d[0], d[1]), seg_pt(b[0], b[1], c[0], c[1], d[0], d[1]),
                   seg_pt(c[0], c[1], a[0], a[1], b[0], b[1]), seg_pt(d[0], d[1], a[0], a[1], b[0], b[1]))
    return min(seg_seg((x1, y1), (x2, y2), (a, b), (c, d)) for a, b, c, d in edges) - 3.0

def mark_rect(mask, cx, cy, hw, hh, extra):
    R = extra
    i0, i1, j0, j1 = A._cellbox(cx - hw - R, cy - hh - R, 0)[0], A._cellbox(cx + hw + R, cy + hh + R, 0)[1], A._cellbox(cx - hw - R, cy - hh - R, 0)[2], A._cellbox(cx + hw + R, cy + hh + R, 0)[3]
    i0 = max(i0, A.KI0); i1 = min(i1, A.KI1); j0 = max(j0, A.KJ0); j1 = min(j1, A.KJ1)
    if i1 < i0 or j1 < j0: return
    xs = (np.arange(i0, i1 + 1) * A.G)[None, :]; ys = (np.arange(j0, j1 + 1) * A.G)[:, None]
    dx = np.maximum(np.maximum((cx - hw) - xs, 0), xs - (cx + hw))
    dy = np.maximum(np.maximum((cy - hh) - ys, 0), ys - (cy + hh))
    d2 = dx * dx + dy * dy
    sub = mask[j0 - A.KJ0:j1 - A.KJ0 + 1, i0 - A.KI0:i1 - A.KI0 + 1]
    np.logical_or(sub, d2 < R * R, out=sub)

# ---------- load current board ----------
comps = loadj(OUTDIR + r"/pcb_v2_current.json")["components"]
pads = []
for c in comps:
    for p in c.get("pads") or []:
        w = float(p.get("width") or 63); h = float(p.get("height") or 63)
        if min(w, h) < 5: w = h = max(w, h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w, h) / 2.0, net=p.get("net") or "", shape=str(p.get("shape") or ""),
                         rect=("RECT" in str(p.get("shape") or ""))))
lines_all = loadj(OUTDIR + r"/tracks_v2_current.json").get("lines") or []
vr = loadj(OUTDIR + r"/vias_v2_current.json")
vias_all = (vr.get("vias") if isinstance(vr, dict) else vr) or []
print("pads:", len(pads), "segs:", len(lines_all), "vias:", len(vias_all), flush=True)
rectpads = [p for p in pads if p["rect"]]
print("RECT pads:", len(rectpads), [(p["ds"], p["pin"], p["net"]) for p in rectpads], flush=True)

cleanup = json.load(open(OUTDIR + r"/v2_cleanup3.json", encoding="utf-8"))["results"]
contr = json.load(open(OUTDIR + r"/v2_contract.json", encoding="utf-8"))
del_pids = set(contr["del_seg_pids"]) | set(contr["del_via_pids"])
print("contracted deletions:", len(contr["del_seg_pids"]), "segs,", len(contr["del_via_pids"]), "vias", flush=True)

LAY2PLAN = {1: 0, 2: 1, 15: 2, 16: 3, 17: 4, 18: 5}
keep_lines = [t for t in lines_all if t["primitiveId"] not in del_pids]
keep_vias = [v for v in vias_all if v["primitiveId"] not in del_pids]
segs0 = [(float(t["startX"]), float(t["startY"]), float(t["endX"]), float(t["endY"]), LAY2PLAN[t["layer"]]) for t in keep_lines]
vias0 = [(float(v["x"]), float(v["y"])) for v in keep_vias]
M = A.Maps(pads, segs0, vias0)
for p in rectpads:
    mark_rect(M.pad_track, p["x"], p["y"], p["r"], p["r"], A.infl(9.0))
print("seeded obstacles: segs", len(segs0), "vias", len(vias0), flush=True)

byn = collections.defaultdict(list)
for p in pads: byn[p["net"]].append(p)

def rect_min(lines_, net):
    m = 1e9
    for ln in lines_:
        for p in rectpads:
            if p["net"] == net: continue
            v = seg_rect_edge(float(ln["X1"]), float(ln["Y1"]), float(ln["X2"]), float(ln["Y2"]), p["x"], p["y"], p["r"], p["r"])
            if v < m: m = v
    return m

def try_route(src, tgt, net):
    """try via_cost ladder; src/tgt are pad-like dicts with x,y,r (target end for junction pseudo-pad: r=6)."""
    ends = byn[net]
    found = None
    for vc in (90.0, 40.0, 160.0, 25.0, 300.0):
        tb, vb = M.for_net(ends)
        logd = {}
        r = A.astar(tb, vb, src, tgt, via_cost=vc, max_exp=6000000, log=logd)
        if r is None: continue
        lines_, vias_ = r
        mm = rect_min(lines_, net)
        if mm < 6.0: continue
        L = sum(math.hypot(l["X2"] - l["X1"], l["Y2"] - l["Y1"]) for l in lines_)
        if found is None or L < found[0]: found = (L, lines_, vias_, mm)
        break
    return found

t0 = time.time()
out_plan = {}
stats = {"ok": 0, "fail": {}}
only = sys.argv[1] if len(sys.argv) > 1 else None

def jpad(net, jp):
    return dict(ds="JUNC", pin="0", x=float(jp["x"]), y=float(jp["y"]), r=6.0, net=net)

for net in sorted(cleanup.keys()):
    if only and net not in only.split(","): continue
    info = cleanup[net]
    ends = byn[net]
    padmap = {(p["ds"], p["pin"]): p for p in ends}
    connected = [padmap[(d, pin)] for (d, pin, x, y) in info["connected"]]
    missing = [padmap[(d, pin)] for (d, pin, x, y) in info["missing"]]
    route_lines = []; route_vias = []; oknet = True; failwhy = None
    conns = list(connected)
    jpts = info.get("junction_pts") or []
    conns_full = conns + [jpad(net, jp) for jp in jpts]
    pending = list(missing)
    if not conns:
        # start from first missing pad (nearest to the IO end later); seed = first pad
        seed = pending.pop(0)
        conns = [seed]; conns_full = [seed]
    while pending:
        tgt = min(pending, key=lambda q: min(math.hypot(q["x"] - c["x"], q["y"] - c["y"]) for c in conns_full))
        found = None; found_src = None
        for src in conns_full:
            f = try_route(src, tgt, net)
            if f and (found is None or f[0] < found[0]):
                found = f; found_src = src
        if not found:
            oknet = False; failwhy = f"no RECT-clean path to {tgt['ds']}.{tgt['pin']} remaining={len(pending)}"
            break
        _, lines_, vias_, mm = found
        route_lines += lines_; route_vias += [list(v) for v in vias_]
        M.commit(lines_, vias_)
        conns_full.append(tgt); pending.remove(tgt)
        print(f"  {net} -> {tgt['ds']}.{tgt['pin']} from {found_src['ds']}.{found_src['pin']} segs+={len(lines_)} vias+={len(vias_)} rect_min={mm:.2f} t={time.time()-t0:.0f}s", flush=True)
    if oknet:
        mm = rect_min(route_lines, net)
        out_plan[net] = {"net": net, "width": 6, "lines": route_lines, "vias": route_vias, "failed": False}
        stats["ok"] += 1
        print(f"[{net}] OK segs={len(route_lines)} vias={len(route_vias)} rect_min={mm:.2f} t={time.time()-t0:.0f}s", flush=True)
    else:
        stats["fail"][net] = failwhy
        print(f"[{net}] FAIL {failwhy} t={time.time()-t0:.0f}s", flush=True)
    json.dump({"out": out_plan, "stats": stats}, open(OUTDIR + r"/v2_route_progress.json", "w", encoding="utf-8"))

entries = [out_plan[n] for n in sorted(out_plan)]
json.dump(entries, open(OUTDIR + r"/v2_route_plan.json", "w", encoding="utf-8"))
print("DONE ok:", stats["ok"], "fail:", stats["fail"], flush=True)
print("entries:", len(entries), "segs:", sum(len(e['lines']) for e in entries), "vias:", sum(len(e['vias']) for e in entries), flush=True)

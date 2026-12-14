import json, math, collections, sys, time
sys.path.insert(0, r".work_subA_v41")
import astar as A
import numpy as np

OUTDIR = r".work_conn_20261213/io50"

def loadj(fn):
    s = open(fn, encoding="utf-8", errors="replace").read()
    i = s.find('{'); d, _ = json.JSONDecoder().raw_decode(s[i:])
    return d.get("result") or d

def seg_rect_edge(x1,y1,x2,y2,cx,cy,hw,hh):
    def seg_pt(px,py,sx,sy,ex,ey):
        dx,dy=ex-sx,ey-sy; L2=dx*dx+dy*dy
        if L2==0: return math.hypot(px-sx,py-sy)
        t=max(0,min(1,((px-sx)*dx+(py-sy)*dy)/L2)); return math.hypot(px-(sx+t*dx),py-(sy+t*dy))
    for (x,y) in [(x1,y1),(x2,y2)]:
        if cx-hw<=x<=cx+hw and cy-hh<=y<=cy+hh: return -3.0
    edges=[(cx-hw,cy-hh,cx+hw,cy-hh),(cx+hw,cy-hh,cx+hw,cy+hh),(cx+hw,cy+hh,cx-hw,cy+hh),(cx-hw,cy+hh,cx-hw,cy-hh)]
    def seg_seg(a,b,c,d):
        return min(seg_pt(a[0],a[1],c[0],c[1],d[0],d[1]),seg_pt(b[0],b[1],c[0],c[1],d[0],d[1]),
                   seg_pt(c[0],c[1],a[0],a[1],b[0],b[1]),seg_pt(d[0],d[1],a[0],a[1],b[0],b[1]))
    return min(seg_seg((x1,y1),(x2,y2),(a,b),(c,d)) for a,b,c,d in edges)-3.0

def mark_rect(mask, cx, cy, hw, hh, extra):
    R=extra
    i0,i1,j0,j1=A._cellbox(cx-hw-R,cy-hh-R,0)[0],A._cellbox(cx+hw+R,cy+hh+R,0)[1],A._cellbox(cx-hw-R,cy-hh-R,0)[2],A._cellbox(cx+hw+R,cy+hh+R,0)[3]
    i0=max(i0,A.KI0); i1=min(i1,A.KI1); j0=max(j0,A.KJ0); j1=min(j1,A.KJ1)
    if i1<i0 or j1<j0: return
    xs=(np.arange(i0,i1+1)*A.G)[None,:]; ys=(np.arange(j0,j1+1)*A.G)[:,None]
    dx=np.maximum(np.maximum((cx-hw)-xs,0),xs-(cx+hw))
    dy=np.maximum(np.maximum((cy-hh)-ys,0),ys-(cy+hh))
    d2=dx*dx+dy*dy
    sub=mask[j0-A.KJ0:j1-A.KJ0+1, i0-A.KI0:i1-A.KI0+1]
    np.logical_or(sub, d2 < R*R, out=sub)

# --- live pads (post-IO) ---
comps = loadj(OUTDIR + r"/pcb_live_after_io.json")["components"]
pads = []
for c in comps:
    for p in c.get("pads") or []:
        w = float(p.get("width") or 63); h = float(p.get("height") or 63)
        if min(w,h) < 5: w = h = max(w,h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w,h)/2.0, net=p.get("net") or "", shape=str(p.get("shape") or ""),
                         rect=("RECT" in str(p.get("shape") or ""))))
print("pads:", len(pads), flush=True)
rectpads = [p for p in pads if p["rect"]]
print("RECT pads:", len(rectpads), [(p["ds"], p["pin"]) for p in rectpads], flush=True)

# --- current copper as obstacles ---
lines = loadj(OUTDIR + r"/tracks_now.json").get("lines") or []
LAY2PLAN = {1:0, 2:1, 15:2, 16:3, 17:4, 18:5}
segs0 = [(float(t["startX"]), float(t["startY"]), float(t["endX"]), float(t["endY"]), LAY2PLAN[t["layer"]]) for t in lines]
vias_r = loadj(OUTDIR + r"/vias_now.json")
vias_list = (vias_r.get("vias") if isinstance(vias_r, dict) else vias_r) or []
vias0 = [(float(v["x"]), float(v["y"])) for v in vias_list]
print("seed segs:", len(segs0), "vias:", len(vias0), flush=True)
M = A.Maps(pads, segs0, vias0)
# RECT pads: add rectangle-inflated marks to pad_track (circle underestimates corners)
for p in rectpads:
    hw = p["r"]; hh = p["r"]
    mark_rect(M.pad_track, p["x"], p["y"], hw, hh, A.infl(9.0))
print("RECT obstacles merged", flush=True)

# --- connectivity: which pads are missing per net (recompute same as analysis) ---
parent = {}
def find(a):
    parent.setdefault(a, a)
    while parent[a] != a:
        parent[a] = parent[parent[a]]; a = parent[a]
    return a
def union(a, b):
    ra, rb = find(a), find(b)
    if ra != rb: parent[ra] = rb
def ptkey(x, y): return ('pt', round(x,1), round(y,1))
for idx, p in enumerate(pads): find(('pad', idx))
for t in lines:
    union(ptkey(t["startX"], t["startY"]), ptkey(t["endX"], t["endY"]))
for vi, v in enumerate(vias_list):
    union(ptkey(float(v["x"]), float(v["y"])), ('via', vi))
pts = set()
for t in lines: pts.add((t["startX"], t["startY"])); pts.add((t["endX"], t["endY"]))
for v in vias_list: pts.add((float(v["x"]), float(v["y"])))
grid = collections.defaultdict(list)
for (x,y) in pts: grid[(int(x//100), int(y//100))].append((x,y))
for idx, p in enumerate(pads):
    Rr = p["r"] + 6
    gx, gy = int(p["x"]//100), int(p["y"]//100)
    for dx in (-1,0,1):
        for dy in (-1,0,1):
            for (x,y) in grid.get((gx+dx, gy+dy), []):
                if math.hypot(x-p["x"], y-p["y"]) <= Rr: union(('pad', idx), ptkey(x,y))
byn = collections.defaultdict(list)
for idx, p in enumerate(pads): byn[p["net"]].append(idx)
PWR = {'GND','+5V','+VLED'}
tasks = {}  # net -> list of missing pad dicts
for net, idxs in byn.items():
    if not net or net in PWR or len(idxs) < 2: continue
    roots = collections.Counter(find(('pad', i)) for i in idxs)
    if len(roots) > 1:
        mainroot = roots.most_common(1)[0][0]
        tasks[net] = [pads[i] for i in idxs if find(('pad', i)) != mainroot]
print("nets to complete:", len(tasks), "missing pads:", sum(len(v) for v in tasks.values()), flush=True)

def rect_min(lines_, net):
    m = 1e9
    for ln in lines_:
        for p in rectpads:
            if p["net"] == net: continue
            v = seg_rect_edge(float(ln["X1"]), float(ln["Y1"]), float(ln["X2"]), float(ln["Y2"]), p["x"], p["y"], p["r"], p["r"])
            if v < m: m = v
    return m

out = {}; stats = {"ok": 0, "fail": {}, "rect_min": {}}; t0 = time.time()
# order: nets with missing pads on NEW connectors first (short escapes), then by missing count desc; within net nearest missing first
IOD = {'IO_A_ADDR','IOB','IOC','IOD','IOE','IOF','IOG','IOH','IOI','IOJ','IOK'}
def netkey(item):
    net, ms = item
    newc = any(m["ds"] in IOD for m in ms)
    return (0 if newc else 1, -len(ms), net)
for net, missing in sorted(tasks.items(), key=netkey):
    ends = [pads[i] for i in byn[net]]
    # connected set starts as pads already in main group
    roots = collections.Counter(find(('pad', i)) for i in byn[net])
    mainroot = roots.most_common(1)[0][0]
    connected_ids = {id(pads[i]) for i in byn[net] if find(('pad', i)) == mainroot}
    conns = [p for p in ends if id(p) in connected_ids]
    route_lines = []; route_vias = []; oknet = True; failwhy = None
    pending = list(missing)
    while pending:
        tgt = min(pending, key=lambda q: min(math.hypot(q["x"]-c["x"], q["y"]-c["y"]) for c in conns))
        found = None
        for vc in (90.0, 40.0, 160.0, 25.0, 300.0):
            for src in conns:
                tb, vb = M.for_net(ends)
                r = A.astar(tb, vb, src, tgt, via_cost=vc, max_exp=6000000)
                if r is None: continue
                lines_, vias_ = r
                mm = rect_min(lines_, net)
                if mm < 6.0: continue
                L = sum(math.hypot(l["X2"]-l["X1"], l["Y2"]-l["Y1"]) for l in lines_)
                if found is None or L < found[0]: found = (L, lines_, vias_, mm)
            if found: break
        if not found:
            oknet = False; failwhy = f"no RECT-clean path to {tgt['ds']}.{tgt['pin']} remaining={len(pending)}"
            break
        _, lines_, vias_, mm = found
        route_lines += lines_; route_vias += [list(v) for v in vias_]
        M.commit(lines_, vias_)
        conns.append(tgt); pending.remove(tgt)
    if oknet:
        mm = rect_min(route_lines, net)
        out[net] = {"net": net, "width": 6, "lines": route_lines, "vias": route_vias, "failed": False}
        stats["ok"] += 1; stats["rect_min"][net] = round(mm, 2)
        print(f"[{net}] OK segs={len(route_lines)} vias={len(route_vias)} rect_min={mm:.2f} missing_was={len(missing)} t={time.time()-t0:.0f}s", flush=True)
    else:
        stats["fail"][net] = failwhy
        print(f"[{net}] FAIL {failwhy} t={time.time()-t0:.0f}s", flush=True)
    json.dump({"out": out, "stats": stats}, open(OUTDIR + r"/residual_progress.json", "w", encoding="utf-8"))

json.dump({"out": out, "stats": stats}, open(OUTDIR + r"/residual_result.json", "w", encoding="utf-8"))
entries = [out[n] for n in sorted(out)]
json.dump(entries, open(OUTDIR + r"/residual_plan.json", "w", encoding="utf-8"))
print("DONE ok:", stats["ok"], "/", len(tasks), "fail:", stats["fail"])
print("entries:", len(entries), "segs:", sum(len(e['lines']) for e in entries), "vias:", sum(len(e['vias']) for e in entries))

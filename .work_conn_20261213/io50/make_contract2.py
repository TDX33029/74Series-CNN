import json, math, collections

OUTDIR = r".work_conn_20261213/io50"

def loadj(fn):
    s = open(fn, encoding="utf-8", errors="replace").read()
    i = s.find('{'); d, _ = json.JSONDecoder().raw_decode(s[i:])
    return d.get("result") or d

comps = loadj(OUTDIR + r"/pcb_v2_current.json")["components"]
pads = []
for c in comps:
    for p in c.get("pads") or []:
        w = float(p.get("width") or 63); h = float(p.get("height") or 63)
        if min(w, h) < 5: w = h = max(w, h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w, h) / 2.0, net=p.get("net") or ""))
lines = loadj(OUTDIR + r"/tracks_v2_current.json").get("lines") or []
vr = loadj(OUTDIR + r"/vias_v2_current.json")
vias_list = (vr.get("vias") if isinstance(vr, dict) else vr) or []
cleanup = json.load(open(OUTDIR + r"/v2_cleanup3.json", encoding="utf-8"))["results"]
byn = collections.defaultdict(list)
for p in pads: byn[p["net"]].append(p)
seg_by_pid = {t["primitiveId"]: t for t in lines}
via_by_pid = {v["primitiveId"]: v for v in vias_list}
seg_by_net = collections.defaultdict(list)
for t in lines: seg_by_net[t["net"]].append(t)
vrj = OUTDIR + r"/v2_cleanup3.json"

def pk(x, y): return (round(float(x), 1), round(float(y), 1))

delete_seg_pids = set()
delete_via_pids = set()
report = {}

for net, info in cleanup.items():
    if info["mode"] != "prune3": continue
    padmap = {(p["ds"], p["pin"]): p for p in byn[net]}
    connected = [padmap[(d, pin)] for (d, pin, x, y) in info["connected"]]
    ls = seg_by_net.get(net, [])
    # node graph (layer-agnostic)
    adj = collections.defaultdict(set)
    for t in ls:
        a, b = pk(t["startX"], t["startY"]), pk(t["endX"], t["endY"])
        adj[a].add(b); adj[b].add(a)
    comp = {}
    cid = 0
    for n in list(adj.keys()):
        if n in comp: continue
        stack = [n]; comp[n] = cid
        while stack:
            u = stack.pop()
            for w in adj[u]:
                if w not in comp: comp[w] = cid; stack.append(w)
        cid += 1
    def touch_comp(pi):
        p = connected[pi] if isinstance(pi, int) else pi
        cs = set()
        for n in adj.keys():
            if math.hypot(n[0] - p["x"], n[1] - p["y"]) <= p["r"] + 6:
                cs.add(comp[n])
        return cs
    main_comps = set()
    for p in connected: main_comps |= touch_comp(p)
    # terminal points: endpoints within r+6 of connected pads (in ANY component)
    def is_term(pt):
        for p in connected:
            if math.hypot(pt[0] - p["x"], pt[1] - p["y"]) <= p["r"] + 6: return True
        return False
    # main-subgraph leaf stripping (terminals protected)
    main_nodes = {n for n, c in comp.items() if c in main_comps}
    alive = set(main_nodes)
    changed = True
    while changed:
        changed = False
        for n in list(alive):
            if is_term(n): continue
            if sum(1 for w in adj[n] if w in alive) <= 1:
                alive.discard(n); changed = True
    # surviving segs: within main subgraph AND both endpoints alive
    surv = []
    for t in ls:
        a, b = pk(t["startX"], t["startY"]), pk(t["endX"], t["endY"])
        in_main = comp.get(a) in main_comps and comp.get(b) in main_comps
        if in_main and a in alive and b in alive:
            surv.append(t)
        else:
            delete_seg_pids.add(t["primitiveId"])
    # junction overrides: deleted segs (that were in main comps) endpoints touching surviving segs
    surv_pts = {}
    for t in surv:
        for e in [(t["startX"], t["startY"]), (t["endX"], t["endY"])]:
            surv_pts[pk(*e)] = t["layer"]
    jov = []
    seen_j = set()
    for pid in list(delete_seg_pids):
        t = seg_by_pid[pid]
        if t["net"] != net: continue
        a, b = pk(t["startX"], t["startY"]), pk(t["endX"], t["endY"])
        if comp.get(a) not in main_comps and comp.get(b) not in main_comps: continue
        for pt in (a, b):
            if pt in surv_pts and pt not in seen_j:
                seen_j.add(pt)
                jov.append({"x": pt[0], "y": pt[1], "layer": surv_pts[pt]})
    # vias of this net: keep iff via point is endpoint of a surviving seg; else if in main-comp area and surviving-adjacent keep as junction via: rule = keep if point in surv_pts
    keep_v = 0
    for v in vias_list:
        if v.get("net") != net: continue
        if pk(float(v["x"]), float(v["y"])) in surv_pts:
            keep_v += 1
        else:
            delete_via_pids.add(v["primitiveId"])
    report[net] = {"mode": "contract2", "main_comps": sorted(main_comps), "n_main_nodes": len(main_nodes),
                   "alive": len(alive), "surv_segs": len(surv), "del_segs": len(ls) - len(surv),
                   "keep_vias": keep_v, "junction_overrides": jov}
    print(f"{net:38s} mainComps={sorted(main_comps)} survS={len(surv)} delS={len(ls)-len(surv)} keepV={keep_v} jov={len(jov)}", flush=True)

contract = {"del_seg_pids": sorted(delete_seg_pids), "del_via_pids": sorted(delete_via_pids),
            "report": report}
json.dump(contract, open(OUTDIR + r"/v2_contract2.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("CONTRACT2 del_segs:", len(delete_seg_pids), "del_vias:", len(delete_via_pids), flush=True)

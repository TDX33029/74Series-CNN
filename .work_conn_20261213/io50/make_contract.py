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

def pk(x, y): return (round(float(x), 1), round(float(y), 1))

delete_seg_pids = set()
delete_via_pids = set()
junction_overrides = {}  # net -> list of {x,y,layer}

for net, info in cleanup.items():
    if info["mode"] != "prune3": continue
    padmap = {(p["ds"], p["pin"]): p for p in byn[net]}
    connected_pads = [padmap[(d, pin)] for (d, pin, x, y) in info["connected"]]
    ls = seg_by_net.get(net, [])
    keep = info["keep_segs"]
    keep_pids = {k["pid"] for k in keep}
    dropped = [seg_by_pid[k["pid"]] for k in info["del_segs"]]
    # contract deletions: cleanup3 del + residual stub chains
    deg = collections.Counter()
    for t in ls:
        deg[pk(t["startX"], t["startY"])] += 1; deg[pk(t["endX"], t["endY"])] += 1
    alive_pids = set(keep_pids)
    def in_alive(t):
        return t["primitiveId"] in alive_pids
    segs_alive = [seg_by_pid[p] for p in keep_pids]
    deg2 = collections.Counter()
    for t in segs_alive:
        deg2[pk(t["startX"], t["startY"])] += 1; deg2[pk(t["endX"], t["endY"])] += 1
    # terminals: endpoints within r+6 of a connected pad ONLY (via points are ordinary joints, not terminals)
    def is_terminal(pt):
        for p in connected_pads:
            if math.hypot(pt[0] - p["x"], pt[1] - p["y"]) <= p["r"] + 6: return True
        return False
    # leaf-strip within keep set (excluding terminals)
    changed = True
    removed = set()
    while changed:
        changed = False
        d2 = collections.Counter()
        for t in segs_alive:
            if t["primitiveId"] in removed: continue
            d2[pk(t["startX"], t["startY"])] += 1; d2[pk(t["endX"], t["endY"])] += 1
        for t in segs_alive:
            if t["primitiveId"] in removed: continue
            for e in [(t["startX"], t["startY"]), (t["endX"], t["endY"])]:
                pt = pk(*e)
                if d2[pt] <= 1 and not is_terminal(pt):
                    removed.add(t["primitiveId"]); changed = True; break
    stub_del = [seg_by_pid[p] for p in removed]
    for t in stub_del: delete_seg_pids.add(t["primitiveId"])
    for k in info["del_segs"]: delete_seg_pids.add(k["pid"])
    for k in info["del_vias"]: delete_via_pids.add(k["pid"])
    # junction overrides: parent endpoints of removed stubs (the far end that remains alive)
    surv_pids = keep_pids - removed
    surv_pts = {}
    for p in surv_pids:
        t = seg_by_pid[p]
        for e in [(t["startX"], t["startY"]), (t["endX"], t["endY"])]:
            surv_pts[pk(*e)] = t["layer"]
    jov = []
    for t in stub_del:
        for e in [(t["startX"], t["startY"]), (t["endX"], t["endY"])]:
            pt = pk(*e)
            if pt in surv_pts:
                jov.append({"x": pt[0], "y": pt[1], "layer": surv_pts[pt]})
    # also terminals endpoints must be junctions anyway (already in cleanup3 junction list)
    junction_overrides[net] = {"stub_del": [t["primitiveId"] for t in stub_del], "junctions": jov,
                               "n_surviving": len(surv_pids)}
    print(f"{net:38s} keep={len(keep)} stub_del={len(stub_del)} surv={len(surv_pids)} jov={len(jov)}", flush=True)

# delete-all nets: all their segs (none exist) - nothing
# also: keep_vias of prune3 nets whose point no longer touches surviving segs AND not a terminal -> delete
surviving_seg_pts = set()
for t in lines:
    if t["primitiveId"] not in delete_seg_pids:
        surviving_seg_pts.add(pk(t["startX"], t["startY"])); surviving_seg_pts.add(pk(t["endX"], t["endY"]))
for net, info in cleanup.items():
    if info["mode"] != "prune3": continue
    for kv in info["keep_vias"]:
        v = via_by_pid[kv["pid"]]
        if pk(float(v["x"]), float(v["y"])) not in surviving_seg_pts:
            delete_via_pids.add(kv["pid"])
            print(f"  via orphan delete {net} {kv['pid']}", flush=True)

contract = {
    "del_seg_pids": sorted(delete_seg_pids),
    "del_via_pids": sorted(delete_via_pids),
    "junction_overrides": junction_overrides,
    "notes": "prune3 del_segs/del_vias + leaf-stub contraction toward IO old ends, terminals=pads(r+6)/via-coincident endpoints",
}
json.dump(contract, open(OUTDIR + r"/v2_contract.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("CONTRACT del_segs:", len(delete_seg_pids), "del_vias:", len(delete_via_pids), flush=True)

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
                         r=max(w, h) / 2.0, net=p.get("net") or "", shape=str(p.get("shape") or ""),
                         rect=("RECT" in str(p.get("shape") or "")), layer=p.get("layer")))
lines = loadj(OUTDIR + r"/tracks_v2_current.json").get("lines") or []
vr = loadj(OUTDIR + r"/vias_v2_current.json")
vias_list = (vr.get("vias") if isinstance(vr, dict) else vr) or []
print("pads", len(pads), "segs", len(lines), "vias", len(vias_list), flush=True)

TENET = set()
PRE = "/B12_S10_TOP_IO/"
TENET.update(f"{PRE}H_A{i}" for i in range(16))
TENET.update(f"{PRE}H_D{i}" for i in range(8))
TENET.update([f"{PRE}H_LOAD_NOE", f"{PRE}H_LOAD_NWE", f"{PRE}CLK_SEL", "LOAD_EN",
              f"{PRE}RESET_RAW", f"{PRE}START_RAW", "RESET_N", f"{PRE}OSC_OUT", f"{PRE}EXT_CLK_IN",
              "BUSY", "DONE", "RESULT_VALID", "IMAGE_READY", "MODEL_READY",
              "RESULT0", "RESULT1", "RESULT2", "RESULT3",
              "ERROR", "ERROR_CODE0", "ERROR_CODE1", "ERROR_CODE2", "ERROR_CODE3",
              "IMAGE_DONE_N", "MODEL_DONE_N"])
TENET.update(f"{PRE}H_MEM_SEL{i}" for i in range(5))

def pk(x, y): return ('pt', round(float(x), 1), round(float(y), 1))
def seg_dist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
    if L2 == 0: return math.hypot(px - x1, py - y1)
    tt = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(px - (x1 + tt * dx), py - (y1 + tt * dy))

byn_segs = collections.defaultdict(list)
for t in lines: byn_segs[t["net"]].append(t)
byn = collections.defaultdict(list)
for idx, p in enumerate(pads): byn[p["net"]].append(idx)
via_by_net = collections.defaultdict(list)
for vi, v in enumerate(vias_list): via_by_net[v.get("net")].append((vi, v))

report = {}
for net in sorted(TENET):
    idxs = byn.get(net, [])
    if len(idxs) < 2: continue
    ls = byn_segs.get(net, [])
    vs = via_by_net.get(net, [])
    # node key: (x,y,layer-agnostic) - via nodes collapse layers at a point
    adj = collections.defaultdict(list)
    segmap = {}
    for t in ls:
        a, b = pk(t["startX"], t["startY"]), pk(t["endX"], t["endY"])
        adj[a].append(b); adj[b].append(a)
        segmap.setdefault((a, b), []).append(t); segmap.setdefault((b, a), []).append(t)
    # via bridging: all endpoints at via xy already same pk node -> connected. nothing extra needed.
    # T-junctions: endpoint on other segment body (same layer only matters electrically across layers via pads/vias; taps same-net any layer would short layers - ignore cross-layer taps)
    for t in ls:
        for (ex, ey) in [(t["startX"], t["startY"]), (t["endX"], t["endY"])]:
            en = pk(ex, ey)
            for s in ls:
                if s["primitiveId"] == t["primitiveId"] or s["layer"] != t["layer"]: continue
                if seg_dist(ex, ey, s["startX"], s["startY"], s["endX"], s["endY"]) < 0.6:
                    a, b = pk(s["startX"], s["startY"]), pk(s["endX"], s["endY"])
                    adj[en].append(a); adj[a].append(en)
                    adj[en].append(b); adj[b].append(en)
    # components
    comp = {}
    cid = 0
    for n in list(adj.keys()):
        if n in comp: continue
        stack = [n]; comp[n] = cid
        while stack:
            u = stack.pop()
            for w in adj.get(u, []):
                if w not in comp: comp[w] = cid; stack.append(w)
        cid += 1
    def touch(pi):
        p = pads[pi]; Rr = p["r"] + 6
        s = set()
        for n in adj.keys():
            if math.hypot(n[1] - p["x"], n[2] - p["y"]) <= Rr: s.add(n)
        for vi, v in vs:
            if math.hypot(float(v["x"]) - p["x"], float(v["y"]) - p["y"]) <= Rr:
                s.add(pk(float(v["x"]), float(v["y"])))
        return s
    touches = {i: touch(i) for i in idxs}
    ppar = {i: i for i in idxs}
    def findp(a):
        while ppar[a] != a: ppar[a] = ppar[ppar[a]]; a = ppar[a]
        return a
    bycomp = collections.defaultdict(list)
    for i in idxs:
        for n in touches[i]:
            if n in comp: bycomp[comp[n]].append(i)
    for c, members in bycomp.items():
        r0 = findp(members[0])
        for m in members[1:]: ppar[findp(m)] = r0
    groups = collections.defaultdict(list)
    for i in idxs: groups[findp(i)].append(i)
    sizes = sorted((len(v) for v in groups.values()), reverse=True)
    main_root = max(groups, key=lambda k: len(groups[k]))
    main_pads = groups[main_root]
    main_comps = set()
    for i in main_pads:
        for n in touches[i]:
            if n in comp: main_comps.add(comp[n])
    # pad-reached components: which graph comps contain >=1 main-pad touch AND >=... all main comps are trunk candidates.
    # keep segs in main comps that lie on paths between DEGREES: simpler & safe: keep ALL segs in main comps
    # (they form the connected trunk/branches serving reached pads; dangling branch stubs within main comp are
    #  retained only if comp also touches >=2 main pads... a branch spur inside a trunk comp would remain as dead-end
    #  copper - acceptable but let's prune leaves iteratively within main subgraph, terminals = touch nodes of main pads)
    terms = set()
    for i in main_pads:
        for n in touches[i]:
            if n in adj: terms.add(n)
    # main subgraph nodes
    main_nodes = {n for n, c in comp.items() if c in main_comps}
    alive = set(main_nodes)
    deg = collections.Counter()
    for n in alive:
        deg[n] = sum(1 for w in adj[n] if w in alive)
    changed = True
    while changed:
        changed = False
        for n in list(alive):
            if n in terms: continue
            d = sum(1 for w in adj[n] if w in alive)
            if d <= 1:
                alive.discard(n); changed = True
    keep_segs = []
    del_segs = []
    for t in ls:
        a, b = pk(t["startX"], t["startY"]), pk(t["endX"], t["endY"])
        if a in alive and b in alive or (a in alive or b in alive) and (a in main_nodes and b in main_nodes):
            # segment kept if both endpoints in pruned-alive set
            if a in alive and b in alive: keep_segs.append(t)
            else: del_segs.append(t)
        else:
            del_segs.append(t)
    keep_vias = []; del_vias = []
    for vi, v in vs:
        vn = pk(float(v["x"]), float(v["y"]))
        if vn in alive: keep_vias.append(v)
        else: del_vias.append(v)
    # junction points for new copper: endpoints of kept segs + via points (layer: first kept seg layer at that point, else 1)
    jpts = {}
    for t in keep_segs:
        for (ex, ey) in [(t["startX"], t["startY"]), (t["endX"], t["endY"])]:
            jpts[(float(ex), float(ey))] = t["layer"]
    for v in keep_vias:
        jpts.setdefault((float(v["x"]), float(v["y"])), 1)
    junction_list = sorted([{"x": k[0], "y": k[1], "layer": lay} for k, lay in jpts.items()], key=lambda d: (d["x"], d["y"], d["layer"]))
    mode = "prune3" if len(main_pads) >= 2 else "delete-all"
    if mode == "delete-all":
        keep_segs, keep_vias, junction_list = [], [], []
        del_segs, del_vias = ls, [v for _, v in vs]
    report[net] = {
        "mode": mode, "groups_sizes": sizes,
        "connected": [(pads[i]["ds"], pads[i]["pin"], pads[i]["x"], pads[i]["y"]) for i in main_pads] if mode != "delete-all" else [],
        "missing": [(pads[i]["ds"], pads[i]["pin"], pads[i]["x"], pads[i]["y"]) for i in idxs if i not in main_pads] if mode != "delete-all" else [(pads[i]["ds"], pads[i]["pin"], pads[i]["x"], pads[i]["y"]) for i in idxs],
        "keep_segs": [{"pid": t["primitiveId"], "layer": t["layer"], "seg": [t["startX"], t["startY"], t["endX"], t["endY"]]} for t in keep_segs],
        "del_segs": [{"pid": t["primitiveId"], "layer": t["layer"], "seg": [t["startX"], t["startY"], t["endX"], t["endY"]]} for t in del_segs],
        "keep_vias": [{"pid": v["primitiveId"], "x": v["x"], "y": v["y"]} for v in keep_vias],
        "del_vias": [{"pid": v["primitiveId"], "x": v["x"], "y": v["y"]} for v in del_vias],
        "junction_pts": junction_list,
    }
    print(f"{net:38s} {mode:10s} groups={sizes} keepS={len(keep_segs)} delS={len(del_segs)} keepV={len(keep_vias)} delV={len(del_vias)} jpts={len(junction_list)}", flush=True)

tk = sum(len(r["keep_segs"]) for r in report.values()); td = sum(len(r["del_segs"]) for r in report.values())
tvk = sum(len(r["keep_vias"]) for r in report.values()); tvd = sum(len(r["del_vias"]) for r in report.values())
print(f"TOTAL keepS={tk} delS={td} keepV={tvk} delV={tvd}", flush=True)
json.dump({"results": report}, open(OUTDIR + r"/v2_cleanup3.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("WROTE v2_cleanup3.json", flush=True)

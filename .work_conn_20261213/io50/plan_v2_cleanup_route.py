import json, math, collections

OUTDIR = r".work_conn_20261213/io50"

def loadj(fn):
    s = open(fn, encoding="utf-8", errors="replace").read()
    i = s.find('{'); d, _ = json.JSONDecoder().raw_decode(s[i:])
    return d.get("result") or d

# ---------- load current ----------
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

# ---------- old positions (the position copper was routed to = pcb_after_move) ----------
oc = loadj(OUTDIR + r"/pcb_after_move.json")["components"]
oldpos = {}
for c in oc:
    for p in c.get("pads") or []:
        oldpos[(c.get("designator"), str(p.get("padNumber")))] = (float(p["x"]), float(p["y"]))
IONDS = {'IO_A_ADDR', 'IOB', 'IOC', 'IOD', 'IOE', 'IOF', 'IOG', 'IOH', 'IOI', 'IOJ', 'IOK'}
old_io_pts = [(ds, pin, xy) for (ds, pin), xy in oldpos.items() if ds in IONDS]
print("old io pads:", len(old_io_pts), flush=True)

new_io = {(p["ds"], p["pin"]): (p["x"], p["y"]) for p in pads if p["ds"] in IONDS}
new_pts = list(new_io.values())

def dmin_to(px, py, pts):
    return min((math.hypot(px - x, py - y) for x, y in pts), default=1e9)

# ---------- union-find over CURRENT copper (segments+vias+pad touch) ----------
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

parent = {}
def find(a):
    parent.setdefault(a, a)
    while parent[a] != a:
        parent[a] = parent[parent[a]]; a = parent[a]
    return a
def union(a, b):
    ra, rb = find(a), find(b)
    if ra != rb: parent[ra] = rb
def ptkey(x, y): return ('pt', round(float(x), 1), round(float(y), 1))

# segment endpoints unioned per segment (exact corner sharing). Also T-junctions: an endpoint
# lying ON another segment (within 0.6mil) joins it. Build endpoint grid for T checks.
for idx, p in enumerate(pads): find(('pad', idx))
for vi, v in enumerate(vias_list): find(('via', vi))
for t in lines:
    union(ptkey(t["startX"], t["startY"]), ptkey(t["endX"], t["endY"]))
for vi, v in enumerate(vias_list):
    union(ptkey(float(v["x"]), float(v["y"])), ('via', vi))
# T-junctions among same-net segments: endpoint within 0.6 of another segment body
def seg_dist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
    if L2 == 0: return math.hypot(px - x1, py - y1)
    tt = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(px - (x1 + tt * dx), py - (y1 + tt * dy))
byn_segs = collections.defaultdict(list)
for t in lines: byn_segs[t["net"]].append(t)
for net, ls in byn_segs.items():
    if net not in TENET: continue
    for t in ls:
        for (ex, ey) in [(t["startX"], t["startY"]), (t["endX"], t["endY"])]:
            for s in ls:
                if s is t: continue
                if seg_dist(ex, ey, s["startX"], s["startY"], s["endX"], s["endY"]) < 0.6:
                    union(ptkey(ex, ey), ptkey(s["startX"], s["startY"]))
                    union(ptkey(ex, ey), ptkey(s["endX"], s["endY"]))
            # via touch at endpoint: via within r_via+3 connects segment to via node already handled by exact ptkey
# pads touch copper endpoints / via centers / segment bodies within r+6 (same layer-agnostic: TH pads span all layers; SMD pads layer1 only)
# pad shape: rect pads (63x63 connectors) use closest-edge distance fallback via r (31.5) - ok for connectivity estimate with bodies.
grid = collections.defaultdict(list)
allpts = set()
for t in lines: allpts.add((t["startX"], t["startY"])); allpts.add((t["endX"], t["endY"]))
for v in vias_list: allpts.add((float(v["x"]), float(v["y"])))
for (x, y) in allpts: grid[(int(x // 100), int(y // 100))].append((x, y))
for idx, p in enumerate(pads):
    Rr = p["r"] + 6
    gx, gy = int(p["x"] // 100), int(p["y"] // 100)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for (x, y) in grid.get((gx + dx, gy + dy), []):
                if math.hypot(x - p["x"], y - p["y"]) <= Rr:
                    union(('pad', idx), ptkey(x, y))
# pad touched mid-segment (segment body passes pad center region): check same-net segments distance <= r
for idx, p in enumerate(pads):
    if p["net"] not in TENET: continue
    for t in byn_segs.get(p["net"], []):
        if seg_dist(p["x"], p["y"], t["startX"], t["startY"], t["endX"], t["endY"]) <= p["r"]:
            union(('pad', idx), ptkey(t["startX"], t["startY"]))

byn = collections.defaultdict(list)
for idx, p in enumerate(pads): byn[p["net"]].append(idx)

# per-target-net groups
net_groups = {}
for net in sorted(TENET):
    idxs = byn.get(net, [])
    groups = collections.defaultdict(list)
    for i in idxs: groups[find(('pad', i))].append(i)
    net_groups[net] = {str(k): [pads[i] for i in v] for k, v in groups.items()}
    print(f"{net:38s} pads={len(idxs)} groups={len(groups)} sizes={sorted((len(v) for v in groups.values()), reverse=True)}", flush=True)

# ---------- pruning decision for kept nets (those with >=1 pad reached) ----------
# keep segments that connect two REACHED pads (path segments). Others (branches to unreached / spurs to nowhere) -> delete.
# Build segment graph per net on ptkey nodes + via nodes; reached pads define terminals.
def seg_nodes(net):
    ls = byn_segs.get(net, [])
    vset = [v for v in vias_list if v.get("net") == net]
    return ls, vset

def component_map(net):
    # union-find restricted to this net's segments/vias (already global UF, reuse find)
    pass

KEEP_SEGS = []   # segment dicts to keep
DEL_SEGS = []    # segment dicts to delete (stale branches of kept nets)
KEEP_VIAS = []
DEL_VIAS = []
decisions = {}

for net in sorted(TENET):
    idxs = byn.get(net, [])
    if not idxs: continue
    roots = collections.Counter(find(('pad', i)) for i in idxs)
    reached = [i for i in idxs if roots[find(('pad', i))] > 0]  # all pads are their own roots at worst
    # reached = pads sharing group with >=1 other pad? No: a pad alone (isolated, no copper) is its own group size1.
    main_root, main_cnt = roots.most_common(1)[0]
    has_partner = main_cnt >= 2
    ls, vset = seg_nodes(net)
    if not has_partner:
        # isolated pads / no valid trunk: delete ALL copper of this net (brings them to clean state for reroute)
        # But if net has multi pads and main_cnt==1 means zero pads connected to each other (e.g. all isolated or disjoint singletons with stub copper)
        DEL_SEGS += ls
        vids = [v for v in vset]
        DEL_VIAS += vids
        decisions[net] = {"mode": "delete-all", "nsegs": len(ls), "nvias": len(vids)}
        continue
    # trunk exists: keep segments on paths between reached pads (within main group). Compute via graph BFS on pt nodes.
    # Nodes: ptkeys + via nodes (vi index global). Edges: segment endpoints (per layer? ignore layer: via nodes bridge layers).
    # Terminal pins: ptkeys of reached pads (pad node unioned to ptkeys) + via nodes in group.
    group_pt = set()
    for t in ls:
        for (ex, ey) in [(t["startX"], t["startY"]), (t["endX"], t["endY"])]:
            if find(ptkey(ex, ey)) == main_root:
                group_pt.add(ptkey(ex, ey))
    group_via = [v for v in vset if find(('via', vias_list.index(v))) == main_root] if vset else []
    # adjacency
    adj = collections.defaultdict(list)
    seg_by_edge = {}
    for t in ls:
        a, b = ptkey(t["startX"], t["startY"]), ptkey(t["endX"], t["endY"])
        adj[a].append(b); adj[b].append(a)
        seg_by_edge.setdefault((a, b), []).append(t); seg_by_edge.setdefault((b, a), []).append(t)
    for v in vset:
        vn = ('via', vias_list.index(v)); pn = ptkey(float(v["x"]), float(v["y"]))
        adj[vn].append(pn); adj[pn].append(vn)
    # terminals: reached pad positions as nearest pt node in group
    terms = set()
    for i in idxs:
        if find(('pad', i)) == main_root:
            p = pads[i]
            # nearest group pt or via point
            cand = [(math.hypot(p["x"] - k[1], p["y"] - k[2]), k) for k in group_pt if k[0] == 'pt']
            for v in vset:
                cand.append((math.hypot(p["x"] - float(v["x"]), p["y"] - float(v["y"])), ('via', vias_list.index(v))))
            if cand:
                cand.sort(key=lambda z: z[0])
                terms.add(cand[0][1])
    # multi-source pruning: iteratively remove degree-1 non-terminal nodes (leaf stripping)
    alive = set(adj.keys())
    deg = {n: len(adj[n]) for n in alive}
    # remove leaves not in terms repeatedly (graph on pt+via nodes; segments between nodes)
    changed = True
    removed_nodes = set()
    while changed:
        changed = False
        for n in list(alive):
            if n in terms: continue
            d = sum(1 for m in adj[n] if m in alive)
            if d <= 1:
                alive.discard(n); removed_nodes.add(n); changed = True
    keep_pids = set()
    for t in ls:
        a, b = ptkey(t["startX"], t["startY"]), ptkey(t["endX"], t["endY"])
        if a in alive and b in alive:
            KEEP_SEGS.append(t); keep_pids.add(t["primitiveId"])
        else:
            DEL_SEGS.append(t)
    keep_vpids = set()
    for v in vset:
        vn = ('via', vias_list.index(v)); pn = ptkey(float(v["x"]), float(v["y"]))
        if vn in alive and pn in alive:
            KEEP_VIAS.append(v); keep_vpids.add(v["primitiveId"])
    decisions[net] = {"mode": "prune", "nsegs_keep": sum(1 for t in ls if t["primitiveId"] in keep_pids),
                      "nsegs_del": sum(1 for t in ls if t["primitiveId"] not in keep_pids),
                      "terms": len(terms), "alive_nodes": len(alive)}

print("DECISIONS:", flush=True)
for n, d in sorted(decisions.items()): print(" ", n, d, flush=True)
print("KEEP segs", len(KEEP_SEGS), "DEL segs", len(DEL_SEGS), "KEEP vias", len(KEEP_VIAS), "DEL vias(all target nets)", len(DEL_VIAS), flush=True)

# ---------- identify INSTANCES to route ----------
# For each target net: pads NOT in main group (or no main group) are endpoints to connect.
# For delete-all nets: connect all pads (pairwise nearest chain).
route_tasks = {}
for net in sorted(TENET):
    idxs = byn.get(net, [])
    if len(idxs) < 2: continue
    roots = collections.Counter(find(('pad', i)) for i in idxs)
    main_root, main_cnt = roots.most_common(1)[0]
    if main_cnt >= 2 and decisions.get(net, {}).get("mode") == "prune":
        connected = [pads[i] for i in idxs if find(('pad', i)) == main_root]
        missing = [pads[i] for i in idxs if find(('pad', i)) != main_root]
    else:
        connected = []
        missing = [pads[i] for i in idxs]
    route_tasks[net] = {"connected": [(p["ds"], p["pin"], p["x"], p["y"]) for p in connected],
                        "missing": [(p["ds"], p["pin"], p["x"], p["y"]) for p in missing]}
    print(f"ROUTE {net:38s} connected={len(connected)} missing={len(missing)}", flush=True)

out = {
    "decisions": decisions,
    "del_segs": [{"pid": t["primitiveId"], "net": t["net"], "layer": t["layer"],
                  "seg": [t["startX"], t["startY"], t["endX"], t["endY"]]} for t in DEL_SEGS],
    "del_vias": [{"pid": v["primitiveId"], "net": v.get("net"), "x": v["x"], "y": v["y"]} for v in DEL_VIAS],
    "keep_segs_count": len(KEEP_SEGS), "keep_vias_count": len(KEEP_VIAS),
    "route_tasks": route_tasks,
    "net_pads": {n: [(pads[i]["ds"], pads[i]["pin"], pads[i]["x"], pads[i]["y"]) for i in byn.get(n, [])] for n in sorted(TENET)},
    "all_target_segs": len([t for t in lines if t["net"] in TENET]),
    "all_target_vias": len([v for v in vias_list if v.get("net") in TENET]),
}
json.dump(out, open(OUTDIR + r"/v2_cleanup_plan.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("WROTE v2_cleanup_plan.json del_segs:", len(out["del_segs"]), "del_vias:", len(out["del_vias"]), flush=True)

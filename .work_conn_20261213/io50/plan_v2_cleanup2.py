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

def ptkey(x, y): return ('pt', round(float(x), 1), round(float(y), 1))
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

def pad_nodes(pi):
    """graph nodes a pad touches: endpoints within r+6, vias within r+6, plus mid-segment join points."""
    p = pads[pi]
    nodes = set()
    Rr = p["r"] + 6
    for t in byn_segs.get(p["net"], []):
        for (ex, ey) in [(t["startX"], t["startY"]), (t["endX"], t["endY"])]:
            if math.hypot(ex - p["x"], ey - p["y"]) <= Rr:
                nodes.add(ptkey(ex, ey))
        if seg_dist(p["x"], p["y"], t["startX"], t["startY"], t["endX"], t["endY"]) <= p["r"]:
            # tap point = projection, rounded to 1dp (kept as pseudo node tied to both endpoints)
            x1, y1, x2, y2 = t["startX"], t["startY"], t["endX"], t["endY"]
            dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
            tt = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p["x"] - x1) * dx + (p["y"] - y1) * dy) / L2))
            nodes.add(ptkey(x1 + tt * dx, y1 + tt * dy))
    for vi, v in via_by_net.get(p["net"], []):
        if math.hypot(float(v["x"]) - p["x"], float(v["y"]) - p["y"]) <= Rr:
            nodes.add(('via', vi))
    return nodes

def build_graph(net):
    """nodes: ptkeys (+tap pseudo nodes) and ('via',gi). edges: list of (a,b,kind,ref) kind seg|via|tap"""
    ls = byn_segs.get(net, [])
    adj = collections.defaultdict(list)  # node -> [(nbr, kind, refid)]
    for t in ls:
        a, b = ptkey(t["startX"], t["startY"]), ptkey(t["endX"], t["endY"])
        adj[a].append((b, 'seg', t["primitiveId"])); adj[b].append((a, 'seg', t["primitiveId"]))
    for vi, v in via_by_net.get(net, []):
        vn = ('via', vi); pn = ptkey(float(v["x"]), float(v["y"]))
        adj[vn].append((pn, 'via', v["primitiveId"])); adj[pn].append((vn, 'via', v["primitiveId"]))
    # T-junctions: endpoint lying on another segment body -> join endpoint node to that segment's endpoints (body tap)
    for t in ls:
        for (ex, ey) in [(t["startX"], t["startY"]), (t["endX"], t["endY"])]:
            en = ptkey(ex, ey)
            for s in ls:
                if s["primitiveId"] == t["primitiveId"]: continue
                if seg_dist(ex, ey, s["startX"], s["startY"], s["endX"], s["endY"]) < 0.6:
                    a, b = ptkey(s["startX"], s["startY"]), ptkey(s["endX"], s["endY"])
                    adj[en].append((a, 'tap', s["primitiveId"])); adj[a].append((en, 'tap', s["primitiveId"]))
                    adj[en].append((b, 'tap', s["primitiveId"])); adj[b].append((en, 'tap', s["primitiveId"]))
    return adj

def components_of(adj):
    seen = {}; comp = {}
    cid = 0
    for n in list(adj.keys()):
        if n in seen: continue
        stack = [n]; seen[n] = cid
        while stack:
            u = stack.pop()
            for (w, k, r) in adj.get(u, []):
                if w not in seen:
                    seen[w] = cid; stack.append(w)
        cid += 1
    return seen

def tree_keep(adj, terms):
    """multi-source BFS from terms; return set of node pairs on BFS tree paths (edges kept)"""
    dist = {t: 0 for t in terms}
    parent_edge = {}
    q = collections.deque(terms)
    order = list(terms)
    while q:
        u = q.popleft()
        for (w, k, r) in adj.get(u, []):
            if w not in dist:
                dist[w] = dist[u] + 1
                parent_edge[w] = (u, k, r)
                q.append(w); order.append(w)
    keep_nodes = set(terms)
    # keep path from each reached node back to its source term: since sources are terms themselves and
    # every node descends from exactly one term, union of root paths = all visited nodes EXCEPT branches
    # that lead only to non-term leaves are still visited... need pruning of leaf branches that end at
    # non-terminals: do proper pruning on the BFS tree (degree in tree).
    tree_adj = collections.defaultdict(set)
    for w, (u, k, r) in parent_edge.items():
        tree_adj[u].add(w); tree_adj[w].add(u)
    alive = set(tree_adj.keys()) | set(terms)
    changed = True
    while changed:
        changed = False
        for n in list(alive):
            if n in terms: continue
            if sum(1 for m in tree_adj[n] if m in alive) <= 1:
                alive.discard(n); changed = True
    keep_edges = set()
    for w, (u, k, r) in parent_edge.items():
        if u in alive and w in alive:
            keep_edges.add((u, w, k, r)); keep_edges.add((w, u, k, r))
    return alive, keep_edges, dist

results = {}
all_del = []; all_keep = []
for net in sorted(TENET):
    idxs = byn.get(net, [])
    if len(idxs) < 2: continue
    adj = build_graph(net)
    comp = components_of(adj)
    pad_touch = {i: pad_nodes(i) for i in idxs}
    # group pads by shared component (touching same graph component counts as connected via copper)
    def pad_comp(i):
        cs = {comp.get(n) for n in pad_touch[i] if comp.get(n) is not None}
        return cs
    # union pads sharing a component
    ppar = {i: i for i in idxs}
    def findp(a):
        while ppar[a] != a: ppar[a] = ppar[ppar[a]]; a = ppar[a]
        return a
    bycomp = collections.defaultdict(list)
    for i in idxs:
        for c in pad_comp(i): bycomp[c].append(i)
    for c, members in bycomp.items():
        r0 = findp(members[0])
        for m in members[1:]:
            ppar[findp(m)] = r0
    groups = collections.defaultdict(list)
    for i in idxs: groups[findp(i)].append(i)
    sizes = sorted((len(v) for v in groups.values()), reverse=True)
    main_root = max(groups, key=lambda k: len(groups[k]))
    main_pads = groups[main_root]
    # main component(s): components touching main pads
    main_comps = set()
    for i in main_pads: main_comps |= pad_comp(i)
    terms = set()
    for i in main_pads:
        for n in pad_touch[i]:
            if comp.get(n) in main_comps: terms.add(n)
    ls = byn_segs.get(net, [])
    if len(main_pads) >= 2 and main_comps:
        alive, keep_edges, dist = tree_keep(adj, terms)
        keep_kind_ref = {(k, r) for (u, w, k, r) in keep_edges}
        keep_segs = [t for t in ls if ('seg', t["primitiveId"]) in keep_kind_ref]
        del_segs = [t for t in ls if ('seg', t["primitiveId"]) not in keep_kind_ref]
        vkeep = [v for (vi, v) in via_by_net.get(net, []) if ('via', v["primitiveId"]) in keep_kind_ref]
        vdel = [v for (vi, v) in via_by_net.get(net, []) if ('via', v["primitiveId"]) not in keep_kind_ref]
        # tap points on kept segments (for new-copper junction): endpoints of kept edges that lie on kept segment bodies
        taps = []
        for (u, w, k, r) in keep_edges:
            if k == 'tap' and u[0] == 'pt':
                taps.append((u[1], u[2], r))
        # also kept-segment endpoints themselves are junction candidates
        jpts = set()
        for t in keep_segs:
            jpts.add((float(t["startX"]), float(t["startY"]), t["layer"]))
            jpts.add((float(t["endX"]), float(t["endY"]), t["layer"]))
        for (tx, ty, r) in taps:
            tt = next(t for t in ls if t["primitiveId"] == r)
            jpts.add((tx, ty, tt["layer"]))
        results[net] = {
            "mode": "prune2", "groups_sizes": sizes,
            "connected": [(pads[i]["ds"], pads[i]["pin"], pads[i]["x"], pads[i]["y"]) for i in main_pads],
            "missing": [(pads[i]["ds"], pads[i]["pin"], pads[i]["x"], pads[i]["y"]) for i in idxs if i not in main_pads],
            "keep_segs": [{"pid": t["primitiveId"], "layer": t["layer"], "seg": [t["startX"], t["startY"], t["endX"], t["endY"]]} for t in keep_segs],
            "del_segs": [{"pid": t["primitiveId"], "layer": t["layer"], "seg": [t["startX"], t["startY"], t["endX"], t["endY"]]} for t in del_segs],
            "keep_vias": [{"pid": v["primitiveId"], "x": v["x"], "y": v["y"]} for v in vkeep],
            "del_vias": [{"pid": v["primitiveId"], "x": v["x"], "y": v["y"]} for v in vdel],
            "junction_pts": sorted(jpts),
        }
        all_keep += keep_segs; all_del += del_segs
        print(f"{net:38s} groups={sizes} KEEPsegs={len(keep_segs)} DELsegs={len(del_segs)} KEEPvias={len(vkeep)} DELvias={len(vdel)} jpts={len(jpts)}", flush=True)
    else:
        results[net] = {
            "mode": "delete-all", "groups_sizes": sizes,
            "connected": [],
            "missing": [(pads[i]["ds"], pads[i]["pin"], pads[i]["x"], pads[i]["y"]) for i in idxs],
            "keep_segs": [], "del_segs": [{"pid": t["primitiveId"], "layer": t["layer"], "seg": [t["startX"], t["startY"], t["endX"], t["endY"]]} for t in ls],
            "keep_vias": [], "del_vias": [{"pid": v["primitiveId"], "x": v["x"], "y": v["y"]} for (vi, v) in via_by_net.get(net, [])],
            "junction_pts": [],
        }
        all_del += ls
        print(f"{net:38s} groups={sizes} DELETE-ALL segs={len(ls)} vias={len(via_by_net.get(net, []))}", flush=True)

print("TOTAL keep segs:", len(all_keep), "del segs:", len(all_del), flush=True)
json.dump({"results": results}, open(OUTDIR + r"/v2_cleanup2.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("WROTE v2_cleanup2.json", flush=True)

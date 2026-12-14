import subprocess, os, json, time, math, collections, sys
sys.path.insert(0, r".work_subA_v41")
import astar as A
import numpy as np

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "repair_iod_clearance.log"), "a", encoding="utf-8")
def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True); logf.write(s + "\n"); logf.flush()
def run(args, timeout=600, tag=""):
    t0 = time.time()
    try:
        p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env)
        rc, out, err = p.returncode, p.stdout or "", p.stderr or ""
    except subprocess.TimeoutExpired:
        rc, out, err = -99, "", "TIMEOUT"
    log(tag, "rc", rc, f"t={time.time()-t0:.0f}s")
    if rc != 0: log(" OUTtail:", out[-600:].replace("\n", " "), err[-300:].replace("\n", " "))
    return rc, out, err
def parse(out):
    i = out.find('{')
    if i < 0: return None
    try:
        d, _ = json.JSONDecoder().raw_decode(out[i:]); return d
    except Exception: return None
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

# ---------- fresh board ----------
rc, out, err = run(["easyeda", "pcb", "list", "--include-bbox", "--include-pads", "--doc", PCB, "--window", WIN], timeout=600, tag="list-fresh")
open(os.path.join(OUTDIR, "pcb_repair_snapshot.json"), "w", encoding="utf-8").write(out)
comps = loadj(os.path.join(OUTDIR, "pcb_repair_snapshot.json"))["components"]
pads = []
for c in comps:
    for p in c.get("pads") or []:
        w = float(p.get("width") or 63); h = float(p.get("height") or 63)
        if min(w, h) < 5: w = h = max(w, h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w, h) / 2.0, net=p.get("net") or "", shape=str(p.get("shape") or ""),
                         rect=("RECT" in str(p.get("shape") or ""))))
rc, out, err = run(["easyeda", "pcb", "track-list", "--precise", "--doc", PCB, "--window", WIN], timeout=600, tag="tracks-fresh")
open(os.path.join(OUTDIR, "tracks_repair_snapshot.json"), "w", encoding="utf-8").write(out)
lines = loadj(os.path.join(OUTDIR, "tracks_repair_snapshot.json")).get("lines") or []
rc, out, err = run(["easyeda", "pcb", "via-list", "--doc", PCB, "--window", WIN], timeout=600, tag="vias-fresh")
vr = loadj_text = None
s = out[out.find('{'):]; d, _ = json.JSONDecoder().raw_decode(s); vias_list = ((d.get("result") or d).get("vias") or [])
log("pads", len(pads), "segs", len(lines), "vias", len(vias_list))

BAD = {"1c2d1a7ec5d59f73": "POOL2_OUT_DATA6", "0ce7f09ce6054cd9": "RESET_N"}
byn = collections.defaultdict(list)
for p in pads: byn[p["net"]].append(p)
rectpads = [p for p in pads if p["rect"]]
print("RECT pads:", len(rectpads), flush=True)

def rect_min(lines_, net):
    m = 1e9
    for ln in lines_:
        for p in rectpads:
            if p["net"] == net: continue
            v = seg_rect_edge(float(ln["X1"]), float(ln["Y1"]), float(ln["X2"]), float(ln["Y2"]), p["x"], p["y"], p["r"], p["r"])
            if v < m: m = v
    return m

# seed = current copper minus BAD segments (both nets' bad segs excluded as obstacles? NO: exclude only the 2 bad segs;
# other segs of these 2 nets remain obstacles AND serve as reconnect targets)
other_bad = {pid for pid in BAD}
segs_seed_lines = [t for t in lines if t["primitiveId"] not in other_bad]
LAY2PLAN = {1: 0, 2: 1, 15: 2, 16: 3, 17: 4, 18: 5}
segs0 = [(float(t["startX"]), float(t["startY"]), float(t["endX"]), float(t["endY"]), LAY2PLAN[t["layer"]]) for t in segs_seed_lines]
vias0 = [(float(v["x"]), float(v["y"])) for v in vias_list]
M = A.Maps(pads, segs0, vias0)
for p in rectpads:
    mark_rect(M.pad_track, p["x"], p["y"], p["r"], p["r"], A.infl(9.0))
log("seeded without 2 bad segs:", len(segs0))

# reconnect sources: endpoints of remaining same-net segments (excluding the removed seg's own endpoints),
# plus the net's pads. Build pseudo-pads r=6 at those endpoints. Target endpoints: the far endpoint of each bad seg.
newsegs_all = []
for badpid, net in BAD.items():
    bad = next(t for t in lines if t["primitiveId"] == badpid)
    others = [t for t in lines if t["net"] == net and t["primitiveId"] != badpid]
    src_pts = []
    for t in others:
        src_pts.append({"ds": "SEG", "pin": t["primitiveId"][:6], "x": float(t["startX"]), "y": float(t["startY"]), "r": 6.0, "net": net, "layer": t["layer"]})
        src_pts.append({"ds": "SEG", "pin": t["primitiveId"][:6], "x": float(t["endX"]), "y": float(t["endY"]), "r": 6.0, "net": net, "layer": t["layer"]})
    for p in byn[net]:
        src_pts.append(dict(p))
    # junctions: ends of bad seg
    ends = [{"ds": "BADEND", "pin": "S", "x": float(bad["startX"]), "y": float(bad["startY"]), "r": 6.0, "net": net},
            {"ds": "BADEND", "pin": "E", "x": float(bad["endX"]), "y": float(bad["endY"]), "r": 6.0, "net": net}]
    log(f" {net} bad seg L{bad['layer']} {(bad['startX'], bad['startY'])}->{(bad['endX'], bad['endY'])} src_pts={len(src_pts)}")
    # for each bad end, find alternate path src_pt -> end OR end -> other end's component; simpler: connect the two ends
    # via a new path that avoids the bad geometry: route endS -> endE is useless (same seg). Instead: each end must
    # reconnect to the REST of the net. The bad seg bridged A-B; remaining net has two groups (A-side, B-side) after removal.
    # Route: nearest src_pt in group of endS neighborhood ... Approach: try astar between endS and each src_pt (that is an
    # endpoint of an other-seg), pick the one whose path + existing copper keeps both ends connected: verify by checking
    # that endS's side group and endE's side group each gain a connection. Practically: route endS->(nearest other-seg endpoint
    # that is NOT adjacent to endE side...) - use union-find on remaining copper to label groups, then route between groups.
    parent = {}
    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a: parent[a] = parent[parent[a]]; a = parent[a]
        return a
    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb: parent[ra] = rb
    def pk(x, y): return ('pt', round(float(x), 1), round(float(y), 1))
    for idx, p in enumerate(pads): find(('pad', idx))
    for vi, v in enumerate(vias_list): find(('via', vi))
    for t in others:
        union(pk(t["startX"], t["startY"]), pk(t["endX"], t["endY"]))
    for vi, v in enumerate(vias_list):
        if v.get("net") == net:
            union(pk(float(v["x"]), float(v["y"])), ('via', vi))
    # pad touch (same-net others endpoints within r+6)
    for idx, p in enumerate(pads):
        if p["net"] != net: continue
        for t in others:
            for (ex, ey) in [(t["startX"], t["startY"]), (t["endX"], t["endY"])]:
                if math.hypot(ex - p["x"], ey - p["y"]) <= p["r"] + 6:
                    union(('pad', idx), pk(ex, ey))
    gS = find(pk(float(bad["startX"]), float(bad["startY"])))
    gE = find(pk(float(bad["endX"]), float(bad["endY"])))
    log(f"  groups: endS root={gS} endE root={gE} same={gS == gE}")
    # candidate sources per group: endpoints of others whose root == group of a pad of this net; simply: endpoints
    # (start/end) of others, rooted. Choose pairs (one in S-side endpoints set, one in E-side) - actually we need ONE
    # new path connecting an endpoint from each side, OR connect endS/endE directly to opposite-side endpoints.
    # Simplest robust: route bad-endS -> nearest other-endpoint in E-group, and bad-endE -> nearest in S-group is wrong.
    # Correct: the removed seg connected S-node to E-node. Remaining graph: S-node may still be incident to others
    # (if deg>1) etc. If S and E now in same group -> nothing needed (bad seg was redundant parallel). Else route S->E
    # avoiding IOD_1 rect zone (new obstacles include rect-marked IOD pad) - a detour around it, committed after.
    if gS == gE:
        log("  already connected without bad seg; just delete it")
        continue
    # try S->E route per via_cost ladder with RECT check
    tb, vb = M.for_net(byn[net])
    found = None
    for vc in (90.0, 40.0, 160.0, 25.0, 300.0):
        r = A.astar(tb, vb, ends[0], ends[1], via_cost=vc, max_exp=6000000)
        if r is None: continue
        lines_, vias_ = r
        mm = rect_min(lines_, net)
        log(f"  vc={vc} segs={len(lines_)} vias={len(vias_)} rect_min={mm:.2f}")
        if mm < 6.0: continue
        found = (lines_, vias_, mm); break
    if not found:
        log(f"  FAIL no detour for {net}")
        json.dump({"fail": net}, open(os.path.join(OUTDIR, "repair_iod_fail.json"), "w", encoding="utf-8"))
        sys.exit(3)
    lines_, vias_, mm = found
    log(f"  detour OK segs={len(lines_)} vias={len(vias_)} rect_min={mm:.2f}")
    newsegs_all.append({"net": net, "lines": lines_, "vias": [list(v) for v in vias_]})
    M.commit(lines_, vias_)

json.dump(newsegs_all, open(os.path.join(OUTDIR, "repair_iod_plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("plan nets:", len(newsegs_all), "segs:", sum(len(e['lines']) for e in newsegs_all), "vias:", sum(len(e['vias']) for e in newsegs_all))

if len(sys.argv) > 1 and sys.argv[1] == "apply":
    # delete 2 bad segs
    rc, out, err = run(["easyeda", "pcb", "track-delete", "--ids", ",".join(BAD.keys()), "--doc", PCB, "--window", WIN], timeout=600, tag="delete-bad")
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-delbad")
    run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-delbad")
    LAY = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
    done = 0; fails = 0
    for e in newsegs_all:
        net = e["net"]
        for ln in e["lines"]:
            rc, out, err = run(["easyeda", "pcb", "track", "--x1", str(ln["X1"]), "--y1", str(ln["Y1"]),
                                "--x2", str(ln["X2"]), "--y2", str(ln["Y2"]),
                                "--layer", str(LAY[ln["Layer"]]), "--width", "6", "--net", net,
                                "--doc", PCB, "--window", WIN], timeout=300, tag=f"repair-track-{net}")
            d = parse(out); pid = ((d or {}).get("result") or {}).get("primitiveId")
            if rc != 0 or not pid: fails += 1; log("  TRACKFAIL", net, ln)
            else: done += 1
        for v in e["vias"]:
            rc, out, err = run(["easyeda", "pcb", "via", "--x", str(v[0]), "--y", str(v[1]),
                                "--hole", "12", "--diameter", "20", "--net", net,
                                "--doc", PCB, "--window", WIN], timeout=300, tag=f"repair-via-{net}")
            d = parse(out); pid = ((d or {}).get("result") or {}).get("primitiveId")
            if rc != 0 or not pid: fails += 1; log("  VIAFAIL", net, v)
            else: done += 1
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-repair")
    run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-repair")
    log("REPAIR-APPLIED done:", done, "fails:", fails)
else:
    log("DRY (pass apply)")

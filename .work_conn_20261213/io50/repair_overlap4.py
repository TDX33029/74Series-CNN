import subprocess, os, json, time, math, collections, sys
sys.path.insert(0, r".work_subA_v41")
import astar as A
import numpy as np

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "repair_overlap4.log"), "a", encoding="utf-8")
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
    if rc != 0: log(" OUTtail:", out[-500:].replace("\n", " "), err[-300:].replace("\n", " "))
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

def netpath(a, b, net):
    args = ["easyeda", "pcb", "net-path", "--from", a, "--to", b, "--net", net, "--json", "--doc", PCB, "--window", WIN]
    p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, env=env)
    out = p.stdout or ""
    i = out.find('{')
    if i < 0: return {"connected": False}
    try:
        d, _ = json.JSONDecoder().raw_decode(out[i:])
    except Exception:
        return {"connected": False}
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

APPLY = len(sys.argv) > 1 and sys.argv[1] == "apply"

rc, out, err = run(["easyeda", "pcb", "list", "--include-bbox", "--include-pads", "--doc", PCB, "--window", WIN], timeout=600, tag="list-now")
open(os.path.join(OUTDIR, "pcb_ov4_snapshot.json"), "w", encoding="utf-8").write(out)
comps = loadj(os.path.join(OUTDIR, "pcb_ov4_snapshot.json"))["components"]
pads = []
for c in comps:
    for p in c.get("pads") or []:
        w = float(p.get("width") or 63); h = float(p.get("height") or 63)
        if min(w, h) < 5: w = h = max(w, h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w, h) / 2.0, net=p.get("net") or "", shape=str(p.get("shape") or ""),
                         rect=("RECT" in str(p.get("shape") or ""))))
rc, out, err = run(["easyeda", "pcb", "track-list", "--precise", "--doc", PCB, "--window", WIN], timeout=600, tag="tracks-now")
open(os.path.join(OUTDIR, "tracks_ov4_snapshot.json"), "w", encoding="utf-8").write(out)
lines = loadj(os.path.join(OUTDIR, "tracks_ov4_snapshot.json")).get("lines") or []
rc, out, err = run(["easyeda", "pcb", "via-list", "--doc", PCB, "--window", WIN], timeout=600, tag="vias-now")
open(os.path.join(OUTDIR, "vias_ov4_snapshot.json"), "w", encoding="utf-8").write(out)
vr = loadj(os.path.join(OUTDIR, "vias_ov4_snapshot.json")); vias_list = (vr.get("vias") if isinstance(vr, dict) else vr) or []
log("pads", len(pads), "segs", len(lines), "vias", len(vias_list))

track_by_id = {t["primitiveId"]: t for t in lines}
via_by_id = {v["primitiveId"]: v for v in vias_list}
bad = json.load(open(os.path.join(OUTDIR, "ov_bad.json"), encoding="utf-8"))
bad_tracks0 = set(bad["bad_tracks"]); bad_vias0 = set(bad["bad_vias"])
log("DRC bad tracks:", len(bad_tracks0), "vias:", len(bad_vias0))

ORDER = ["ERROR_CODE2", "ERROR_CODE3", "ERROR_CODE0", "RESULT1", "RESULT3"]
keep_tracks = set()   # MUST-KEEP (on proven net-paths)
results = {}
for net in ORDER:
    npads = [p for p in pads if p["net"] == net]
    if len(npads) < 2: continue
    ref0 = f"{npads[0]['ds']}.{npads[0]['pin']}"
    pk_set = set()
    okall = True
    for p in npads[1:]:
        ref = f"{p['ds']}.{p['pin']}"
        r = netpath(ref0, ref, net)
        conn = bool(r.get("connected"))
        pids = [e.get("primitiveId") for e in (r.get("path") or []) if e.get("kind") in ("track", "via", "arc")]
        log(f" {net} {ref0}->{ref} connected={conn} prims={len(pids)}")
        if not conn: okall = False
        pk_set.update(x for x in pids if x)
    results[net] = {"star_ok": okall, "keep_prims": len(pk_set)}
    keep_tracks.update(pk_set)

log("must-keep prims:", len(keep_tracks))
del_tracks = sorted(bad_tracks0 - keep_tracks)
del_vias = sorted(bad_vias0 - keep_tracks)
log("DELETE tracks:", len(del_tracks), "(kept bad-but-essential:", len(bad_tracks0 & keep_tracks), ") vias:", len(del_vias), "(kept:", len(bad_vias0 & keep_tracks), ")")
json.dump({"del_tracks": del_tracks, "del_vias": del_vias, "keep_tracks": sorted(keep_tracks), "results": results},
          open(os.path.join(OUTDIR, "ov4_plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# Connectivity after deletions: union model (layer-agnostic, T-junctions via same-layer body touch + via points)
def pk(x, y): return (round(float(x), 1), round(float(y), 1))
def segd(ex, ey, t):
    x1, y1, x2, y2 = t["startX"], t["startY"], t["endX"], t["endY"]
    dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
    if L2 == 0: return math.hypot(ex - x1, ey - y1)
    tt = max(0.0, min(1.0, ((ex - x1) * dx + (ey - y1) * dy) / L2))
    return math.hypot(ex - (x1 + tt * dx), ey - (y1 + tt * dy))

del_t_set = set(del_tracks); del_v_set = set(del_vias)
def union_groups(net, extra):
    ls = [t for t in lines if t["net"] == net and t["primitiveId"] not in del_t_set]
    for e in extra:
        if e["net"] != net: continue
        for ln in e["lines"]:
            ls.append({"startX": ln["X1"], "startY": ln["Y1"], "endX": ln["X2"], "endY": ln["Y2"],
                       "layer": {0:1,1:2,2:15,3:16,4:17,5:18}[ln["Layer"]], "primitiveId": "new"})
    vs = [v for v in vias_list if v.get("net") == net and v["primitiveId"] not in del_v_set]
    for e in extra:
        if e["net"] != net: continue
        for v in e["vias"]: vs.append({"x": v[0], "y": v[1], "net": net})
    parent = {}
    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a: parent[a] = parent[parent[a]]; a = parent[a]
        return a
    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb: parent[ra] = rb
    for t in ls: union(pk(t["startX"], t["startY"]), pk(t["endX"], t["endY"]))
    for v in vs: union(pk(float(v["x"]), float(v["y"])), ('via', round(float(v["x"]), 1), round(float(v["y"]), 1)))
    for t in ls:
        for e in [(t["startX"], t["startY"]), (t["endX"], t["endY"])]:
            for s2 in ls:
                if s2["primitiveId"] == t["primitiveId"] or s2["layer"] != t["layer"]: continue
                if segd(e[0], e[1], s2) < 0.6: union(pk(*e), pk(s2["startX"], s2["startY"]))
    for idx, p in enumerate(pads):
        if p["net"] != net: continue
        find(('pad', idx))
        for t in ls:
            if segd(p["x"], p["y"], t) <= p["r"]: union(('pad', idx), pk(t["startX"], t["startY"]))
        for v in vs:
            if math.hypot(float(v["x"]) - p["x"], float(v["y"]) - p["y"]) <= p["r"] + 6:
                union(('pad', idx), pk(float(v["x"]), float(v["y"])))
    return find, ls, vs

byn = collections.defaultdict(list)
for p in pads: byn[p["net"]].append(p)
rectpads = [p for p in pads if p["rect"]]
def rect_min(lines_, net):
    m = 1e9
    for ln in lines_:
        for p in rectpads:
            if p["net"] == net: continue
            v = seg_rect_edge(float(ln["X1"]), float(ln["Y1"]), float(ln["X2"]), float(ln["Y2"]), p["x"], p["y"], p["r"], p["r"])
            if v < m: m = v
    return m

LAY2PLAN = {1: 0, 2: 1, 15: 2, 16: 3, 17: 4, 18: 5}
seed_lines = [t for t in lines if t["primitiveId"] not in del_t_set]
seed_vias = [v for v in vias_list if v["primitiveId"] not in del_v_set]
segs0 = [(float(t["startX"]), float(t["startY"]), float(t["endX"]), float(t["endY"]), LAY2PLAN[t["layer"]]) for t in seed_lines]
vias0 = [(float(v["x"]), float(v["y"])) for v in seed_vias]
M = A.Maps(pads, segs0, vias0)
for p in rectpads:
    mark_rect(M.pad_track, p["x"], p["y"], p["r"], p["r"], A.infl(9.0))
log("seeded obstacles (post-delete):", len(segs0), "vias", len(vias0))

plans = []
for net in ORDER:
    idxs = [i for i, p in enumerate(pads) if p["net"] == net]
    if len(idxs) < 2: continue
    extra = []
    for rnd in range(16):
        find, ls, vs = union_groups(net, extra)
        groups = collections.defaultdict(list)
        for i in idxs: groups[find(('pad', i))].append(pads[i])
        sizes = sorted((len(v) for v in groups.values()), reverse=True)
        log(f" {net} round{rnd}: groups={sizes}")
        if len(groups) <= 1: break
        main_root = max(groups, key=lambda k: len(groups[k]))
        pending = [pads[i] for i in idxs if find(('pad', i)) != main_root]
        srcs = []; seen = set()
        for t in ls:
            for e in [(t["startX"], t["startY"]), (t["endX"], t["endY"])]:
                if find(pk(*e)) == main_root and pk(*e) not in seen:
                    seen.add(pk(*e)); srcs.append({"ds": "MAIN", "pin": "s", "x": float(e[0]), "y": float(e[1]), "r": 6.0, "net": net})
        for v in vs:
            if find(pk(float(v["x"]), float(v["y"]))) == main_root and pk(float(v["x"]), float(v["y"])) not in seen:
                seen.add(pk(float(v["x"]), float(v["y"]))); srcs.append({"ds": "MAINV", "pin": "s", "x": float(v["x"]), "y": float(v["y"]), "r": 6.0, "net": net})
        for p in groups[main_root]: srcs.append(dict(p))
        tgt = min(pending, key=lambda q: min(math.hypot(q["x"] - c["x"], q["y"] - c["y"]) for c in srcs))
        srcs.sort(key=lambda c: math.hypot(c["x"] - tgt["x"], c["y"] - tgt["y"]))
        found = None; found_src = None
        for src in srcs[:30]:
            for vc in (90.0, 40.0, 160.0, 25.0, 300.0):
                tb, vb = M.for_net(byn[net])
                lg = {}
                r = A.astar(tb, vb, src, tgt, via_cost=vc, max_exp=6000000, log=lg)
                if r is None: continue
                lines_, vias_ = r
                mm = rect_min(lines_, net)
                if mm < 6.0: continue
                found = (lines_, vias_, mm); found_src = src; break
            if found: break
            log(f"  {net} src ({src['x']},{src['y']}) all-vc fail exp={lg.get('exp')}")
        if not found:
            # Physical proof overrides union model: net-path star from main-group pad already proved connected.
            log(f" {net} union-model FAIL round {rnd} to {tgt['ds']}.{tgt['pin']} -- checking net-path proof")
            main_pads = groups[main_root]
            refm = f"{main_pads[0]['ds']}.{main_pads[0]['pin']}"
            reft = f"{tgt['ds']}.{tgt['pin']}"
            rp = netpath(refm, reft, net)
            if rp.get("connected"):
                log(f" {net} net-path {refm}->{reft} connected=True -- union model is wrong, treat as merged")
                # mark tgt's group as main for next rounds by breaking with a pseudo-merge: force break out of routing for this net
                results.setdefault(net, {})["union_false_positive_pending"] = [reft]
                break
            log(f" {net} FAIL round {rnd} to {tgt['ds']}.{tgt['pin']} (net-path also False)")
            sys.exit(3)
        lines_, vias_, mm = found
        log(f" {net} -> {tgt['ds']}.{tgt['pin']} from {found_src['ds']} ({found_src['x']},{found_src['y']}) segs={len(lines_)} vias={len(vias_)} rect_min={mm:.2f}")
        entry = {"net": net, "lines": lines_, "vias": [list(v) for v in vias_]}
        extra.append(entry); plans.append(entry)
        M.commit(lines_, vias_)

json.dump({"plans": plans, "del_tracks": del_tracks, "del_vias": del_vias, "results": results},
          open(os.path.join(OUTDIR, "ov4_plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("OV4 plans entries:", len(plans), "segs:", sum(len(e['lines']) for e in plans), "vias:", sum(len(e['vias']) for e in plans))
log("OV4 deletes tracks:", len(del_tracks), "vias:", len(del_vias))

if APPLY:
    def del_batch(cmd, ids, tag):
        fails = 0
        for i in range(0, len(ids), 100):
            chunk = ids[i:i+100]
            rc, out, err = run(["easyeda", "pcb", cmd, "--ids", ",".join(chunk), "--doc", PCB, "--window", WIN], timeout=600, tag=tag)
            d = parse(out)
            log(f" {tag} batch {i//100} n={len(chunk)} rc={rc} ok={(d or {}).get('ok')}")
            if rc != 0 or (d or {}).get("ok") is not True: fails += 1
        return fails
    fails = del_batch("track-delete", del_tracks, "track-delete")
    fails += del_batch("via-delete", del_vias, "via-delete")
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-ovdel")
    run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-ovdel")
    LAY = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
    done_s = 0; done_v = 0; af = []
    for e in plans:
        net = e["net"]
        for ln in e["lines"]:
            rc, out, err = run(["easyeda", "pcb", "track", "--x1", str(ln["X1"]), "--y1", str(ln["Y1"]),
                                "--x2", str(ln["X2"]), "--y2", str(ln["Y2"]),
                                "--layer", str(LAY[ln["Layer"]]), "--width", "6", "--net", net,
                                "--doc", PCB, "--window", WIN], timeout=300, tag=f"ov-track-{net}")
            pid = ((parse(out) or {}).get("result") or {}).get("primitiveId")
            if rc != 0 or not pid: af.append(net); log(" OVTRACKFAIL", net, ln)
            else: done_s += 1
        for v in e["vias"]:
            rc, out, err = run(["easyeda", "pcb", "via", "--x", str(v[0]), "--y", str(v[1]),
                                "--hole", "12", "--diameter", "20", "--net", net,
                                "--doc", PCB, "--window", WIN], timeout=300, tag=f"ov-via-{net}")
            pid = ((parse(out) or {}).get("result") or {}).get("primitiveId")
            if rc != 0 or not pid: af.append(net); log(" OVFAIL", net, v)
            else: done_v += 1
        log(f"net {net} done segs={done_s} vias={done_v} fails={len(af)}")
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-ov")
    run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-ov")
    log("OV4-APPLIED done_s:", done_s, "done_v:", done_v, "fails:", len(af))
else:
    log("DRY (pass apply)")

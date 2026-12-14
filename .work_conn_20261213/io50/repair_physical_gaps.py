import subprocess, os, json, time, math, collections, sys
sys.path.insert(0, r".work_subA_v41")
import astar as A
import numpy as np

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "repair_physical_gaps.log"), "a", encoding="utf-8")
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
def loadraw(fn):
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

APPLY = len(sys.argv) > 1 and sys.argv[1] == "apply"

rc, out, err = run(["easyeda", "pcb", "list", "--include-bbox", "--include-pads", "--doc", PCB, "--window", WIN], timeout=600, tag="list-now")
open(os.path.join(OUTDIR, "pcb_pg_snapshot.json"), "w", encoding="utf-8").write(out)
comps = loadj(os.path.join(OUTDIR, "pcb_pg_snapshot.json"))["components"]
pads = []
for c in comps:
    for p in c.get("pads") or []:
        w = float(p.get("width") or 63); h = float(p.get("height") or 63)
        if min(w, h) < 5: w = h = max(w, h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w, h) / 2.0, net=p.get("net") or "", shape=str(p.get("shape") or ""),
                         rect=("RECT" in str(p.get("shape") or ""))))
rc, out, err = run(["easyeda", "pcb", "track-list", "--precise", "--doc", PCB, "--window", WIN], timeout=600, tag="tracks-now")
open(os.path.join(OUTDIR, "tracks_pg_snapshot.json"), "w", encoding="utf-8").write(out)
lines = loadj(os.path.join(OUTDIR, "tracks_pg_snapshot.json")).get("lines") or []
rc, out, err = run(["easyeda", "pcb", "via-list", "--doc", PCB, "--window", WIN], timeout=600, tag="vias-now")
open(os.path.join(OUTDIR, "vias_pg_snapshot.json"), "w", encoding="utf-8").write(out)
vr = loadraw(os.path.join(OUTDIR, "vias_pg_snapshot.json")); vias_list = (vr.get("vias") if isinstance(vr, dict) else vr) or []
log("pads", len(pads), "segs", len(lines), "vias", len(vias_list))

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
segs0 = [(float(t["startX"]), float(t["startY"]), float(t["endX"]), float(t["endY"]), LAY2PLAN[t["layer"]]) for t in lines]
vias0 = [(float(v["x"]), float(v["y"])) for v in vias_list]
M = A.Maps(pads, segs0, vias0)
for p in rectpads:
    mark_rect(M.pad_track, p["x"], p["y"], p["r"], p["r"], A.infl(9.0))

def pk(x, y): return (round(float(x), 1), round(float(y), 1))
def segd(ex, ey, t):
    x1, y1, x2, y2 = t["startX"], t["startY"], t["endX"], t["endY"]
    dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
    if L2 == 0: return math.hypot(ex - x1, ey - y1)
    tt = max(0.0, min(1.0, ((ex - x1) * dx + (ey - y1) * dy) / L2))
    return math.hypot(ex - (x1 + tt * dx), ey - (y1 + tt * dy))

def build_union(net, extra_lines=None):
    ls = [t for t in lines if t["net"] == net]
    if extra_lines:
        for e in extra_lines:
            if e["net"] != net: continue
            for ln in e["lines"]:
                ls.append({"startX": ln["X1"], "startY": ln["Y1"], "endX": ln["X2"], "endY": ln["Y2"], "layer": {0:1,1:2,2:15,3:16,4:17,5:18}[ln["Layer"]], "primitiveId": "new"})
    vs = [v for v in vias_list if v.get("net") == net]
    if extra_lines:
        for e in extra_lines:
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
    # T-junctions same layer
    for t in ls:
        for e in [(t["startX"], t["startY"]), (t["endX"], t["endY"])]:
            for s in ls:
                if s["primitiveId"] == t["primitiveId"] or s["layer"] != t["layer"]: continue
                if segd(e[0], e[1], s) < 0.6:
                    union(pk(*e), pk(s["startX"], s["startY"]))
    for idx, p in enumerate(pads):
        if p["net"] != net: continue
        find(('pad', idx))
    for idx, p in enumerate(pads):
        if p["net"] != net: continue
        for t in ls:
            if segd(p["x"], p["y"], t) <= p["r"]:
                union(('pad', idx), pk(t["startX"], t["startY"]))
        for v in vs:
            if math.hypot(float(v["x"]) - p["x"], float(v["y"]) - p["y"]) <= p["r"] + 6:
                union(('pad', idx), pk(float(v["x"]), float(v["y"])))
    return find, ls, vs

import os as _os
TARGETS = _os.environ.get("PG_TARGETS", "DATA1,DATA2,DATA3,DATA4,DATA5,DATA6,DATA7,ERROR_CODE0,ERROR_CODE1,ERROR_CODE2,ERROR_CODE3,IMAGE_READY,RESULT1,RESULT2,RESULT3").split(",")

plans = []
for net in TARGETS:
    find, ls, vs = build_union(net)
    idxs = [i for i, p in enumerate(pads) if p["net"] == net]
    groups = collections.defaultdict(list)
    for i in idxs: groups[find(('pad', i))].append(pads[i])
    log(f" {net}: pads={len(idxs)} groups={sorted((len(v) for v in groups.values()), reverse=True)}")
    if len(groups) <= 1:
        log(f"  {net} already 1 group (union model)")
        continue
    if len(idxs) < 2:
        log(f"  {net} <2 pads, skip"); continue
    main_root = max(groups, key=lambda k: len(groups[k]))
    def in_main(x, y):
        return find(pk(x, y)) == main_root
    # sources: main-group segment endpoints + vias + main pads (rebuilt each round from committed state)
    def sources_now(extra):
        find2, ls2, vs2 = build_union(net, extra)
        srcs = []; seen = set()
        for t in ls2:
            for e in [(t["startX"], t["startY"]), (t["endX"], t["endY"])]:
                if find2(pk(*e)) == main_root and pk(*e) not in seen:
                    seen.add(pk(*e))
                    srcs.append({"ds": "MAIN", "pin": "s", "x": float(e[0]), "y": float(e[1]), "r": 6.0, "net": net})
        for v in vs2:
            if find2(pk(float(v["x"]), float(v["y"]))) == main_root and pk(float(v["x"]), float(v["y"])) not in seen:
                seen.add(pk(float(v["x"]), float(v["y"])))
                srcs.append({"ds": "MAINV", "pin": "s", "x": float(v["x"]), "y": float(v["y"]), "r": 6.0, "net": net})
        for p in groups[main_root]: srcs.append(dict(p))
        return srcs, find2
    extra = []
    pending = [pads[i] for i in idxs if find(('pad', i)) != main_root]
    oknet = True
    while pending:
        srcs, find2 = sources_now(extra)
        conns = list(srcs)
        tgt = min(pending, key=lambda q: min(math.hypot(q["x"] - c["x"], q["y"] - c["y"]) for c in conns))
        # order srcs by euclid to tgt (try nearest 24; full sweep too slow)
        conns.sort(key=lambda c: math.hypot(c["x"] - tgt["x"], c["y"] - tgt["y"]))
        found = None; found_src = None
        # Fast path: evaluate sources nearest-first; FIRST success wins (astar cost already near-optimal per source).
        for src in conns[:16]:
            for vc in (90.0, 40.0, 160.0, 25.0, 300.0):
                tb, vb = M.for_net(byn[net])
                r = A.astar(tb, vb, src, tgt, via_cost=vc, max_exp=6000000)
                if r is None: continue
                lines_, vias_ = r
                mm = rect_min(lines_, net)
                if mm < 6.0: continue
                found = (sum(math.hypot(l["X2"] - l["X1"], l["Y2"] - l["Y1"]) for l in lines_), lines_, vias_, mm); found_src = src
                break
            if found: break
        if not found:
            # widen: try ALL conns sources before declaring fail
            for src in conns[16:]:
                for vc in (90.0, 40.0, 160.0, 25.0, 300.0):
                    tb, vb = M.for_net(byn[net])
                    r = A.astar(tb, vb, src, tgt, via_cost=vc, max_exp=6000000)
                    if r is None: continue
                    lines_, vias_ = r
                    mm = rect_min(lines_, net)
                    if mm < 6.0: continue
                    found = (sum(math.hypot(l["X2"] - l["X1"], l["Y2"] - l["Y1"]) for l in lines_), lines_, vias_, mm); found_src = src
                    break
                if found: break
            if not found:
                log(f"  {net} FAIL to {tgt['ds']}.{tgt['pin']}")
                oknet = False; break
        _, lines_, vias_, mm = found
        entry = {"net": net, "lines": lines_, "vias": [list(v) for v in vias_]}
        log(f"  {net} -> {tgt['ds']}.{tgt['pin']} from {found_src['ds']} ({found_src['x']},{found_src['y']}) segs={len(lines_)} vias={len(vias_)} rect_min={mm:.2f}")
        extra.append(entry); plans.append(entry)
        M.commit(lines_, vias_)
        pending.remove(tgt)
        # refresh groups/main_root for next pending (main stays same root object? roots may change after unions; recompute)
        find3, _, _ = build_union(net, extra)
        groups3 = collections.defaultdict(list)
        for i in idxs: groups3[find3(('pad', i))].append(pads[i])
        if len(groups3) == 1:
            pending = []
            log(f"  {net} merged into 1 group")
            break
        # update main to largest group (contains merged pads)
        main_root = max(groups3, key=lambda k: len(groups3[k]))
        groups = groups3
        pending = [pads[i] for i in idxs if find3(('pad', i)) != main_root]
    if not oknet:
        log(f" {net} FAILED (skipping, continuing)")
        continue
    log(f" {net} bridged")

json.dump(plans, open(os.path.join(OUTDIR, "pg_plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("PG plans entries:", len(plans), "segs:", sum(len(e['lines']) for e in plans), "vias:", sum(len(e['vias']) for e in plans))

if APPLY:
    LAY = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
    done = 0; fails = 0
    for e in plans:
        net = e["net"]
        for ln in e["lines"]:
            rc, out, err = run(["easyeda", "pcb", "track", "--x1", str(ln["X1"]), "--y1", str(ln["Y1"]),
                                "--x2", str(ln["X2"]), "--y2", str(ln["Y2"]),
                                "--layer", str(LAY[ln["Layer"]]), "--width", "6", "--net", net,
                                "--doc", PCB, "--window", WIN], timeout=300, tag=f"pg-track-{net}")
            d = parse(out); pid = ((d or {}).get("result") or {}).get("primitiveId")
            if rc != 0 or not pid: fails += 1; log("  PGTRACKFAIL", net, ln)
            else: done += 1
        for v in e["vias"]:
            rc, out, err = run(["easyeda", "pcb", "via", "--x", str(v[0]), "--y", str(v[1]),
                                "--hole", "12", "--diameter", "20", "--net", net,
                                "--doc", PCB, "--window", WIN], timeout=300, tag=f"pg-via-{net}")
            d = parse(out); pid = ((d or {}).get("result") or {}).get("primitiveId")
            if rc != 0 or not pid: fails += 1; log("  PGFAIL", net, v)
            else: done += 1
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-pg")
    run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-pg")
    log("PG-APPLIED done:", done, "fails:", fails)
else:
    log("DRY (pass apply)")

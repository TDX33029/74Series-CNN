import subprocess, os, json, time, math, collections, sys
sys.path.insert(0, r".work_subA_v41")
import astar as A
import numpy as np

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "fix_dangling2.log"), "a", encoding="utf-8")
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
    if rc != 0: log(" OUTtail:", out[-400:].replace("\n", " "), err[-200:].replace("\n", " "))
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

APPLY = len(sys.argv) > 1 and sys.argv[1] == "apply"

rc, out, err = run(["easyeda", "pcb", "list", "--include-bbox", "--include-pads", "--doc", PCB, "--window", WIN], timeout=600, tag="list-now")
open(os.path.join(OUTDIR, "pcb_dangle2_snapshot.json"), "w", encoding="utf-8").write(out)
comps = loadj(os.path.join(OUTDIR, "pcb_dangle2_snapshot.json"))["components"]
pads = []
for c in comps:
    for p in c.get("pads") or []:
        w = float(p.get("width") or 63); h = float(p.get("height") or 63)
        if min(w, h) < 5: w = h = max(w, h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w, h) / 2.0, net=p.get("net") or "", pid=p.get("primitiveId") or "", shape=str(p.get("shape") or "")))
rc, out, err = run(["easyeda", "pcb", "track-list", "--precise", "--doc", PCB, "--window", WIN], timeout=600, tag="tracks-now")
open(os.path.join(OUTDIR, "tracks_dangle2_snapshot.json"), "w", encoding="utf-8").write(out)
lines = loadj(os.path.join(OUTDIR, "tracks_dangle2_snapshot.json")).get("lines") or []
rc, out, err = run(["easyeda", "pcb", "via-list", "--doc", PCB, "--window", WIN], timeout=600, tag="vias-now")
open(os.path.join(OUTDIR, "vias_dangle2_snapshot.json"), "w", encoding="utf-8").write(out)
vr = loadj(os.path.join(OUTDIR, "vias_dangle2_snapshot.json")); vias_list = (vr.get("vias") if isinstance(vr, dict) else vr) or []
log("pads", len(pads), "segs", len(lines), "vias", len(vias_list))

def pk(x, y): return (round(float(x), 1), round(float(y), 1))
def segd(px, py, t):
    x1, y1, x2, y2 = t["startX"], t["startY"], t["endX"], t["endY"]
    dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
    if L2 == 0: return math.hypot(px - x1, py - y1)
    tt = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(px - (x1 + tt * dx), py - (y1 + tt * dy))
def epkey(t, which):
    x = t["startX"] if which == 0 else t["endX"]; y = t["startY"] if which == 0 else t["endY"]
    return (t["layer"], pk(x, y))

byn = collections.defaultdict(list)
for idx, p in enumerate(pads): byn[p["net"]].append(idx)
rectpads = [p for p in pads if "RECT" in p["shape"]]
def rect_min(lines_, net):
    m = 1e9
    for ln in lines_:
        for p in rectpads:
            if p["net"] == net: continue
            v = seg_rect_edge(float(ln["X1"]), float(ln["Y1"]), float(ln["X2"]), float(ln["Y2"]), p["x"], p["y"], p["r"], p["r"])
            if v < m: m = v
    return m

def net_union(segs, net, extra=None):
    ss = [t for t in segs if (t.get("net") or "") == net]
    if extra:
        for e in extra:
            if e["net"] != net: continue
            for ln in e["lines"]:
                ss.append({"startX": ln["X1"], "startY": ln["Y1"], "endX": ln["X2"], "endY": ln["Y2"],
                           "layer": {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}[ln["Layer"]], "primitiveId": "new"})
    vv = [v for v in vias_list if (v.get("net") or "") == net]
    if extra:
        for e in extra:
            if e["net"] != net: continue
            for v in e["vias"]: vv.append({"x": v[0], "y": v[1], "net": net})
    parent = {}
    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    def uni(a, b):
        ra, rb = find(a), find(b)
        if ra != rb: parent[ra] = rb
    ends = [pads[i] for i in byn.get(net, [])]
    for t in ss: uni(epkey(t, 0), epkey(t, 1))
    by_layer = collections.defaultdict(list)
    for t in ss: by_layer[t["layer"]].append(t)
    for t in ss:
        for which in (0, 1):
            x = t["startX"] if which == 0 else t["endX"]; y = t["startY"] if which == 0 else t["endY"]
            for s2 in by_layer[t["layer"]]:
                if s2["primitiveId"] == t["primitiveId"]: continue
                if segd(x, y, s2) < 0.6: uni(epkey(t, which), epkey(s2, 0))
    vxy = set(pk(v["x"], v["y"]) for v in vv)
    for v in vv: uni(('v', pk(v["x"], v["y"])), ('vxy', pk(v["x"], v["y"])))
    for t in ss:
        for which in (0, 1):
            x = t["startX"] if which == 0 else t["endX"]; y = t["startY"] if which == 0 else t["endY"]
            if pk(x, y) in vxy: uni(epkey(t, which), ('vxy', pk(x, y)))
    for i, pi in enumerate(byn.get(net, [])):
        p = pads[pi]
        find(('ep', pi))
        for t in ss:
            if segd(p["x"], p["y"], t) <= p["r"]: uni(('ep', pi), epkey(t, 0))
        for v in vv:
            if math.hypot(float(v["x"]) - p["x"], float(v["y"]) - p["y"]) <= p["r"] + 6:
                uni(('ep', pi), ('vxy', pk(v["x"], v["y"])))
    roots = [('ep', i) for i in range(len(byn.get(net, [])))]
    return find, ss, vv, roots

def reach_key(segs, net):
    find, ss, vv, roots = net_union(segs, net)
    return frozenset(find(r) for r in roots)

def bare_leaves(segs):
    deg = collections.Counter()
    for t in segs:
        deg[epkey(t, 0)] += 1; deg[epkey(t, 1)] += 1
    by_layer = collections.defaultdict(list)
    for t in segs: by_layer[t["layer"]].append(t)
    touch = collections.defaultdict(int)
    for t in segs:
        for which in (0, 1):
            x = t["startX"] if which == 0 else t["endX"]; y = t["startY"] if which == 0 else t["endY"]
            for s2 in by_layer[t["layer"]]:
                if s2["primitiveId"] == t["primitiveId"]: continue
                if segd(x, y, s2) < 0.6: touch[epkey(t, which)] += 1
    via_nodes = set()
    for v in vias_list:
        for lay in (1, 2, 15, 16, 17, 18): via_nodes.add((lay, pk(v["x"], v["y"])))
    out = []
    for t in segs:
        for which in (0, 1):
            k = epkey(t, which)
            if deg[k] + touch.get(k, 0) > 1: continue
            if k in via_nodes: continue
            x = t["startX"] if which == 0 else t["endX"]; y = t["startY"] if which == 0 else t["endY"]
            pad_at = None
            for p in pads:
                if math.hypot(p["x"] - x, p["y"] - y) <= max(p["r"], 1.0):
                    pad_at = p; break
            if pad_at is None:
                out.append((t, which, x, y))
    return out

# guarded prune: only remove a leaf segment if removing it does not change its net's pad-root partition
base_keys = {}
for net in byn:
    if net and len(byn[net]) >= 2 and net not in ("GND", "+5V", "+VLED"):
        base_keys[net] = reach_key(lines, net)
cur = list(lines)
delete_ids = []
for it in range(60):
    bl = bare_leaves(cur)
    if not bl: break
    progressed = 0
    for t, which, x, y in bl:
        if t["primitiveId"] in delete_ids: continue
        net = t.get("net") or ""
        trial = [s for s in cur if s["primitiveId"] != t["primitiveId"]]
        if net in base_keys:
            if reach_key(trial, net) != base_keys[net]:
                continue
        delete_ids.append(t["primitiveId"])
        cur = trial
        progressed += 1
    log(f" guarded-prune iter{it}: +{progressed} (cum {len(delete_ids)})")
    if progressed == 0: break
log("GUARDED deleted tracks:", len(delete_ids), dict(collections.Counter(next(s.get('net') or '' for s in lines if s['primitiveId']==i) for i in delete_ids)))

# remaining bare leaves after guarded prune
rem_bl = bare_leaves(cur)
log("remaining bare leaves:", len(rem_bl), [(t.get('net'), t['primitiveId'][:10]) for t, w_, x, y in rem_bl])

# check pad partitions after prune vs baseline for signal nets; bridge only real disconnections (non-empty net)
plans = []
extra = []
for net in sorted(base_keys):
    ends_idx = byn[net]
    for rnd in range(16):
        find, ss, vv, roots = net_union(cur, net, extra)
        rset = set(find(r) for r in roots)
        if len(rset) <= 1: break
        groups = collections.defaultdict(list)
        for i, pi in enumerate(ends_idx): groups[find(('ep', i))].append(pads[pi])
        main_root = max(groups, key=lambda k: len(groups[k]))
        pending = [pads[pi] for i, pi in enumerate(ends_idx) if find(('ep', i)) != main_root]
        srcs = []; seen = set()
        for t in ss:
            for which in (0, 1):
                x = t["startX"] if which == 0 else t["endX"]; y = t["startY"] if which == 0 else t["endY"]
                if find(epkey(t, which)) == main_root and pk(x, y) not in seen:
                    seen.add(pk(x, y)); srcs.append({"ds": "MAIN", "pin": "s", "x": float(x), "y": float(y), "r": 6.0, "net": net})
        for v in vv:
            if find(('vxy', pk(float(v["x"]), float(v["y"])))) == main_root and pk(float(v["x"]), float(v["y"])) not in seen:
                seen.add(pk(float(v["x"]), float(v["y"]))); srcs.append({"ds": "MAINV", "pin": "s", "x": float(v["x"]), "y": float(v["y"]), "r": 6.0, "net": net})
        for p in groups[main_root]: srcs.append(dict(p))
        tgt = min(pending, key=lambda q: min(math.hypot(q["x"] - c["x"], q["y"] - c["y"]) for c in srcs))
        srcs.sort(key=lambda c: math.hypot(c["x"] - tgt["x"], c["y"] - tgt["y"]))
        # plan obstacles lazily on first bridge need
        found = None; found_src = None
        for src in srcs[:30]:
            for vc in (90.0, 40.0, 160.0, 25.0, 300.0):
                LAY2PLAN = {1: 0, 2: 1, 15: 2, 16: 3, 17: 4, 18: 5}
                segs0 = [(float(t["startX"]), float(t["startY"]), float(t["endX"]), float(t["endY"]), LAY2PLAN[t["layer"]]) for t in cur]
                vias0 = [(float(v["x"]), float(v["y"])) for v in vias_list]
                MM = A.Maps(pads, segs0, vias0)
                for p in rectpads:
                    mark_rect(MM.pad_track, p["x"], p["y"], p["r"], p["r"], A.infl(9.0))
                for e in extra:
                    MM.commit(e["lines"], [tuple(v) for v in e["vias"]])
                tb, vb = MM.for_net(byn[net] and [pads[i] for i in ends_idx])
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
            log(f" {net} BRIDGE FAIL to {tgt['ds']}.{tgt['pin']}")
            sys.exit(3)
        lines_, vias_, mm = found
        log(f" {net} -> {tgt['ds']}.{tgt['pin']} from {found_src['ds']} ({found_src['x']},{found_src['y']}) segs={len(lines_)} vias={len(vias_)} rect_min={mm:.2f}")
        entry = {"net": net, "lines": lines_, "vias": [list(v) for v in vias_]}
        extra.append(entry); plans.append(entry)

json.dump({"plans": plans, "del_tracks": sorted(delete_ids)},
          open(os.path.join(OUTDIR, "dangle2_plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("DANGLE2 plans entries:", len(plans), "segs:", sum(len(e['lines']) for e in plans), "vias:", sum(len(e['vias']) for e in plans), "deletes:", len(delete_ids))

if APPLY:
    def del_batch(ids):
        fails = 0
        for i in range(0, len(ids), 100):
            chunk = ids[i:i+100]
            rc, out, err = run(["easyeda", "pcb", "track-delete", "--ids", ",".join(chunk), "--doc", PCB, "--window", WIN], timeout=600, tag="track-delete")
            d = parse(out)
            log(f" track-delete batch {i//100} n={len(chunk)} rc={rc} ok={(d or {}).get('ok')}")
            if rc != 0 or (d or {}).get("ok") is not True: fails += 1
        return fails
    fails = del_batch(sorted(delete_ids))
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-del")
    run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-del")
    LAY = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
    done_s = 0; done_v = 0; af = []
    for e in plans:
        net = e["net"]
        for ln in e["lines"]:
            rc, out, err = run(["easyeda", "pcb", "track", "--x1", str(ln["X1"]), "--y1", str(ln["Y1"]),
                                "--x2", str(ln["X2"]), "--y2", str(ln["Y2"]),
                                "--layer", str(LAY[ln["Layer"]]), "--width", "6", "--net", net,
                                "--doc", PCB, "--window", WIN], timeout=300, tag=f"dangle-track-{net}")
            pid = ((parse(out) or {}).get("result") or {}).get("primitiveId")
            if rc != 0 or not pid: af.append(net); log(" DANGLETRACKFAIL", net, ln)
            else: done_s += 1
        for v in e["vias"]:
            rc, out, err = run(["easyeda", "pcb", "via", "--x", str(v[0]), "--y", str(v[1]),
                                "--hole", "12", "--diameter", "20", "--net", net,
                                "--doc", PCB, "--window", WIN], timeout=300, tag=f"dangle-via-{net}")
            pid = ((parse(out) or {}).get("result") or {}).get("primitiveId")
            if rc != 0 or not pid: af.append(net); log(" DANGLEVIAFAIL", net, v)
            else: done_v += 1
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-dangle")
    run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-dangle")
    log("DANGLE2-APPLIED done_s:", done_s, "done_v:", done_v, "fails:", len(af), "delete_fails:", fails)
else:
    log("DRY (pass apply)")

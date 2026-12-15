import subprocess, os, json, time, math, collections, sys
sys.path.insert(0, r".work_subA_v41")
import astar as A
import numpy as np

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "repair_bare7_damage.log"), "a", encoding="utf-8")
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
# deleted stumps: (prefix, net, dangling-end point, inward end point)
STUMPS = [
    ("0639d2daa6", "DATA7", (8537.5, -462.5), (8512.5, -437.5)),
    ("9d125711d5", "RESET_N", (6237.5, -1700.0), (6100.0, -1837.5)),
    ("e18c1f4984", "BUSY", (10387.5, -1575.0), (10500.0, -1462.5)),
    ("5fd19c6b4f", "ERROR", (9287.5, -2300.0), (9237.5, -2350.0)),
    ("acbdb2250d", "ERROR", (9862.5, -1600.0), (9900.0, -1562.5)),
    ("bb53d15405", "ERROR", (10262.5, -1400.0), (10437.5, -1225.0)),
    ("4abe70fc63", "DATA7", (5062.5, -1150.0), (4987.5, -1225.0)),
]

rc, out, err = run(["easyeda", "pcb", "list", "--include-bbox", "--include-pads", "--doc", PCB, "--window", WIN], timeout=600, tag="list-now")
open(os.path.join(OUTDIR, "pcb_repair7_snapshot.json"), "w", encoding="utf-8").write(out)
comps = loadj(os.path.join(OUTDIR, "pcb_repair7_snapshot.json"))["components"]
pads = []
for c in comps:
    for p in c.get("pads") or []:
        w = float(p.get("width") or 63); h = float(p.get("height") or 63)
        if min(w, h) < 5: w = h = max(w, h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w, h) / 2.0, net=p.get("net") or "", pid=p.get("primitiveId") or "", shape=str(p.get("shape") or "")))
rc, out, err = run(["easyeda", "pcb", "track-list", "--precise", "--doc", PCB, "--window", WIN], timeout=600, tag="tracks-now")
open(os.path.join(OUTDIR, "tracks_repair7_snapshot.json"), "w", encoding="utf-8").write(out)
lines = loadj(os.path.join(OUTDIR, "tracks_repair7_snapshot.json")).get("lines") or []
rc, out, err = run(["easyeda", "pcb", "via-list", "--doc", PCB, "--window", WIN], timeout=600, tag="vias-now")
open(os.path.join(OUTDIR, "vias_repair7_snapshot.json"), "w", encoding="utf-8").write(out)
vr = loadj(os.path.join(OUTDIR, "vias_repair7_snapshot.json")); vias_list = (vr.get("vias") if isinstance(vr, dict) else vr) or []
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

def net_groups(segs_extra):
    res = {}
    for net in ("DATA7", "RESET_N", "BUSY", "ERROR"):
        ss = [t for t in lines if (t.get("net") or "") == net]
        for e in segs_extra:
            if e["net"] != net: continue
            for ln in e["lines"]:
                ss.append({"startX": ln["X1"], "startY": ln["Y1"], "endX": ln["X2"], "endY": ln["Y2"],
                           "layer": {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}[ln["Layer"]], "primitiveId": "new"})
        vv = [v for v in vias_list if (v.get("net") or "") == net]
        for e in segs_extra:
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
        ends = [pads[i] for i in byn[net]]
        for i, p in enumerate(ends):
            find(('ep', i))
            for t in ss:
                if segd(p["x"], p["y"], t) <= p["r"]: uni(('ep', i), epkey(t, 0))
            for v in vv:
                if math.hypot(float(v["x"]) - p["x"], float(v["y"]) - p["y"]) <= p["r"] + 6:
                    uni(('ep', i), ('vxy', pk(v["x"], v["y"])))
        res[net] = (find, ss, vv, ends)
    return res

LAY2PLAN = {1: 0, 2: 1, 15: 2, 16: 3, 17: 4, 18: 5}
segs0 = [(float(t["startX"]), float(t["startY"]), float(t["endX"]), float(t["endY"]), LAY2PLAN[t["layer"]]) for t in lines]
vias0 = [(float(v["x"]), float(v["y"])) for v in vias_list]
M = A.Maps(pads, segs0, vias0)
for p in rectpads:
    mark_rect(M.pad_track, p["x"], p["y"], p["r"], p["r"], A.infl(9.0))
log("seeded obstacles:", len(segs0), "vias", len(vias0))

plans = []
# 1) re-add the 7 deleted stumps exactly (HV/45 components only)
def decompose(x1, y1, x2, y2, layer):
    if x1 == x2 or y1 == y2:
        return [{"X1": x1, "Y1": y1, "X2": x2, "Y2": y2, "Layer": LAY2PLAN[layer], "Width": 6}]
    mx = x2 if abs(x2 - x1) >= abs(y2 - y1) else x1
    my = y2 if abs(x2 - x1) >= abs(y2 - y1) else y1
    # L-shape: horiz then vert through (mx, y1) or (x1, my): pick corner on 45-consistent grid
    if abs(x2 - x1) >= abs(y2 - y1):
        cx, cy = x2, y1
    else:
        cx, cy = x1, y2
    return [{"X1": x1, "Y1": y1, "X2": cx, "Y2": cy, "Layer": LAY2PLAN[layer], "Width": 6},
            {"X1": cx, "Y1": cy, "X2": x2, "Y2": y2, "Layer": LAY2PLAN[layer], "Width": 6}]

stump_layer = {"0639d2daa6": 1, "9d125711d5": 15, "e18c1f4984": 1, "5fd19c6b4f": 1, "acbdb2250d": 15, "bb53d15405": 17, "4abe70fc63": 2}
for pre, net, dang, inw in STUMPS:
    lay = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
    inv = {v: k for k, v in lay.items()}
    ls = decompose(inw[0], inw[1], dang[0], dang[1], stump_layer[pre])
    # decompose returns Layer in plan numbers already via LAY2PLAN
    plans.append({"net": net, "lines": ls, "vias": []})
    M.commit(ls, [])
    log(f" restore stump {pre} {net} segs={len(ls)}")

# 2) union-check is unreliable (proved); skipped. net-path/DRC after apply decides.
# (bridge loop disabled)
if False:
    pass
if False:
  for net in ("DATA7", "RESET_N", "BUSY", "ERROR"):
    for rnd in range(16):
        G = net_groups(plans)
        find, ss, vv, ends = G[net]
        groups = collections.defaultdict(list)
        for i, p in enumerate(ends): groups[find(('ep', i))].append(p)
        log(f" {net} round{rnd} groups={[len(v) for v in groups.values()]}")
        if len(groups) <= 1: break
        main_root = max(groups, key=lambda k: len(groups[k]))
        pending = [p for i, p in enumerate(ends) if find(('ep', i)) != main_root]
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
        found = None; found_src = None
        for src in srcs[:30]:
            for vc in (90.0, 40.0, 160.0, 25.0, 300.0):
                tb, vb = M.for_net([pads[i] for i in byn[net]])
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
        plans.append({"net": net, "lines": lines_, "vias": [list(v) for v in vias_]})
        M.commit(lines_, vias_)

json.dump({"plans": plans}, open(os.path.join(OUTDIR, "repair7_plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("REPAIR7 plans entries:", len(plans), "segs:", sum(len(e['lines']) for e in plans), "vias:", sum(len(e['vias']) for e in plans))

if APPLY:
    LAY = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
    done_s = 0; done_v = 0; af = []
    for e in plans:
        net = e["net"]
        for ln in e["lines"]:
            rc, out, err = run(["easyeda", "pcb", "track", "--x1", str(ln["X1"]), "--y1", str(ln["Y1"]),
                                "--x2", str(ln["X2"]), "--y2", str(ln["Y2"]),
                                "--layer", str(LAY[ln["Layer"]]), "--width", "6", "--net", net,
                                "--doc", PCB, "--window", WIN], timeout=300, tag=f"repair7-track-{net}")
            pid = ((parse(out) or {}).get("result") or {}).get("primitiveId")
            if rc != 0 or not pid: af.append(net); log(" REPAIR7TRACKFAIL", net, ln)
            else: done_s += 1
        for v in e["vias"]:
            rc, out, err = run(["easyeda", "pcb", "via", "--x", str(v[0]), "--y", str(v[1]),
                                "--hole", "12", "--diameter", "20", "--net", net,
                                "--doc", PCB, "--window", WIN], timeout=300, tag=f"repair7-via-{net}")
            pid = ((parse(out) or {}).get("result") or {}).get("primitiveId")
            if rc != 0 or not pid: af.append(net); log(" REPAIR7VIAFAIL", net, v)
            else: done_v += 1
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-repair7")
    run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-repair7")
    log("REPAIR7-APPLIED done_s:", done_s, "done_v:", done_v, "fails:", len(af))
else:
    log("DRY (pass apply)")

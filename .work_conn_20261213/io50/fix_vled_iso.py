import subprocess, os, json, time, math, sys
sys.path.insert(0, r".work_subA_v41")
import astar as A
import numpy as np

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "fix_vled_iso.log"), "a", encoding="utf-8")
def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True); logf.write(s + "\n"); logf.flush()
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
def run(args, timeout=600, tag=""):
    t0 = time.time()
    try:
        p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env)
        rc, out, err = p.returncode, p.stdout or "", p.stderr or ""
    except subprocess.TimeoutExpired:
        rc, out, err = -99, "", "TIMEOUT"
    log(tag, "rc", rc, f"t={time.time()-t0:.0f}s")
    if rc != 0: log(" OUTtail:", out[-500:].replace("\n", " "), err[-200:].replace("\n", " "))
    return rc, out, err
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
ISO = [("B06_CONV2_EXT", "9"), ("B06_CONV2_EXT", "10"), ("B09_FC2_EXT", "9"), ("B09_FC2_EXT", "10"),
       ("B10_ARGMAX_EXT", "9"), ("B10_ARGMAX_EXT", "10"), ("B11-2_BUSFAB", "10")]

rc, out, err = run(["easyeda", "pcb", "list", "--include-bbox", "--include-pads", "--doc", PCB, "--window", WIN], timeout=600, tag="list-now")
open(os.path.join(OUTDIR, "pcb_vlediso_snapshot.json"), "w", encoding="utf-8").write(out)
comps = loadj(os.path.join(OUTDIR, "pcb_vlediso_snapshot.json"))["components"]
pads = []
for c in comps:
    for p in c.get("pads") or []:
        w = float(p.get("width") or 63); h = float(p.get("height") or 63)
        if min(w, h) < 5: w = h = max(w, h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w, h) / 2.0, net=p.get("net") or "", pid=p.get("primitiveId") or "", shape=str(p.get("shape") or "")))
rc, out, err = run(["easyeda", "pcb", "track-list", "--precise", "--doc", PCB, "--window", WIN], timeout=600, tag="tracks-now")
open(os.path.join(OUTDIR, "tracks_vlediso_snapshot.json"), "w", encoding="utf-8").write(out)
lines = loadj(os.path.join(OUTDIR, "tracks_vlediso_snapshot.json")).get("lines") or []
rc, out, err = run(["easyeda", "pcb", "via-list", "--doc", PCB, "--window", WIN], timeout=600, tag="vias-now")
open(os.path.join(OUTDIR, "vias_vlediso_snapshot.json"), "w", encoding="utf-8").write(out)
vr = loadj(os.path.join(OUTDIR, "vias_vlediso_snapshot.json")); vias_list = (vr.get("vias") if isinstance(vr, dict) else vr) or []
log("pads", len(pads), "segs", len(lines), "vias", len(vias_list))

byn = {}
for p in pads: byn.setdefault(p["net"], []).append(p)
rectpads = [p for p in pads if "RECT" in p["shape"]]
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

def segd(px, py, t):
    x1, y1, x2, y2 = t["startX"], t["startY"], t["endX"], t["endY"]
    dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
    if L2 == 0: return math.hypot(px - x1, py - y1)
    tt = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(px - (x1 + tt * dx), py - (y1 + tt * dy))

ends = byn.get("+VLED", [])
plans = []
conns = list(ends)
# connected set = pads already touched by a +VLED track ; start with those
touched = set()
for t in lines:
    if (t.get("net") or "") != "+VLED": continue
    for p in ends:
        if segd(p["x"], p["y"], t) <= p["r"]:
            touched.add((p["ds"], p["pin"]))
log("VLED pads total:", len(ends), "already on tracks:", len(touched))
pending = [p for p in ends if (p["ds"], p["pin"]) not in touched]
srcs_all = [p for p in ends if (p["ds"], p["pin"]) in touched]
for tgt0 in list(pending):
    tgt = tgt0
    found = None; found_src = None
    cands = sorted(srcs_all, key=lambda c: math.hypot(c["x"] - tgt["x"], c["y"] - tgt["y"]))
    for src in cands[:12]:
        for vc in (40.0, 90.0, 25.0, 160.0, 300.0):
            tb, vb = M.for_net([dict(p) for p in ends])
            lg = {}
            r = A.astar(tb, vb, src, tgt, via_cost=vc, max_exp=6000000, log=lg)
            if r is None: continue
            lines_, vias_ = r
            mm = rect_min(lines_, "+VLED")
            if mm < 6.0: continue
            found = (lines_, vias_, mm); found_src = src; break
        if found: break
        log(f"  VLED src {src['ds']}.{src['pin']} all-vc fail exp={lg.get('exp')}")
    if not found:
        log(f" VLED FAIL to {tgt['ds']}.{tgt['pin']}")
        sys.exit(3)
    lines_, vias_, mm = found
    log(f" VLED -> {tgt['ds']}.{tgt['pin']} from {found_src['ds']}.{found_src['pin']} segs={len(lines_)} vias={len(vias_)} rect_min={mm:.2f}")
    plans.append({"net": "+VLED", "lines": lines_, "vias": [list(v) for v in vias_]})
    M.commit(lines_, vias_)
    srcs_all.append(tgt)

json.dump({"plans": plans}, open(os.path.join(OUTDIR, "vlediso_plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("VLED-ISO plans entries:", len(plans), "segs:", sum(len(e['lines']) for e in plans), "vias:", sum(len(e['vias']) for e in plans))

if APPLY:
    LAY = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
    done_s = 0; done_v = 0; af = []
    for e in plans:
        for ln in e["lines"]:
            rc, out, err = run(["easyeda", "pcb", "track", "--x1", str(ln["X1"]), "--y1", str(ln["Y1"]),
                                "--x2", str(ln["X2"]), "--y2", str(ln["Y2"]),
                                "--layer", str(LAY[ln["Layer"]]), "--width", "6", "--net", "+VLED",
                                "--doc", PCB, "--window", WIN], timeout=300, tag="vlediso-track")
            pid = ((parse(out) or {}).get("result") or {}).get("primitiveId")
            if rc != 0 or not pid: af.append(1); log(" VLEDISOTRACKFAIL", ln)
            else: done_s += 1
        for v in e["vias"]:
            rc, out, err = run(["easyeda", "pcb", "via", "--x", str(v[0]), "--y", str(v[1]),
                                "--hole", "12", "--diameter", "20", "--net", "+VLED",
                                "--doc", PCB, "--window", WIN], timeout=300, tag="vlediso-via")
            pid = ((parse(out) or {}).get("result") or {}).get("primitiveId")
            if rc != 0 or not pid: af.append(1); log(" VLEDISOVIAFAIL", v)
            else: done_v += 1
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-vlediso")
    run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-vlediso")
    run(["easyeda", "pcb", "pour-rebuild", "--doc", PCB, "--window", WIN], timeout=2400, tag="pour-rebuild8")
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-vlediso2")
    log("VLEDISO-APPLIED done_s:", done_s, "done_v:", done_v, "fails:", len(af))
else:
    log("DRY (pass apply)")

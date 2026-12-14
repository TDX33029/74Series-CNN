import subprocess, os, json, time, math, collections

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "scan_orphans.log"), "w", encoding="utf-8")
def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True); logf.write(s + "\n"); logf.flush()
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
    if rc != 0: log(" OUTtail:", out[-400:].replace("\n", " "), err[-200:].replace("\n", " "))
    return rc, out, err

rc, out, err = run(["easyeda", "pcb", "list", "--include-bbox", "--include-pads", "--doc", PCB, "--window", WIN], timeout=600, tag="list")
open(os.path.join(OUTDIR, "pcb_orphan_snapshot.json"), "w", encoding="utf-8").write(out)
comps = loadj(os.path.join(OUTDIR, "pcb_orphan_snapshot.json"))["components"]
pads = []
for c in comps:
    for p in c.get("pads") or []:
        w = float(p.get("width") or 63); h = float(p.get("height") or 63)
        if min(w, h) < 5: w = h = max(w, h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w, h) / 2.0, net=p.get("net") or "", pid=p.get("primitiveId") or ""))
rc, out, err = run(["easyeda", "pcb", "track-list", "--precise", "--doc", PCB, "--window", WIN], timeout=600, tag="tracks")
open(os.path.join(OUTDIR, "tracks_orphan_snapshot.json"), "w", encoding="utf-8").write(out)
lines = loadj(os.path.join(OUTDIR, "tracks_orphan_snapshot.json")).get("lines") or []
rc, out, err = run(["easyeda", "pcb", "via-list", "--doc", PCB, "--window", WIN], timeout=600, tag="vias")
open(os.path.join(OUTDIR, "vias_orphan_snapshot.json"), "w", encoding="utf-8").write(out)
vr = loadj(os.path.join(OUTDIR, "vias_orphan_snapshot.json")); vias_list = (vr.get("vias") if isinstance(vr, dict) else vr) or []
log("pads", len(pads), "segs", len(lines), "vias", len(vias_list))

def pk(x, y): return (round(float(x), 1), round(float(y), 1))
def segd(ex, ey, t):
    x1, y1, x2, y2 = t["startX"], t["startY"], t["endX"], t["endY"]
    dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
    if L2 == 0: return math.hypot(ex - x1, ey - y1)
    tt = max(0.0, min(1.0, ((ex - x1) * dx + (ey - y1) * dy) / L2))
    return math.hypot(ex - (x1 + tt * dx), ey - (y1 + tt * dy))

# spatial index for pads by coarse cell
cell = 200.0
grid = collections.defaultdict(list)
for idx, p in enumerate(pads):
    grid[(int(p["x"] // cell), int(p["y"] // cell))].append(idx)
def pads_near(x, y, rad=70.0):
    out = []
    ci, cj = int(x // cell), int(y // cell)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            for idx in grid.get((ci + di, cj + dj), ()):
                p = pads[idx]
                if math.hypot(p["x"] - x, p["y"] - y) <= rad + p["r"]:
                    out.append(idx)
    return out

# nodes: endpoints + via centers + pads. edges: segs (per layer), via-pad, via-ep
parent = {}
def find(a):
    parent.setdefault(a, a)
    while parent[a] != a:
        parent[a] = parent[parent[a]]; a = parent[a]
    return a
def uni(a, b):
    ra, rb = find(a), find(b)
    if ra != rb: parent[ra] = rb

def ep(t, which):
    return ('ep', t["layer"], pk(t["startX"] if which == 0 else t["endX"], t["startY"] if which == 0 else t["endY"]))

for t in lines:
    uni(ep(t, 0), ep(t, 1))
for v in vias_list:
    uni(('via', pk(v["x"], v["y"])), ('vxy', pk(v["x"], v["y"])))
# same-layer endpoint-on-segment (T junctions)
by_layer = collections.defaultdict(list)
for t in lines: by_layer[t["layer"]].append(t)
for t in lines:
    for which in (0, 1):
        x = t["startX"] if which == 0 else t["endX"]; y = t["startY"] if which == 0 else t["endY"]
        for s2 in by_layer[t["layer"]]:
            if s2["primitiveId"] == t["primitiveId"]: continue
            if segd(x, y, s2) < 0.6:
                uni(ep(t, which), ep(s2, 0))
# via <-> endpoint same xy (any layer)
vxy_pts = set()
for v in vias_list: vxy_pts.add(pk(v["x"], v["y"]))
for t in lines:
    for which in (0, 1):
        x = t["startX"] if which == 0 else t["endX"]; y = t["startY"] if which == 0 else t["endY"]
        if pk(x, y) in vxy_pts:
            uni(ep(t, which), ('vxy', pk(x, y)))
# pad <-> endpoint / segment / via
pad_root = {}
for idx, p in enumerate(pads):
    if p["net"] == "": continue
    find(('pad', idx))
    for t in by_layer.values():
        pass
    for g in range(1):
        pass
    # segment touch: scan endpoints+segments near pad
    for j in pads_near(p["x"], p["y"], 70.0):
        pass
    # direct: segments whose endpoint or body within r of pad center
    # (nearby segments via endpoint grid)
    for t in lines:
        if segd(p["x"], p["y"], t) <= p["r"]:
            if t["net"] == p["net"]:
                uni(('pad', idx), ep(t, 0))
    for v in vias_list:
        if v.get("net") == p["net"] and math.hypot(float(v["x"]) - p["x"], float(v["y"]) - p["y"]) <= p["r"] + 6:
            uni(('pad', idx), ('vxy', pk(v["x"], v["y"])))
    pad_root[idx] = find(('pad', idx))

root_pads = collections.defaultdict(list)
for idx, r in pad_root.items():
    root_pads[r].append(idx)

# classify segs/vias
comp_segs = collections.defaultdict(list)
for t in lines: comp_segs[find(ep(t, 0))].append(t)
comp_vias = collections.defaultdict(list)
for v in vias_list: comp_vias[find(('vxy', pk(v["x"], v["y"])))].append(v)

all_roots = set(comp_segs) | set(comp_vias)
orphans = []
for r in all_roots:
    if r in root_pads: continue
    nets = collections.Counter()
    for t in comp_segs.get(r, ()): nets[t.get("net") or ""] += 1
    for v in comp_vias.get(r, ()): nets[v.get("net") or ""] += 1
    orphans.append((r, nets, comp_segs.get(r, []), comp_vias.get(r, [])))
orphans.sort(key=lambda z: -(len(z[2]) + len(z[3])))
log(f"components total={len(all_roots)} with-pads={len(root_pads)} ORPHAN components={len(orphans)}")
tot_t = sum(len(o[2]) for o in orphans); tot_v = sum(len(o[3]) for o in orphans)
log(f"orphan tracks={tot_t} vias={tot_v}")
for i, (r, nets, ts, vs) in enumerate(orphans):
    xs = [t["startX"] for t in ts] + [t["endX"] for t in ts] + [float(v["x"]) for v in vs]
    ys = [t["startY"] for t in ts] + [t["endY"] for t in ts] + [float(v["y"]) for v in vs]
    layers = sorted(set(t["layer"] for t in ts))
    near = []
    if xs and ys:
        cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
        for idx in pads_near(cx, cy, 150.0):
            p = pads[idx]
            near.append(f"{p['ds']}.{p['pin']}({p['net'] or '-'}@{p['x']:.0f},{p['y']:.0f},d={math.hypot(p['x']-cx,p['y']-cy):.0f})")
    log(f" ORPHAN#{i} tracks={len(ts)} vias={len(vs)} nets={dict(nets)} layers={layers} bbox x[{min(xs) if xs else 0:.0f}..{max(xs) if xs else 0:.0f}] y[{min(ys) if ys else 0:.0f}..{max(ys) if ys else 0:.0f}] near: {near[:6]}")

ioe = [p for p in pads if p["ds"] and "IOE" in p["ds"]]
log("IOE pads:", [(p["ds"], p["pin"], p["net"], p["x"], p["y"]) for p in ioe])
# segs whose bbox within 250mil of any IOE pad
ioe_orp = []
for r, nets, ts, vs in orphans:
    for t in ts:
        for p in ioe:
            if min(abs(t["startX"] - p["x"]), abs(t["endX"] - p["x"])) < 250 and min(abs(t["startY"] - p["y"]), abs(t["endY"] - p["y"])) < 250:
                ioe_orp.append(t); break
log("IOE-near orphan segs:", [(t["primitiveId"], t.get("net"), t["layer"], (t["startX"], t["startY"], t["endX"], t["endY"])) for t in ioe_orp])

json.dump({"orphans": [{"tracks": [t["primitiveId"] for t in ts], "vias": [v["primitiveId"] for v in vs],
                        "nets": dict(nets)} for r, nets, ts, vs in orphans]},
          open(os.path.join(OUTDIR, "orphan_scan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("SCAN-DONE")

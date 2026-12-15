import subprocess, os, json, time, math, collections

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "verify_orphans.log"), "w", encoding="utf-8")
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
    return rc, out, err

NETS = ['BUSY', 'DATA7', 'DONE', 'ERROR', 'ERROR_CODE1', 'IMAGE_DONE_N', 'IMAGE_READY', 'MODEL_DONE_N', 'MODEL_READY', 'POOL1_IN_ADDR11', 'RESET_N', 'RESULT0', 'RESULT2', 'RESULT_VALID']

rc, out, err = run(["easyeda", "pcb", "list", "--include-bbox", "--include-pads", "--doc", PCB, "--window", WIN], timeout=600, tag="list-now")
open(os.path.join(OUTDIR, "pcb_orphan_verify_snapshot.json"), "w", encoding="utf-8").write(out)
comps = loadj(os.path.join(OUTDIR, "pcb_orphan_verify_snapshot.json"))["components"]
pads = []
for c in comps:
    for p in c.get("pads") or []:
        w = float(p.get("width") or 63); h = float(p.get("height") or 63)
        if min(w, h) < 5: w = h = max(w, h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w, h) / 2.0, net=p.get("net") or "", pid=p.get("primitiveId") or ""))
rc, out, err = run(["easyeda", "pcb", "track-list", "--precise", "--doc", PCB, "--window", WIN], timeout=600, tag="tracks-now")
open(os.path.join(OUTDIR, "tracks_orphan_verify_snapshot.json"), "w", encoding="utf-8").write(out)
lines = loadj(os.path.join(OUTDIR, "tracks_orphan_verify_snapshot.json")).get("lines") or []
rc, out, err = run(["easyeda", "pcb", "via-list", "--doc", PCB, "--window", WIN], timeout=600, tag="vias-now")
open(os.path.join(OUTDIR, "vias_orphan_verify_snapshot.json"), "w", encoding="utf-8").write(out)
vr = loadj(os.path.join(OUTDIR, "vias_orphan_verify_snapshot.json")); vias_list = (vr.get("vias") if isinstance(vr, dict) else vr) or []
log("now pads", len(pads), "segs", len(lines), "vias", len(vias_list), "(before 10560/606)")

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

deg = collections.Counter()
for t in lines:
    deg[epkey(t, 0)] += 1; deg[epkey(t, 1)] += 1
by_layer = collections.defaultdict(list)
for t in lines: by_layer[t["layer"]].append(t)
touch = collections.defaultdict(int)
for t in lines:
    for which in (0, 1):
        x = t["startX"] if which == 0 else t["endX"]; y = t["startY"] if which == 0 else t["endY"]
        for s2 in by_layer[t["layer"]]:
            if s2["primitiveId"] == t["primitiveId"]: continue
            if segd(x, y, s2) < 0.6: touch[epkey(t, which)] += 1
via_nodes = set()
for v in vias_list:
    for lay in (1, 2, 15, 16, 17, 18): via_nodes.add((lay, pk(v["x"], v["y"])))
bare = []
for t in lines:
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
            bare.append((t, which, x, y))
log("BARE leaves now:", len(bare), [(t.get("net"), t["primitiveId"][:10]) for t, w_, x, y in bare[:20]])

byn = collections.defaultdict(list)
for idx, p in enumerate(pads): byn[p["net"]].append(idx)
def netpath(a, b, net):
    rc, out, err = run(["easyeda", "pcb", "net-path", "--from", a, "--to", b, "--net", net,
                        "--json", "--doc", PCB, "--window", WIN], timeout=300, tag=f"np {a}->{b}")
    d = parse(out); r = (d or {}).get("result") or d or {}
    return r
allok = 0
for net in NETS:
    ends = [pads[i] for i in byn.get(net, [])]
    if len(ends) < 2:
        log(f" {net}: pads={len(ends)} skip"); continue
    a = f"{ends[0]['ds']}.{ends[0]['pin']}"
    okc = 0
    for tgt in ends[1:]:
        b = f"{tgt['ds']}.{tgt['pin']}"
        r = netpath(a, b, net)
        if r.get("connected"): okc += 1
        else: log(f"  DISCONNECTED {net} {a}->{b}")
    log(f" {net} star {okc}/{len(ends)-1}")
    if okc == len(ends) - 1: allok += 1
log(f"STAR OK nets {allok}/14")

rc, out, err = run(["easyeda", "pcb", "drc", "--json", "--doc", PCB, "--window", WIN], timeout=900, tag="drc")
open(os.path.join(OUTDIR, "drc_orphan_after.json"), "w", encoding="utf-8").write(out)
d = parse(out); r = (d or {}).get("result") or d or {}
viol = r.get("violations") or []
print("viol type", type(viol).__name__, "len", len(viol) if isinstance(viol, list) else "?")
if isinstance(viol, list) and viol and isinstance(viol[0], dict) and "rule" in viol[0]:
    print("by rule", dict(collections.Counter(x.get("rule") for x in viol)))
    conn = [x for x in viol if x.get("rule") == "Connection Error"]
    print("connection by net", dict(collections.Counter(x.get("net") for x in conn)))
    print("signal disconnected:", [x for x in conn if x.get("net") not in ("GND", "+5V", "+VLED")][:10])
log("VERIFY-ORPHAN-DONE star_ok=", allok, "bare=", len(bare))

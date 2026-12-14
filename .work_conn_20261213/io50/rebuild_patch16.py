import subprocess, os, json, time, math
WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "rebuild_patch16.log"), "a", encoding="utf-8")
def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True); logf.write(s + "\n"); logf.flush()
def run(args, timeout=300, tag=""):
    t0 = time.time()
    try:
        p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env)
        rc, out, err = p.returncode, p.stdout or "", p.stderr or ""
    except subprocess.TimeoutExpired:
        rc, out, err = -99, "", "TIMEOUT"
    log(tag, "rc", rc, f"t={time.time()-t0:.0f}s")
    if rc != 0: log(" OUTtail:", (out or "")[-500:].replace("\n", " "), (err or "")[-300:].replace("\n", " "))
    return rc, out, err
def parse(out):
    i = out.find('{')
    if i < 0: return None
    try:
        d, _ = json.JSONDecoder().raw_decode(out[i:]); return d
    except Exception: return None
def load(fn):
    s = open(fn, encoding="utf-8", errors="replace").read()
    i = s.find('{'); d, _ = json.JSONDecoder().raw_decode(s[i:])
    return (d.get("result") or d).get("lines") or []

# targets: (net, pad exact, snap exact endpoint, layer)
# DATA1@B04R-2.47 pad end was deleted (probe cleanup removed its chain incl. the 2 patch segs at 3085). Others still have chains via rounded point - delete all patch segs of these 8 nets that touch the rounded pad points, then rebuild exact.
ROUNDED = {(3085,-1474),(4402,-1974),(2985,-1374),(4502,-1974),(3085,-1374),(4402,-1874),(4502,-1874),(5800,-410),(4402,-1774),(3085,-1274),(2985,-1174),(4502,-1774),(4402,-1674),(6000,-510),(2040,-2274),(5347,-2874)}
PATCH_NETS = {'DATA1','DATA2','DATA3','DATA4','DATA5','DATA6','DATA7','RESET_N'}

rc, out, err = run(["easyeda", "pcb", "track-list", "--precise", "--doc", PCB, "--window", WIN], timeout=600, tag="fresh")
open(os.path.join(OUTDIR, "tracks_before_rebuild16.json"), "w", encoding="utf-8").write(out)
cur = load(os.path.join(OUTDIR, "tracks_before_rebuild16.json"))
# patch segs: same net in PATCH_NETS and has an endpoint at a ROUNDED point (within 0.01) - these are the previous round's segments
todel = []
for t in cur:
    if t["net"] not in PATCH_NETS: continue
    for (ex,ey) in [(t["startX"],t["startY"]),(t["endX"],t["endY"])]:
        if any(abs(ex-rx)<0.01 and abs(ey-ry)<0.01 for (rx,ry) in ROUNDED):
            todel.append(t); break
log("patch segs to delete:", len(todel))
for t in todel: log(" del", t["primitiveId"], t["net"], (t["startX"],t["startY"]), (t["endX"],t["endY"]))
json.dump(todel, open(os.path.join(OUTDIR, "patch16_todelete.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
if todel:
    ids = ",".join(t["primitiveId"] for t in todel)
    rc, out, err = run(["easyeda", "pcb", "track-delete", "--ids", ids, "--doc", PCB, "--window", WIN], timeout=600, tag="delete-patch")
    d = parse(out); log("delete:", json.dumps(d, ensure_ascii=False)[:600] if d else out[-400:])
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-del")
    run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-del")

# exact jobs: pad exact center -> snap exact endpoint on same layer (HV45 dogleg via grid-aligned midpoint at 12.5 grid? Use direct axis/diag decomposition with exact endpoints only)
# Recompute from BEFORE-patch baseline? Use current (post-delete) board: snap = nearest same-net endpoint by euclid (excluding patch remnants which are gone).
rc, out, err = run(["easyeda", "pcb", "track-list", "--precise", "--doc", PCB, "--window", WIN], timeout=600, tag="postdel-list")
open(os.path.join(OUTDIR, "tracks_postdelete16.json"), "w", encoding="utf-8").write(out)
lines2 = load(os.path.join(OUTDIR, "tracks_postdelete16.json"))
by_net = {}
for t in lines2: by_net.setdefault(t["net"], []).append(t)
s = open(os.path.join(OUTDIR, "pcb_live_after_io.json"), encoding="utf-8", errors="replace").read()
i = s.find('{'); dd, _ = json.JSONDecoder().raw_decode(s[i:]); comps = dd["result"]["components"]
padpos = {}
for c in comps:
    for p in c.get("pads") or []: padpos[(c.get("designator"), str(p.get("padNumber")))] = (float(p["x"]), float(p["y"]))
TARGETS = {'DATA1':[('B04R_CONV1-2','47'),('B04R_CONV1-3','38')],'DATA2':[('B04R_CONV1-2','50'),('B04R_CONV1-3','37')],'DATA3':[('B04R_CONV1-2','49'),('B04R_CONV1-3','40')],'DATA4':[('B04R_CONV1-3','39'),('B09_FC2_EXT','48')],'DATA5':[('B04R_CONV1-3','42'),('B04R_CONV1-2','51')],'DATA6':[('B04R_CONV1-2','54'),('B04R_CONV1-3','41')],'DATA7':[('B04R_CONV1-3','44'),('B09_FC2_EXT','51')],'RESET_N':[('B04R_CONV1-10','32'),('B02_TIMING','20')]}

def hv45(px, py, qx, qy):
    segs = []
    if abs(px-qx) < 1e-9 and abs(py-qy) < 1e-9: return segs
    if abs(px-qx) < 1e-9 or abs(py-qy) < 1e-9 or abs(abs(px-qx)-abs(py-qy)) < 1e-6:
        return [(px,py,qx,qy)]
    ddx, ddy = qx-px, qy-py
    sx = 1 if ddx > 0 else -1; sy = 1 if ddy > 0 else -1
    d = min(abs(ddx), abs(ddy))
    mx, my = px+sx*d, py+sy*d
    segs.append((px,py,mx,my))
    segs.append((mx,my,qx,qy))
    return segs

newsegs = []
for net, refs in TARGETS.items():
    for ref in refs:
        px, py = padpos[ref]
        cands = []
        for t in by_net.get(net, []):
            for (ex,ey) in [(t["startX"],t["startY"]),(t["endX"],t["endY"])]:
                cands.append((math.hypot(px-ex,py-ey), (ex,ey), t["layer"]))
        cands.sort()
        dist, snap, lay = cands[0]
        path = hv45(px, py, snap[0], snap[1])
        log(net, ref, f"pad({px},{py}) snap={snap} dist={dist:.1f} L{lay} path={path}")
        for (x1,y1,x2,y2) in path:
            if x1==x2 and y1==y2: continue
            rc, out, err = run(["easyeda", "pcb", "track", "--x1", str(x1), "--y1", str(y1), "--x2", str(x2), "--y2", str(y2),
                                "--layer", str(lay), "--width", "6", "--net", net, "--doc", PCB, "--window", WIN], timeout=300, tag=f"rebuild-{net}")
            d = parse(out); res = (d or {}).get("result") or {}
            pid = res.get("primitiveId")
            log("  created pid:", pid, "ok:", (d or {}).get("ok"))
            newsegs.append({"net": net, "layer": lay, "seg": [x1,y1,x2,y2], "pid": pid, "rc": rc})
run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-rebuild")
run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-rebuild")
json.dump(newsegs, open(os.path.join(OUTDIR, "rebuild16_newsegs.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("REBUILD-DONE newsegs:", len(newsegs), "withpid:", sum(1 for s in newsegs if s["pid"]))

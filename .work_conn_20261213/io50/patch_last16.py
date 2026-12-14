import subprocess, os, json, time, math
WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "patch_last16.log"), "a", encoding="utf-8")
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

def load(fn):
    s = open(fn, encoding="utf-8", errors="replace").read()
    i = s.find('{'); d, _ = json.JSONDecoder().raw_decode(s[i:])
    return d.get("result") or d

def seg_pt(px,py,x1,y1,x2,y2):
    dx,dy=x2-x1,y2-y1; L=dx*dx+dy*dy
    if L==0: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L)); return math.hypot(px-(x1+t*dx),py-(y1+t*dy))

# fresh board state
rc, out, err = run(["easyeda", "pcb", "track-list", "--precise", "--doc", PCB, "--window", WIN], timeout=600, tag="fresh-tracks")
open(os.path.join(OUTDIR, "tracks_before_patch16.json"), "w", encoding="utf-8").write(out)
lines = load(os.path.join(OUTDIR, "tracks_before_patch16.json")).get("lines") or []
segs_by_net = {}
for t in lines: segs_by_net.setdefault(t["net"], []).append(t)

# (net, pad x,y) from DRC, pad radius for these 64P TH pads = 31.5
TARGETS = {
 'DATA1': [(3085,-1474),(4402,-1974)], 'DATA2': [(2985,-1374),(4502,-1974)],
 'DATA3': [(3085,-1374),(4402,-1874)], 'DATA4': [(4502,-1874),(5800,-410)],
 'DATA5': [(4402,-1774),(3085,-1274)], 'DATA6': [(2985,-1174),(4502,-1774)],
 'DATA7': [(4402,-1674),(6000,-510)], 'RESET_N': [(2040,-2274),(5347,-2874)],
}

def patch_path(px, py, seg):
    """return list of (x1,y1,x2,y2) HV45 segments from pad center to seg (join at closest point, snapped to seg param)."""
    x1,y1,x2,y2 = seg["startX"],seg["startY"],seg["endX"],seg["endY"]
    dx,dy = x2-x1, y2-y1; L2 = dx*dx+dy*dy
    if L2 == 0: qx,qy = x1,y1
    else:
        t = max(0.0, min(1.0, ((px-x1)*dx+(py-y1)*dy)/L2))
        qx,qy = x1+t*dx, y1+t*dy
    # HV45 dogleg: horizontal then vertical (or the reverse) in grid steps of 12.5 where possible.
    # Coordinates here are arbitrary mil; board tracks accept any endpoints. Use axis-aligned pair meeting at (qx,py) or (px,qy) choosing shorter.
    # Segment endpoints must be HV or 45 only: use diagonal when |dx|==|dy| approx; else two-seg L.
    segs = []
    if abs(px-qx) < 1e-9 and abs(py-qy) < 1e-9:
        return segs
    # 45-degree direct if equal after rounding to 1 decimal
    if abs(abs(px-qx)-abs(py-qy)) < 1e-6:
        segs.append((px,py,qx,qy))
    elif abs(px-qx) < 1e-9:
        segs.append((px,py,qx,qy))
    elif abs(py-qy) < 1e-9:
        segs.append((px,py,qx,qy))
    else:
        # L: horizontal to (qx,py), then vertical to (qx,qy). This makes one 90deg joint - AVOID.
        # Instead: 45deg partial + axis: move diagonally d=min(|dx|,|dy|) toward target, then axis remainder.
        ddx, ddy = qx-px, qy-py
        sx = 1 if ddx>0 else -1; sy = 1 if ddy>0 else -1
        d = min(abs(ddx), abs(ddy))
        mx, my = px+sx*d, py+sy*d
        if d > 0: segs.append((px,py,mx,my))
        # remainder is axis-aligned
        if abs(mx-qx) > 1e-9 or abs(my-qy) > 1e-9:
            segs.append((mx,my,qx,qy))
    return segs

fails = []; done = 0
for net, pts in TARGETS.items():
    same = segs_by_net.get(net, [])
    for (px, py) in pts:
        best = min(same, key=lambda t: seg_pt(px,py,t["startX"],t["startY"],t["endX"],t["endY"]))
        lay = best["layer"]
        path = patch_path(px, py, best)
        log(net, f"pad({px},{py}) -> seg L{lay} path={path}")
        for (x1,y1,x2,y2) in path:
            # skip zero-length
            if x1==x2 and y1==y2: continue
            rc, out, err = run(["easyeda", "pcb", "track", "--x1", str(x1), "--y1", str(y1),
                                "--x2", str(x2), "--y2", str(y2), "--layer", str(lay),
                                "--width", "6", "--net", net, "--doc", PCB, "--window", WIN], timeout=300, tag=f"patch-{net}")
            if rc != 0 or '"ok": true' not in out:
                fails.append({"net": net, "pad": [px,py], "seg": [x1,y1,x2,y2], "rc": rc})
                log(" PATCHFAIL", net, [x1,y1,x2,y2])
            else:
                done += 1
        # register new segs for subsequent pads (avoid reusing stale nearest)
        for (x1,y1,x2,y2) in path:
            same.append({"startX":x1,"startY":y1,"endX":x2,"endY":y2,"layer":lay,"net":net})
run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-patch")
run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-patch")
json.dump({"done": done, "fails": fails}, open(os.path.join(OUTDIR, "patch_last16_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("PATCH-DONE done:", done, "fails:", len(fails))

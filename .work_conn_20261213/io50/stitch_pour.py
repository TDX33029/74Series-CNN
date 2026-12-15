import subprocess, os, json, time, math, sys

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "stitch_pour.log"), "a", encoding="utf-8")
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
def run(args, timeout=900, tag=""):
    t0 = time.time()
    try:
        p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env)
        rc, out, err = p.returncode, p.stdout or "", p.stderr or ""
    except subprocess.TimeoutExpired:
        rc, out, err = -99, "", "TIMEOUT"
    log(tag, "rc", rc, f"t={time.time()-t0:.0f}s")
    if rc != 0: log(" OUTtail:", out[-700:].replace("\n", " "), err[-250:].replace("\n", " "))
    return rc, out, err

APPLY = len(sys.argv) > 1 and sys.argv[1] == "apply"
ISO = [
    ("+VLED", "B10_ARGMAX_EXT_10", 7200, -410), ("+VLED", "B06_CONV2_EXT_9", 3900, -230),
    ("+VLED", "B06_CONV2_EXT_10", 3900, -130), ("+VLED", "B07_POOL2_EXT_9", 7200, -230),
    ("+VLED", "B07_POOL2_EXT_10", 7200, -130), ("+VLED", "B11-2_BUSFAB_10", 7237, -3374),
    ("+VLED", "B09_FC2_EXT_9", 3900, -510), ("+VLED", "B09_FC2_EXT_10", 3900, -410),
    ("+VLED", "B10_ARGMAX_EXT_9", 7200, -510),
    ("GND", "B12-2_HOSTIO_52", 9126, -1274), ("GND", "B12-2_HOSTIO_51", 9226, -1274),
    ("GND", "B01_SUPERVISOR_47", 8754, -1474), ("GND", "B01_SUPERVISOR_49", 8754, -1374),
    ("GND", "B12-2_HOSTIO_54", 9126, -1174), ("GND", "B12-2_HOSTIO_50", 9126, -1374),
]

rc, out, err = run(["easyeda", "pcb", "list", "--include-bbox", "--include-pads", "--doc", PCB, "--window", WIN], timeout=600, tag="list-now")
open(os.path.join(OUTDIR, "pcb_stitch_snapshot.json"), "w", encoding="utf-8").write(out)
comps = loadj(os.path.join(OUTDIR, "pcb_stitch_snapshot.json"))["components"]
pads = []
for c in comps:
    for p in c.get("pads") or []:
        w = float(p.get("width") or 63); h = float(p.get("height") or 63)
        if min(w, h) < 5: w = h = max(w, h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w, h) / 2.0, net=p.get("net") or "", pid=p.get("primitiveId") or ""))

def nearest_pad(x, y, net, exclude_pid=None):
    best = None
    for p in pads:
        if p["net"] != net: continue
        if exclude_pid and p["pid"] == exclude_pid: continue
        d = math.hypot(p["x"] - x, p["y"] - y)
        if best is None or d < best[0]: best = (d, p)
    return best

plan = []
for net, ref, x, y in ISO:
    own = [p for p in pads if f"{p['ds']}_{p['pin']}" == ref or f"{p['ds']}.{p['pin']}" == ref.replace("_", ".")]
    # DRC ref format: B10_ARGMAX_EXT_10 -> designator B10_ARGMAX_EXT pin 10
    own = [p for p in pads if p["net"] == net and abs(p["x"] - x) < 2 and abs(p["y"] - y) < 2]
    if not own:
        log("ISO pad not found:", ref, net, x, y); continue
    op = own[0]
    nb = nearest_pad(x, y, net, exclude_pid=op["pid"])
    if nb is None:
        log("no neighbor:", ref); continue
    d, np_ = nb
    log(f" {ref} ({x},{y}) -> {np_['ds']}.{np_['pin']} ({np_['x']:.0f},{np_['y']:.0f}) d={d:.0f}mil")

    plan.append({"net": net, "ref": ref, "iso": (op["x"], op["y"]), "nbr": (np_["x"], np_["y"]), "d": d})

json.dump({"plan": plan}, open(os.path.join(OUTDIR, "stitch_plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("STITCH plan entries:", len(plan))

if APPLY:
    LAY = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
    done = 0; fails = []
    for e in plan:
        net = e["net"]; (x1, y1), (x2, y2) = e["iso"], e["nbr"]
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        # via at isolated pad (through) + redundant via at midpoint
        for (vx, vy) in [(x1, y1), (mx, my)]:
            rc, out, err = run(["easyeda", "pcb", "via", "--x", str(vx), "--y", str(vy),
                                "--hole", "12", "--diameter", "20", "--net", net,
                                "--doc", PCB, "--window", WIN], timeout=300, tag=f"stitch-via-{net}")
            pid = ((parse(out) or {}).get("result") or {}).get("primitiveId")
            if rc != 0 or not pid: fails.append((net, vx, vy)); log(" STITCHVIAFAIL", net, vx, vy)
            else: done += 1
        # short track on the net's primary layer: GND layer1, +5V layer2, +VLED layer18
        lay = {"GND": 1, "+5V": 2, "+VLED": 18}[net]
        rc, out, err = run(["easyeda", "pcb", "track", "--x1", str(x1), "--y1", str(y1),
                            "--x2", str(x2), "--y2", str(y2),
                            "--layer", str(lay), "--width", "6", "--net", net,
                            "--doc", PCB, "--window", WIN], timeout=300, tag=f"stitch-track-{net}")
        pid = ((parse(out) or {}).get("result") or {}).get("primitiveId")
        if rc != 0 or not pid: fails.append((net, "track")); log(" STITCHTRACKFAIL", net, e["ref"])
        else: done += 1
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-stitch")
    run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-stitch")
    log("STITCH-DONE placed:", done, "fails:", fails)
else:
    log("DRY (pass apply)")

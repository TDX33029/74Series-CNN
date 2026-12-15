import subprocess, os, json, time, sys

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "undo_stitch.log"), "a", encoding="utf-8")
def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True); logf.write(s + "\n"); logf.flush()
def parse(out):
    i = out.find('{')
    if i < 0: return None
    try:
        d, _ = json.JSONDecoder().raw_decode(out[i:]); return d
    except Exception: return None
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

# stitch vias were placed at: each ISO pad (15) + each midpoint (15) = 30 vias, nets GND(6 pads) +VLED(9)
ISO = [
    ("+VLED", 7200, -410), ("+VLED", 3900, -230), ("+VLED", 3900, -130), ("+VLED", 7200, -230),
    ("+VLED", 7200, -130), ("+VLED", 7237, -3374), ("+VLED", 3900, -510), ("+VLED", 3900, -410),
    ("+VLED", 7200, -510),
    ("GND", 9126, -1274), ("GND", 9226, -1274), ("GND", 8754, -1474), ("GND", 8754, -1374),
    ("GND", 9126, -1174), ("GND", 9126, -1374),
]
NBR = {
    ("+VLED", 7200, -410): (7200, -510), ("+VLED", 3900, -230): (3900, -130),
    ("+VLED", 3900, -130): (3900, -230), ("+VLED", 7200, -230): (7200, -130),
    ("+VLED", 7200, -130): (7200, -230), ("+VLED", 7237, -3374): (7337, -3374),
    ("+VLED", 3900, -510): (3900, -410), ("+VLED", 3900, -410): (3900, -510),
    ("+VLED", 7200, -510): (7200, -410),
    ("GND", 9126, -1274): (9126, -1374), ("GND", 9226, -1274): (9126, -1274),
    ("GND", 8754, -1474): (8754, -1374), ("GND", 8754, -1374): (8754, -1474),
    ("GND", 9126, -1174): (9126, -1274), ("GND", 9126, -1374): (9126, -1474),
}
pts = set()
for net, x, y in ISO:
    pts.add((net, x, y))
    nx, ny = NBR[(net, x, y)]
    pts.add((net, (x + nx) / 2, (y + ny) / 2))
log("stitch via points:", len(pts))

rc, out, err = run(["easyeda", "pcb", "via-list", "--doc", PCB, "--window", WIN], timeout=600, tag="via-list")
s = out; i = s.find('{'); d, _ = json.JSONDecoder().raw_decode(s[i:])
vr = d.get("result") or d
vias_list = (vr.get("vias") if isinstance(vr, dict) else vr) or []
log("vias total:", len(vias_list))
del_ids = []
for v in vias_list:
    key = (v.get("net") or "", float(v["x"]), float(v["y"]))
    for (n2, x2, y2) in pts:
        if key[0] == n2 and abs(key[1] - x2) < 1.0 and abs(key[2] - y2) < 1.0:
            del_ids.append(v["primitiveId"]); break
log("via-delete candidates:", len(del_ids))

def del_batch(cmd, ids):
    fails = 0
    for i in range(0, len(ids), 100):
        chunk = ids[i:i+100]
        rc, out, err = run(["easyeda", "pcb", cmd, "--ids", ",".join(chunk), "--doc", PCB, "--window", WIN], timeout=600, tag=cmd)
        dd = parse(out)
        log(f" {cmd} batch {i//100} n={len(chunk)} rc={rc} ok={(dd or {}).get('ok')}")
        if rc != 0 or (dd or {}).get("ok") is not True: fails += 1
    return fails

fails = del_batch("via-delete", del_ids)
run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-undovia")
run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-undovia")
log("UNDO-VIA done fails:", fails, "deleted:", len(del_ids))

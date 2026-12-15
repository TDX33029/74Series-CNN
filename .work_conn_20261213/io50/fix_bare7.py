import subprocess, os, json, time, math, collections, sys

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "fix_bare7.log"), "a", encoding="utf-8")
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

APPLY = len(sys.argv) > 1 and sys.argv[1] == "apply"
STALL = ["0639d2daa6", "9d125711d5", "e18c1f4984", "5fd19c6b4f", "acbdb2250d", "bb53d15405", "4abe70fc63"]

rc, out, err = run(["easyeda", "pcb", "list", "--include-bbox", "--include-pads", "--doc", PCB, "--window", WIN], timeout=600, tag="list-now")
open(os.path.join(OUTDIR, "pcb_bare7_snapshot.json"), "w", encoding="utf-8").write(out)
comps = loadj(os.path.join(OUTDIR, "pcb_bare7_snapshot.json"))["components"]
pads = []
for c in comps:
    for p in c.get("pads") or []:
        w = float(p.get("width") or 63); h = float(p.get("height") or 63)
        if min(w, h) < 5: w = h = max(w, h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w, h) / 2.0, net=p.get("net") or "", pid=p.get("primitiveId") or ""))
rc, out, err = run(["easyeda", "pcb", "track-list", "--precise", "--doc", PCB, "--window", WIN], timeout=600, tag="tracks-now")
open(os.path.join(OUTDIR, "tracks_bare7_snapshot.json"), "w", encoding="utf-8").write(out)
lines = loadj(os.path.join(OUTDIR, "tracks_bare7_snapshot.json")).get("lines") or []
byid = {t["primitiveId"]: t for t in lines}
by_prefix = {}
for t in lines: by_prefix[t["primitiveId"][:10]] = t["primitiveId"]
del_ids = []
for pre in STALL:
    pid = by_prefix.get(pre)
    if pid: del_ids.append(pid)
    else: log("STALL prefix not found:", pre)
log("delete tracks:", [(i[:10], byid[i].get("net")) for i in del_ids])

def netpath(a, b, net):
    rc, out, err = run(["easyeda", "pcb", "net-path", "--from", a, "--to", b, "--net", net,
                        "--json", "--doc", PCB, "--window", WIN], timeout=300, tag=f"np {a}->{b}")
    d = parse(out); r = (d or {}).get("result") or d or {}
    return r

byn = collections.defaultdict(list)
for p in pads: byn[p["net"]].append(p)
affected = sorted(set(byid[i].get("net") or "" for i in del_ids))
log("affected nets:", affected)
pre = {}
for net in affected:
    ends = byn.get(net, [])
    if len(ends) < 2: continue
    a = f"{ends[0]['ds']}.{ends[0]['pin']}"
    ok = True
    for tgt in ends[1:]:
        b = f"{tgt['ds']}.{tgt['pin']}"
        r = netpath(a, b, net)
        if not r.get("connected"):
            ok = False; log(f" PRE {net} {a}->{b} DISCONNECTED")
    pre[net] = ok
    log(f" PRE {net} star_all={ok} pads={len(ends)}")

json.dump({"del_tracks": del_ids, "pre_star": pre}, open(os.path.join(OUTDIR, "bare7_plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
if all(pre.values()) and APPLY:
    fails = 0
    for i in range(0, len(del_ids), 100):
        chunk = del_ids[i:i+100]
        rc, out, err = run(["easyeda", "pcb", "track-delete", "--ids", ",".join(chunk), "--doc", PCB, "--window", WIN], timeout=600, tag="track-delete")
        d = parse(out)
        log(f" batch {i//100} n={len(chunk)} rc={rc} ok={(d or {}).get('ok')}")
        if rc != 0 or (d or {}).get("ok") is not True: fails += 1
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-bare7")
    run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-bare7")
    log("BARE7-APPLIED delete_fails:", fails)
elif not all(pre.values()):
    log("BARE7 ABORT: a pre-star is not connected; refusing to delete")
else:
    log("DRY (pass apply)")

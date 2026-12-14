import subprocess, os, json, time, sys
WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "apply_pg.log"), "a", encoding="utf-8")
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
    if rc != 0:
        log(tag, "rc", rc, f"t={time.time()-t0:.0f}s", (out or "")[-400:].replace("\n", " "), (err or "")[-200:].replace("\n", " "))
    return rc, out, err
def parse(out):
    i = out.find('{')
    if i < 0: return None
    try:
        d, _ = json.JSONDecoder().raw_decode(out[i:]); return d
    except Exception: return None

files = sys.argv[1:] or ["pg_plan.json"]
plans = []
for f in files:
    plans += json.load(open(os.path.join(OUTDIR, f), encoding="utf-8"))
LAY = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
tot_s = sum(len(e["lines"]) for e in plans); tot_v = sum(len(e["vias"]) for e in plans)
log("apply_pg entries:", len(plans), "segs:", tot_s, "vias:", tot_v, "files:", files)
t0 = time.time(); done_s = 0; done_v = 0; fails = []
for e in plans:
    net = e["net"]
    for ln in e["lines"]:
        rc, out, err = run(["easyeda", "pcb", "track", "--x1", str(ln["X1"]), "--y1", str(ln["Y1"]),
                            "--x2", str(ln["X2"]), "--y2", str(ln["Y2"]),
                            "--layer", str(LAY[ln["Layer"]]), "--width", "6", "--net", net,
                            "--doc", PCB, "--window", WIN], timeout=300, tag=f"pg-track-{net}")
        pid = ((parse(out) or {}).get("result") or {}).get("primitiveId")
        if rc != 0 or not pid: fails.append({"net": net, "kind": "track", "seg": ln}); log(" TRACKFAIL", net, ln)
        else: done_s += 1
        if done_s % 200 == 0 and done_s > 0:
            run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=300, tag="save-mid")
            log(f" progress segs={done_s}/{tot_s} vias={done_v}/{tot_v} fails={len(fails)} t={time.time()-t0:.0f}s")
    for v in e["vias"]:
        rc, out, err = run(["easyeda", "pcb", "via", "--x", str(v[0]), "--y", str(v[1]),
                            "--hole", "12", "--diameter", "20", "--net", net,
                            "--doc", PCB, "--window", WIN], timeout=300, tag=f"pg-via-{net}")
        pid = ((parse(out) or {}).get("result") or {}).get("primitiveId")
        if rc != 0 or not pid: fails.append({"net": net, "kind": "via", "at": v}); log(" VIAFAIL", net, v)
        else: done_v += 1
    log(f"net {net} done segs={done_s} vias={done_v} fails={len(fails)} t={time.time()-t0:.0f}s")
run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-final")
run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-final")
json.dump({"done_segs": done_s, "done_vias": done_v, "fails": fails},
          open(os.path.join(OUTDIR, "apply_pg_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("PG-APPLY-DONE segs:", done_s, "/", tot_s, "vias:", done_v, "/", tot_v, "fails:", len(fails))

import subprocess, os, json, time, sys
WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
LOG = os.path.join(OUTDIR, "apply_residual.log")
logf = open(LOG, "a", encoding="utf-8")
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
        log(tag, "rc", rc, (out or "")[-400:].replace("\n", " "), (err or "")[-200:].replace("\n", " "))
    return rc, out, err
def parse(out):
    i = out.find('{')
    if i < 0: return None
    try:
        d, _ = json.JSONDecoder().raw_decode(out[i:]); return d
    except Exception: return None

plan = json.load(open(os.path.join(OUTDIR, "residual_plan.json"), encoding="utf-8"))
LAY = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
total_segs = sum(len(e["lines"]) for e in plan)
total_vias = sum(len(e["vias"]) for e in plan)
log("plan nets:", len(plan), "segs:", total_segs, "vias:", total_vias)

fails = []
done_segs = 0; done_vias = 0; t0 = time.time()
for ei, e in enumerate(plan):
    net = e["net"]
    for ln in e["lines"]:
        args = ["easyeda", "pcb", "track", "--x1", str(ln["X1"]), "--y1", str(ln["Y1"]),
                "--x2", str(ln["X2"]), "--y2", str(ln["Y2"]),
                "--layer", str(LAY[ln["Layer"]]), "--width", "6", "--net", net,
                "--doc", PCB, "--window", WIN]
        rc, out, err = run(args, timeout=300, tag=f"track-{net}")
        if rc != 0 or '"ok": true' not in out:
            fails.append({"net": net, "kind": "track", "seg": ln, "rc": rc})
            log(" TRACKFAIL", net, ln)
        else:
            done_segs += 1
        if done_segs % 200 == 0 and done_segs > 0:
            run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=300, tag="save-mid")
            log(f" progress segs={done_segs}/{total_segs} vias={done_vias}/{total_vias} fails={len(fails)} t={time.time()-t0:.0f}s")
    for v in e["vias"]:
        args = ["easyeda", "pcb", "via", "--x", str(v[0]), "--y", str(v[1]),
                "--hole", "12", "--diameter", "20", "--net", net,
                "--doc", PCB, "--window", WIN]
        rc, out, err = run(args, timeout=300, tag=f"via-{net}")
        if rc != 0 or '"ok": true' not in out:
            fails.append({"net": net, "kind": "via", "at": v, "rc": rc})
            log(" VIAFAIL", net, v)
        else:
            done_vias += 1
    log(f"net {net} done segs={done_segs} vias={done_vias} fails={len(fails)} t={time.time()-t0:.0f}s")

run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-final")
run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-final")
json.dump({"done_segs": done_segs, "done_vias": done_vias, "fails": fails},
          open(os.path.join(OUTDIR, "apply_residual_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("APPLY-RESIDUAL-DONE segs:", done_segs, "/", total_segs, "vias:", done_vias, "/", total_vias, "fails:", len(fails))

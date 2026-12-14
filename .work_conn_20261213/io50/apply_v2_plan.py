import subprocess, os, json, time, sys, math
WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "apply_v2_plan.log"), "a", encoding="utf-8")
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

APPLY = len(sys.argv) > 1 and sys.argv[1] == "apply"
plan = json.load(open(os.path.join(OUTDIR, "v2_route_plan.json"), encoding="utf-8"))
contract = json.load(open(os.path.join(OUTDIR, "v2_contract.json"), encoding="utf-8"))
LAY = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
tot_segs = sum(len(e["lines"]) for e in plan); tot_vias = sum(len(e["vias"]) for e in plan)
log("plan nets:", len(plan), "segs:", tot_segs, "vias:", tot_vias, "APPLY:", APPLY)
log(" deletions: segs", len(contract["del_seg_pids"]), "vias", len(contract["del_via_pids"]))
if not APPLY:
    log("DRY-RUN only")
    sys.exit(0)

t0 = time.time()
# 1) deletions in batches of 100 (comma list)
def delete_batch(cmd, ids, tag):
    fails = 0
    for i in range(0, len(ids), 100):
        chunk = ids[i:i+100]
        rc, out, err = run(["easyeda", "pcb", cmd, "--ids", ",".join(chunk), "--doc", PCB, "--window", WIN], timeout=600, tag=tag)
        d = parse(out)
        ok = (d or {}).get("ok")
        log(f" {tag} batch {i//100} n={len(chunk)} rc={rc} ok={ok} t={time.time()-t0:.0f}s")
        if rc != 0 or ok is not True: fails += 1
    return fails

fails = delete_batch("track-delete", contract["del_seg_pids"], "track-delete")
fails += delete_batch("via-delete", contract["del_via_pids"], "via-delete")
run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-del")
run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-del")
log(" deletions done, fails:", fails, "t=", round(time.time() - t0))

# 2) append new copper
done_segs = 0; done_vias = 0; afails = []
# net internal setState_Net fix set (for prefixed nets): collect created pids per prefixed net
prefixed_pids = {}
for e in plan:
    net = e["net"]
    for ln in e["lines"]:
        args = ["easyeda", "pcb", "track", "--x1", str(ln["X1"]), "--y1", str(ln["Y1"]),
                "--x2", str(ln["X2"]), "--y2", str(ln["Y2"]),
                "--layer", str(LAY[ln["Layer"]]), "--width", "6", "--net", net,
                "--doc", PCB, "--window", WIN]
        rc, out, err = run(args, timeout=300, tag=f"track-{net}")
        d = parse(out); res = (d or {}).get("result") or {}
        pid = res.get("primitiveId")
        if rc != 0 or not pid:
            afails.append({"net": net, "kind": "track", "seg": ln, "rc": rc})
            log(" TRACKFAIL", net, ln, out[-300:])
        else:
            done_segs += 1
            if net.startswith("/"):
                prefixed_pids.setdefault(net, []).append(pid)
        if done_segs % 200 == 0 and done_segs > 0:
            run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=300, tag="save-mid")
            log(f" progress segs={done_segs}/{tot_segs} vias={done_vias}/{tot_vias} fails={len(afails)} t={time.time()-t0:.0f}s")
    for v in e["vias"]:
        args = ["easyeda", "pcb", "via", "--x", str(v[0]), "--y", str(v[1]),
                "--hole", "12", "--diameter", "20", "--net", net,
                "--doc", PCB, "--window", WIN]
        rc, out, err = run(args, timeout=300, tag=f"via-{net}")
        d = parse(out); res = (d or {}).get("result") or {}
        pid = res.get("primitiveId")
        if rc != 0 or not pid:
            afails.append({"net": net, "kind": "via", "at": v, "rc": rc})
            log(" VIAFAIL", net, v, out[-300:])
        else:
            done_vias += 1
            if net.startswith("/"):
                prefixed_pids.setdefault(net, []).append(pid)
    log(f"net {net} done segs={done_segs} vias={done_vias} fails={len(afails)} t={time.time()-t0:.0f}s")

# 3) internal net binding for prefixed segments (batch via debug exec)
if prefixed_pids:
    jobs = []
    for net, pids in prefixed_pids.items():
        for pid in pids: jobs.append([pid, net])
    log(" prefixed internal fix jobs:", len(jobs))
    jsjobs = json.dumps(jobs)
    fix_code = """
const tabId = await eda.dmt_EditorControl.openDocument("d37f0e53933ec064");
await new Promise(r => setTimeout(r, 1500));
const jobs = %s;
let out = [];
for (const j of jobs) {
  try {
    const o = await eda.pcb_PrimitiveLine.get(j[0]);
    if (o) { const a = o.toAsync(); a.setState_Net(j[1]); await a.done(); out.push(j[0]+'->'+o.getState_Net()); continue; }
    const v = await eda.pcb_PrimitiveVia.get(j[0]);
    if (v) { const a2 = v.toAsync(); a2.setState_Net(j[1]); await a2.done(); out.push(j[0]+'via->'+v.getState_Net()); continue; }
    out.push(j[0]+':nf');
  } catch(e) { out.push(j[0]+':ERR '+String(e)); }
}
return out.join(' | ');
""" % jsjobs
    rc, out, err = run(["easyeda", "debug", "exec", "--code", fix_code, "--timeout", "300", "--doc", PCB, "--window", WIN], timeout=900, tag="fixnet-prefixed")
    d = parse(out); r = (d or {}).get("result") or {}
    v = r.get("value") if isinstance(r, dict) else r
    open(os.path.join(OUTDIR, "apply_v2_fixnet_raw.txt"), "w", encoding="utf-8").write(str(v))
    log(" fixnet result tail:", str(v)[-800:])

run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-final")
run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-final")
json.dump({"done_segs": done_segs, "done_vias": done_vias, "fails": afails,
           "prefixed_fix_jobs": sum(len(v) for v in prefixed_pids.values())},
          open(os.path.join(OUTDIR, "apply_v2_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("APPLY-V2-DONE segs:", done_segs, "/", tot_segs, "vias:", done_vias, "/", tot_vias, "fails:", len(afails))

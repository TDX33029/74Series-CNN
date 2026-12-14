import subprocess, os, json, time, sys, math, collections
WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "fixnet_v2_resume.log"), "a", encoding="utf-8")
def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True); logf.write(s + "\n"); logf.flush()
def run(args, timeout=600, tag=""):
    t0 = time.time()
    try:
        p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env)
        rc, out, err = p.returncode, p.stdout or "", p.stderr or ""
    except subprocess.TimeoutExpired:
        rc, out, err = -99, "", "TIMEOUT"
    log(tag, "rc", rc, f"t={time.time()-t0:.0f}s")
    if rc != 0: log(" OUTtail:", out[-500:].replace("\n", " "), err[-300:].replace("\n", " "))
    return rc, out, err
def parse(out):
    i = out.find('{')
    if i < 0: return None
    try:
        d, _ = json.JSONDecoder().raw_decode(out[i:]); return d
    except Exception: return None
def valof(d):
    r = (d or {}).get("result") or {}
    if isinstance(r, dict) and "value" in r: return r["value"]
    return r

# 1) save + reload (flush mid-saves), then fresh track/via lists
run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-resume")
run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-resume")
rc, out, err = run(["easyeda", "pcb", "track-list", "--precise", "--doc", PCB, "--window", WIN], timeout=600, tag="tracks-fresh")
open(os.path.join(OUTDIR, "tracks_v2_applied.json"), "w", encoding="utf-8").write(out)
s = out[out.find('{'):]; d, _ = json.JSONDecoder().raw_decode(s); lines = (d.get("result") or d).get("lines") or []
rc, out, err = run(["easyeda", "pcb", "via-list", "--doc", PCB, "--window", WIN], timeout=600, tag="vias-fresh")
open(os.path.join(OUTDIR, "vias_v2_applied.json"), "w", encoding="utf-8").write(out)
s = out[out.find('{'):]; d, _ = json.JSONDecoder().raw_decode(s); vias = ((d.get("result") or d).get("vias") or [])
log("fresh totals: segs", len(lines), "vias", len(vias))

plan = json.load(open(os.path.join(OUTDIR, "v2_route_plan.json"), encoding="utf-8"))
def key_seg(x1, y1, x2, y2, lay):
    a = (round(float(x1), 1), round(float(y1), 1)); b = (round(float(x2), 1), round(float(y2), 1))
    return (min(a, b), max(a, b), lay)
LAY = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
want = {}  # segkey -> net (prefixed only)
wantv = {}  # (x,y) -> net
for e in plan:
    net = e["net"]
    if not net.startswith("/"): continue
    for ln in e["lines"]:
        want[key_seg(ln["X1"], ln["Y1"], ln["X2"], ln["Y2"], LAY[ln["Layer"]])] = net
    for v in e["vias"]:
        wantv[(round(float(v[0]), 1), round(float(v[1]), 1))] = net
log("want prefixed segs:", len(want), "vias:", len(wantv))

jobs = []
found_segs = 0; wrong_net = 0
for t in lines:
    k = key_seg(t["startX"], t["startY"], t["endX"], t["endY"], t["layer"])
    if k in want:
        found_segs += 1
        if (t.get("net") or "") != want[k]:
            wrong_net += 1
            jobs.append([t["primitiveId"], want[k], "line"])
found_vias = 0
for v in vias:
    k = (round(float(v["x"]), 1), round(float(v["y"]), 1))
    if k in wantv:
        found_vias += 1
        if (v.get("net") or "") != wantv[k]:
            jobs.append([v["primitiveId"], wantv[k], "via"])
log(f"matched segs {found_segs}/{len(want)} vias {found_vias}/{len(wantv)} wrong-net segs {wrong_net} jobs {len(jobs)}")
json.dump({"matched_segs": found_segs, "matched_vias": found_vias, "jobs": jobs[:20]},
          open(os.path.join(OUTDIR, "fixnet_v2_match.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if not jobs:
    log("NO internal-net fix needed (all matched segments already carry correct internal net)")
else:
    # batch in chunks of 120
    total_ok = 0
    for ci in range(0, len(jobs), 120):
        chunk = jobs[ci:ci+120]
        jsjobs = json.dumps(chunk)
        fix_code = """
const tabId = await eda.dmt_EditorControl.openDocument("d37f0e53933ec064");
await new Promise(r => setTimeout(r, 1500));
const jobs = %s;
let okN = 0, nfN = 0, errN = 0; let errs = [];
for (const j of jobs) {
  try {
    let o = null;
    if (j[2] === 'via') { o = await eda.pcb_PrimitiveVia.get(j[0]); }
    else { o = await eda.pcb_PrimitiveLine.get(j[0]); }
    if (!o) { nfN++; continue; }
    const a = o.toAsync(); a.setState_Net(j[1]); await a.done();
    const now = o.getState_Net ? o.getState_Net() : '?';
    if (now === j[1]) okN++; else { errN++; errs.push(j[0]+' now='+now); }
  } catch(e) { errN++; errs.push(j[0]+':'+String(e)); }
}
return {ok: okN, nf: nfN, err: errN, errs: errs.slice(0,10)};
""" % jsjobs
        rc, out, err = run(["easyeda", "debug", "exec", "--code", fix_code, "--timeout", "300", "--doc", PCB, "--window", WIN], timeout=900, tag=f"fixnet-chunk{ci//120}")
        v = valof(parse(out))
        log(f" chunk {ci//120}: {v}")
        if isinstance(v, dict): total_ok += v.get("ok") or 0
    log("fixnet total ok:", total_ok, "/", len(jobs))

run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-fixnet")
run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-fixnet")
log("FIXNET-RESUME-DONE")

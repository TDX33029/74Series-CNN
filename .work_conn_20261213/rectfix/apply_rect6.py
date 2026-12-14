import subprocess, os, json, time, sys
WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
PROJ = "5218875c427a46369f7d4bcb0aa34f82"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
LOG = r".work_conn_20261213/plan/bak_new64_20261214/apply_rect6.log"
logf = open(LOG, "a", encoding="utf-8")
def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True); logf.write(s + "\n"); logf.flush()
def run(args, timeout=1800, tag=""):
    t0 = time.time()
    try:
        p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env)
        rc, out, err = p.returncode, p.stdout or "", p.stderr or ""
    except subprocess.TimeoutExpired:
        rc, out, err = -99, "", "TIMEOUT"
    log(tag, "rc", rc, f"t={time.time()-t0:.0f}s")
    if rc != 0: log(" OUTtail:", (out or "")[-900:].replace("\n", " "), err[-300:].replace("\n", " "))
    return rc, out, err
def parse(out):
    i = out.find('{')
    if i < 0: return None
    try:
        d, _ = json.JSONDecoder().raw_decode(out[i:]); return d
    except Exception: return None

plan = json.load(open(r".work_conn_20261213/plan/bak_new64_20261214/append_plan_rect6.json", encoding="utf-8"))
targets = [e["net"] for e in plan]
log("targets:", targets, "segs:", sum(len(e['lines']) for e in plan), "vias:", sum(len(e['vias']) for e in plan))

fn = r".work_conn_20261213/plan/bak_new64_20261214/rect6_chunk.json"
json.dump(plan, open(fn, "w", encoding="utf-8"))
common = ["easyeda", "pcb", "plan-apply", "--plan", fn, "--project-uuid", PROJ,
          "--layer-map", "0=1,1=2,2=15,3=16,4=17,5=18", "--passes", "1", "--doc", PCB, "--window", WIN]

# 1) dry-run first (read-only compare)
rc, out, err = run(common + ["--dry-run"], timeout=600, tag="dryrun")
open(r".work_conn_20261213/plan/bak_new64_20261214/rect6_dryrun_raw.txt", "w", encoding="utf-8").write(out + "\nSTDERR\n" + err)
d = parse(out)
log("dryrun parsed ok:", bool(d), "keys:", list(d.keys())[:10] if isinstance(d, dict) else type(d))
if isinstance(d, dict):
    log("dryrun ok field:", d.get('ok'), "result0:", str(d.get('result'))[:500])

# 2) real apply (one chunk of 6 nets; plan-apply itself replaces these nets' copper and proves others identical)
rc, out, err = run(common, timeout=1800, tag="apply6")
open(r".work_conn_20261213/plan/bak_new64_20261214/rect6_apply_raw.txt", "w", encoding="utf-8").write(out + "\nSTDERR\n" + err)
d = parse(out)
ok = (rc == 0 and '"ok": true' in out)
log("apply6 ok:", ok)
if isinstance(d, dict):
    log("apply ok field:", d.get('ok'), "result0:", str(d.get('result'))[:800])
if not ok:
    # per-net fallback: replace one net at a time
    log("whole-chunk failed, falling back to per-net")
    for e in plan:
        fn1 = r".work_conn_20261213/plan/bak_new64_20261214/rect6_single_%s.json" % e["net"]
        json.dump([e], open(fn1, "w", encoding="utf-8"))
        args = ["easyeda", "pcb", "plan-apply", "--plan", fn1, "--project-uuid", PROJ,
                "--layer-map", "0=1,1=2,2=15,3=16,4=17,5=18", "--passes", "1", "--doc", PCB, "--window", WIN]
        rc1, out1, err1 = run(args, timeout=900, tag="single-" + e["net"])
        log(" single", e["net"], "ok=", rc1 == 0 and '"ok": true' in out1)
        run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=300, tag="save-single")

run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-after-apply")
run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-after-apply")

# 3) board counts: tracks by net + widths; target nets must match new plan counts
rc, out, err = run(["easyeda", "pcb", "track-list", "--doc", PCB, "--window", WIN], timeout=600, tag="track-list")
d = parse(out)
res = (d or {}).get("result") or d
lines = (res or {}).get("lines") or []
import collections
by = collections.Counter(x.get("net") for x in lines)
widths = collections.Counter(x.get("lineWidth") for x in lines)
log("board total lines:", (res or {}).get("count"), "parsed:", len(lines), "widths:", dict(widths))
expect = {e["net"]: len(e["lines"]) for e in plan}
for n in targets:
    log(" net", n, "board:", by.get(n), "plan:", expect[n], "MATCH" if by.get(n) == expect[n] else "DIFF")
json.dump({"total": (res or {}).get("count"), "parsed": len(lines), "targets": {n: by.get(n) for n in targets},
           "expect": expect, "widths": dict(widths)},
          open(r".work_conn_20261213/plan/bak_new64_20261214/rect6_counts.json", "w", encoding="utf-8"))

# 4) resize any non 20/12 vias (new 22 vias come in at default size)
rc, out, err = run(["easyeda", "pcb", "via-list", "--doc", PCB, "--window", WIN], timeout=600, tag="via-list")
d = parse(out)
r = (d or {}).get("result") or d
vias = (r.get("vias") if isinstance(r, dict) else r) or []
todo = [v for v in vias if v.get("diameter") != 20 or v.get("holeDiameter") != 12]
log("vias total:", len(vias), "todo-resize:", len(todo))
vf = []
for v in todo:
    vid = v.get("primitiveId") or v.get("id")
    rc2, out2, err2 = run(["easyeda", "pcb", "via-modify", "--id", vid, "--hole", "12", "--diameter", "20",
                          "--doc", PCB, "--window", WIN], timeout=300, tag="via-mod")
    if rc2 != 0 or '"ok": true' not in out2: vf.append(vid)
log("VIA-DONE fails:", len(vf), vf[:10])

run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-final")
run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-final")
log("RECT6-APPLY-DONE")

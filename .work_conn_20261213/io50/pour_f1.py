import subprocess, os, json, time, sys

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "pour_f1.log"), "a", encoding="utf-8")
def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True); logf.write(s + "\n"); logf.flush()
def parse(out):
    i = out.find('{')
    if i < 0: return None
    try:
        d, _ = json.JSONDecoder().raw_decode(out[i:]); return d
    except Exception: return None
def run(args, timeout=900, tag=""):
    t0 = time.time()
    try:
        p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env)
        rc, out, err = p.returncode, p.stdout or "", p.stderr or ""
    except subprocess.TimeoutExpired:
        rc, out, err = -99, "", "TIMEOUT"
    log(tag, "rc", rc, f"t={time.time()-t0:.0f}s")
    if rc != 0: log(" OUTtail:", out[-800:].replace("\n", " "), err[-300:].replace("\n", " "))
    return rc, out, err

APPLY = len(sys.argv) > 1 and sys.argv[1] == "apply"
# board outline in mil (from prior dumps): x 0..12598.4252, y -3937.0079..0 ; inset 10mil
PTS = "[[10,-10],[12588,-10],[12588,-3927],[10,-3927]]"
LAYERS = [(1, "GND"), (2, "+5V"), (15, "GND"), (16, "+5V"), (17, "GND"), (18, "+VLED")]

rc, out, err = run(["easyeda", "pcb", "pour-list", "--doc", PCB, "--window", WIN], timeout=300, tag="pour-list-pre")
log("pre pours:", (parse(out) or {}).get("result"))

if APPLY:
    for lay, net in LAYERS:
        rc, out, err = run(["easyeda", "pcb", "pour", "--points", PTS, "--net", net, "--layer", str(lay),
                            "--fill", "solid", "--doc", PCB, "--window", WIN], timeout=900, tag=f"pour L{lay} {net}")
        d = parse(out); r = (d or {}).get("result") or d or {}
        log(f" L{lay} {net}: ok={(d or {}).get('ok')} verified={r.get('verified')} poured={r.get('poured')} id={r.get('primitiveId')}")
        if rc != 0: log("  POUR-FAIL"); sys.exit(3)
        run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag=f"save-L{lay}")
    run(["easyeda", "pcb", "pour-rebuild", "--doc", PCB, "--window", WIN], timeout=2400, tag="pour-rebuild")
    rc, out, err = run(["easyeda", "pcb", "pour-list", "--doc", PCB, "--window", WIN], timeout=300, tag="pour-list-post")
    log("post pours:", json.dumps((parse(out) or {}).get("result"), ensure_ascii=False)[:2000])
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-pour")
    run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-pour")
    log("POUR-APPLIED-DONE")
else:
    log("DRY (pass apply)")

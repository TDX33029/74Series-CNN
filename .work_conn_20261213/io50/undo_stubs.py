import subprocess, os, json, time

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "undo_stubs.log"), "a", encoding="utf-8")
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

BAD = ['ef88dbeccd513595', 'd93c9729d185df68', 'db7a0368b1743393', '170ab1f15e4ee638',
       '97bfdc1d66e0e83d', '761975010d8cf61a', 'd1da5df99608dde4', '7e6f7dcb74f908c3']
rc, out, err = run(["easyeda", "pcb", "track-delete", "--ids", ",".join(BAD), "--doc", PCB, "--window", WIN], timeout=600, tag="track-delete-stubs")
d = parse(out)
log("delete ok:", (d or {}).get("ok"), "rc:", rc)
run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-undostub")
run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-undostub")
log("UNDO-STUB done")

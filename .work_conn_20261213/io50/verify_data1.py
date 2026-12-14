import subprocess, os, json, time, itertools, collections

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "verify_data1.log"), "w", encoding="utf-8")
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
    if rc != 0: log(" OUTtail:", out[-600:].replace("\n", " "), err[-300:].replace("\n", " "))
    return rc, out, err

PADS = ["B03-1_MEMORY.46", "B03-5_MEMORY.34", "B03-8_MEMORY.37", "B04R_CONV1-2.47",
        "B04R_CONV1-3.38", "B08_FC1_EXT.34", "B09_FC2_EXT.45", "B10_ARGMAX_EXT.30"]
res = {}
for a, b in itertools.combinations(PADS, 2):
    rc, out, err = run(["easyeda", "pcb", "net-path", "--from", a, "--to", b, "--net", "DATA1",
                        "--json", "--doc", PCB, "--window", WIN], timeout=300, tag=f"np {a}->{b}")
    d = parse(out); r = (d or {}).get("result") or d or {}
    res[f"{a}->{b}"] = {"connected": bool(r.get("connected")), "prims": r.get("primitiveCount"), "vias": r.get("viaCount"), "len": r.get("lengthMil")}
ok = sum(1 for v in res.values() if v["connected"])
log(f"NETPATH {ok}/28 connected")
for k, v in res.items():
    if not v["connected"]: log(" DISCONNECTED:", k, v)
json.dump(res, open(os.path.join(OUTDIR, "data1_netpath_after.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

rc, out, err = run(["easyeda", "pcb", "drc", "--json", "--doc", PCB, "--window", WIN], timeout=900, tag="drc")
open(os.path.join(OUTDIR, "drc_data1_after.json"), "w", encoding="utf-8").write(out)
d = parse(out); r = (d or {}).get("result") or d or {}
viol = r.get("violations") or {}
log("DRC keys:", list(viol.keys()) if isinstance(viol, dict) else type(viol))
def count_of(cat):
    v = viol.get(cat) if isinstance(viol, dict) else None
    if isinstance(v, list): return len(v), v
    if isinstance(v, dict): return v.get("count", len(v)), v
    return 0, []
for cat in ("Clearance Error", "Connection Error", "No Connection", "Netlist Error"):
    c, v = count_of(cat)
    log(f"DRC {cat}: {c}")
    if cat == "Connection Error" and isinstance(v, list):
        nets = collections.Counter()
        d1 = []
        for item in v:
            s = json.dumps(item, ensure_ascii=False)
            for net in ("GND", "+5V", "+VLED", "DATA1"):
                if net in s: nets[net] += 1
            if "DATA1" in s: d1.append(item)
        log(" Connection nets:", dict(nets))
        for item in d1: log("  DATA1-ROW:", json.dumps(item, ensure_ascii=False)[:800])
    if cat == "Clearance Error" and isinstance(v, list):
        for item in v[:10]: log("  CLR:", json.dumps(item, ensure_ascii=False)[:500])
log("VERIFY-DONE netpath_ok=", ok)

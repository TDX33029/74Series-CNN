import subprocess, os, json, time, sys
WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "sync_v2_pcb.log"), "a", encoding="utf-8")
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
    if rc != 0: log(" OUTtail:", out[-800:].replace("\n", " "), err[-300:].replace("\n", " "))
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

# expected pad nets per designator, keyed by pin number (verified sch netlist)
PRE = "/B12_S10_TOP_IO/"
EXP = {
    "IO_A_ADDR": {i + 1: f"{PRE}H_A{i}" for i in range(16)},
    "IOB": {i + 1: f"{PRE}H_D{i}" for i in range(8)},
    "IOC": {1: f"{PRE}H_LOAD_NOE", 2: f"{PRE}H_LOAD_NWE", 3: "LOAD_EN", 4: f"{PRE}CLK_SEL"},
    "IOD": {i + 1: f"{PRE}H_MEM_SEL{i}" for i in range(5)},
    "IOE": {1: f"{PRE}RESET_RAW", 2: "RESET_N", 3: "", 4: ""},
    "IOF": {1: f"{PRE}START_RAW", 2: "", 3: "", 4: ""},
    "IOG": {1: "BUSY", 2: "DONE", 3: "RESULT_VALID", 4: "IMAGE_READY", 5: "MODEL_READY"},
    "IOH": {1: "RESULT0", 2: "RESULT1", 3: "RESULT2", 4: "RESULT3"},
    "IOI": {1: "ERROR", 2: "ERROR_CODE0", 3: "ERROR_CODE1", 4: "ERROR_CODE2", 5: "ERROR_CODE3"},
    "IOJ": {1: "IMAGE_DONE_N", 2: "MODEL_DONE_N", 3: "", 4: ""},
    "IOK": {1: f"{PRE}OSC_OUT", 2: f"{PRE}EXT_CLK_IN", 3: "", 4: ""},
}

APPLY = len(sys.argv) > 1 and sys.argv[1] == "apply"

read_code = """
const tabId = await eda.dmt_EditorControl.openDocument("d37f0e53933ec064");
await new Promise(r => setTimeout(r, 1500));
const newcomps = await eda.pcb_PrimitiveComponent.getAll();
const want = %s;
let out = [];
for (const c of newcomps) {
  if (!want.includes(String(c.designator))) continue;
  const pads = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId);
  out.push({des: String(c.designator), pid: c.primitiveId, layer: c.layer, rot: c.rotation,
    pads: (pads||[]).map(p => ({id: p.primitiveId, num: String(p.padNumber), net: p.net===undefined?null:String(p.net), x: p.x, y: p.y}))});
}
return out;
""" % json.dumps(list(EXP.keys()))

rc, out, err = run(["easyeda", "debug", "exec", "--code", read_code, "--timeout", "180", "--doc", PCB, "--window", WIN], timeout=600, tag="read-pcb-pads")
comps = valof(parse(out)) or []
log("comps read:", len(comps))

jobs = []  # [padId, des, pin, oldnet, newnet]
for c in comps:
    des = c["des"]; exp = EXP.get(des, {})
    for p in c.get("pads") or []:
        pin = int(p["num"]); want = exp.get(pin, None)
        if want is None: continue
        if (p.get("net") or "") != want:
            jobs.append([p["id"], des, pin, p.get("net") or "", want])
log("jobs:", len(jobs))
for j in jobs: log(" ", j)
json.dump({"jobs": jobs, "comps": comps}, open(os.path.join(OUTDIR, "sync_v2_pcb_jobs.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if not APPLY:
    log("DRY-RUN only (pass 'apply' to write)")
    sys.exit(0)

if jobs:
    jsjobs = json.dumps(jobs)
    fix_code = """
const tabId = await eda.dmt_EditorControl.openDocument("d37f0e53933ec064");
await new Promise(r => setTimeout(r, 1500));
const jobs = %s;
let out = [];
for (const j of jobs) {
  try {
    await eda.pcb_PrimitivePad.modify(j[0], {net: j[4]});
    const p2 = await eda.pcb_PrimitivePad.get(j[0]);
    out.push(j[0]+' '+j[1]+'.'+j[2]+' '+(j[3]||'(empty)')+'->'+j[4]+' now='+(p2?String(p2.net):'null'));
  } catch(e) { out.push(j[0]+':ERR '+String(e)); }
}
return out.join(' | ');
""" % jsjobs
    rc, out, err = run(["easyeda", "debug", "exec", "--code", fix_code, "--timeout", "300", "--doc", PCB, "--window", WIN], timeout=900, tag="apply-padnets")
    v = valof(parse(out))
    log("apply result:", str(v)[:2500])
    open(os.path.join(OUTDIR, "sync_v2_pcb_apply_raw.txt"), "w", encoding="utf-8").write(str(v))

run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-padsync")
run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-padsync")

# verify fresh
rc, out, err = run(["easyeda", "debug", "exec", "--code", read_code, "--timeout", "180", "--doc", PCB, "--window", WIN], timeout=600, tag="verify-pads")
comps2 = valof(parse(out)) or []
mism = []
for c in comps2:
    des = c["des"]; exp = EXP.get(des, {})
    for p in c.get("pads") or []:
        pin = int(p["num"]); want = exp.get(pin, None)
        if want is not None and (p.get("net") or "") != want:
            mism.append((des, pin, want, p.get("net")))
log("VERIFY mismatches:", mism)
json.dump({"mismatches": mism, "comps": comps2}, open(os.path.join(OUTDIR, "sync_v2_pcb_verify.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("SYNC-PCB-DONE jobs:", len(jobs), "mismatches:", len(mism))

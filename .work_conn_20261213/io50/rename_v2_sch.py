import subprocess, os, json, time, sys
WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "rename_v2_sch.log"), "a", encoding="utf-8")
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
    log(tag, "rc", rc, f"t={time.time()-t0:.0f}s")
    if rc != 0: log(" OUTtail:", out[-700:].replace("\n", " "), err[-300:].replace("\n", " "))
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

# v2 mapping: letter -> {old_net: new_net}   (only prefixed ones; pin order unchanged)
PRE = "/B12_S10_TOP_IO/"
RENAME = {
    "A": {f"H_A{i}": f"{PRE}H_A{i}" for i in range(16)},
    "B": {f"H_D{i}": f"{PRE}H_D{i}" for i in range(8)},
    "C": {"H_LOAD_NOE": f"{PRE}H_LOAD_NOE", "H_LOAD_NWE": f"{PRE}H_LOAD_NWE", "CLK_SEL": f"{PRE}CLK_SEL"},
    "D": {f"H_MEM_SEL{i}": f"{PRE}H_MEM_SEL{i}" for i in range(5)},
    "E": {"RESET_RAW": f"{PRE}RESET_RAW"},
    "F": {"START_RAW": f"{PRE}START_RAW"},
    "K": {"OSC_OUT": f"{PRE}OSC_OUT", "EXT_CLK_IN": f"{PRE}EXT_CLK_IN"},
}
PAGES = {
    "A": "ac7e99d7971896f6", "B": "0a5e3d75f685d656", "C": "eb37ba20e9688c15",
    "D": "53bac9045ddc54d8", "E": "f6abfab7a9c51ee8", "F": "4b4c48f26c2e1c67",
    "G": "5a66091c35096e24", "H": "7284e75882d0fde7", "I": "6d8b6ad96a30decb",
    "J": "01dbcd870bdc724b", "K": "fe0c01aa32ec15ab",
}
only = sys.argv[1].split(",") if len(sys.argv) > 1 else None

def exec_code(code, page, tag, timeout=600):
    rc, out, err = run(["easyeda", "debug", "exec", "--code", code, "--timeout", "180",
                        "--doc", page, "--window", WIN], timeout=timeout, tag=tag)
    return rc, parse(out)

summary = {}
for letter, page in PAGES.items():
    if only and letter not in only: continue
    mp = RENAME.get(letter, {})
    # 1) read wires fresh
    read_code = f"""
const tabId = await eda.dmt_EditorControl.openDocument("{page}");
await new Promise(r => setTimeout(r, 1200));
const wires = (await eda.sch_PrimitiveWire.getAll()||[]).map(w => ({{id: w.primitiveId, net: w.net===undefined?null:String(w.net), line: w.line}}));
return {{wires}};
"""
    rc, d = exec_code(read_code, page, f"read-{letter}")
    wires = (valof(d) or {}).get("wires") or []
    log(f" {letter} wires={len(wires)}")
    jobs = []
    for w in wires:
        net = w.get("net") or ""
        if net in mp:
            jobs.append([w["id"], net, mp[net]])
        elif net.startswith(PRE):
            jobs.append([w["id"], net, "ALREADY"])
    log(f" {letter} jobs={len(jobs)}", jobs[:5])
    if not jobs:
        summary[letter] = {"renamed": 0, "note": "no jobs"}
        continue
    realjobs = [j for j in jobs if j[2] != "ALREADY"]
    # 2) batch rename in-page (await done each)
    if realjobs:
        jsjobs = json.dumps(realjobs)
        fix_code = f"""
const tabId = await eda.dmt_EditorControl.openDocument("{page}");
await new Promise(r => setTimeout(r, 1200));
const jobs = {jsjobs};
let out = [];
for (const j of jobs) {{
  try {{
    const w = await eda.sch_PrimitiveWire.get(j[0]);
    if (!w) {{ out.push(j[0]+':null'); continue; }}
    const aw = w.toAsync();
    aw.setState_Net(j[2]);
    await aw.done();
    out.push(j[0]+' '+j[1]+'->'+j[2]+' now='+(w.getState_Net?w.getState_Net():'?'));
  }} catch(e) {{ out.push(j[0]+':ERR '+String(e)); }}
}}
return out.join(' | ');
"""
        rc2, d2 = exec_code(fix_code, page, f"rename-{letter}", timeout=900)
        v = valof(d2)
        log(f" {letter} rename result:", str(v)[:1500])
    # 3) also rename net labels? labels hold Name attr bound to wire; check via read again + attr scan
    # 4) save page via CLI
    run(["easyeda", "sch", "save", "--doc", page, "--window", WIN], timeout=300, tag=f"sch-save-{letter}")
    # 5) verify wires fresh
    rc3, d3 = exec_code(read_code, page, f"verify-{letter}")
    wires3 = (valof(d3) or {}).get("wires") or []
    nets3 = sorted(str(w.get("net")) for w in wires3)
    log(f" {letter} verify nets:", nets3)
    bad = [j for j in realjobs if j[2] not in nets3]
    expected_left = [n for n in nets3 if any(n == old for old in mp)]
    summary[letter] = {"renamed": len(realjobs), "bad": bad, "old_left": expected_left, "nets3": nets3}
    json.dump(summary, open(os.path.join(OUTDIR, "rename_v2_sch_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

log("RENAME-SCH-DONE", {k: (v.get("renamed"), v.get("bad"), v.get("old_left")) for k, v in summary.items()})

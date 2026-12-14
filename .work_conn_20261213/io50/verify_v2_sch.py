import subprocess, os, json, time
WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "verify_v2_sch.log"), "a", encoding="utf-8")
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

plan = json.load(open(os.path.join(OUTDIR, "io_plan.json"), encoding="utf-8"))
PRE = "/B12_S10_TOP_IO/"
def expected_nets(g):
    out = []
    for n in g["nets"]:
        if n.startswith("H_") or n in ("CLK_SEL", "RESET_RAW", "START_RAW", "OSC_OUT", "EXT_CLK_IN"):
            out.append(PRE + n)
        else:
            out.append(n)
    return out

PAGES = {
    "A": "ac7e99d7971896f6", "B": "0a5e3d75f685d656", "C": "eb37ba20e9688c15",
    "D": "53bac9045ddc54d8", "E": "f6abfab7a9c51ee8", "F": "4b4c48f26c2e1c67",
    "G": "5a66091c35096e24", "H": "7284e75882d0fde7", "I": "6d8b6ad96a30decb",
    "J": "01dbcd870bdc724b", "K": "fe0c01aa32ec15ab",
}
DES = {"A": "IO_A_ADDR", "B": "IOB", "C": "IOC", "D": "IOD", "E": "IOE", "F": "IOF", "G": "IOG", "H": "IOH", "I": "IOI", "J": "IOJ", "K": "IOK"}

# 1) attr check on A page: any Name attrs still old?
code = """
const tabId = await eda.dmt_EditorControl.openDocument("ac7e99d7971896f6");
await new Promise(r => setTimeout(r, 1200));
const attrs = (await eda.sch_PrimitiveAttribute.getAll()||[]).filter(a => String(a.key)==="Name").map(a => ({id:a.primitiveId, val: a.value===undefined?a.val:a.value, parent:a.parentPrimitiveId}));
return {attrs};
"""
rc, out, err = run(["easyeda", "debug", "exec", "--code", code, "--timeout", "180", "--doc", PAGES["A"], "--window", WIN], timeout=600, tag="attr-A")
attrs = (valof(parse(out)) or {}).get("attrs") or []
vals = sorted(str(a.get("val")) for a in attrs)
log(" A Name attrs:", vals)

# 2) netlist verify all pages
summary = {}
for g in plan["groups"]:
    letter = g["letter"]; page = PAGES[letter]; des = DES[letter]
    exp = expected_nets(g)
    rc, out, err = run(["easyeda", "sch", "netlist", "--doc", page, "--window", WIN], timeout=600, tag=f"netlist-{letter}")
    d = parse(out)
    arts = (d or {}).get("artifacts") or []
    verified = {}
    if arts and arts[0].get("path"):
        t = open(arts[0]["path"], encoding="utf-8", errors="replace").read()
        j = t.find('{'); dd, _ = json.JSONDecoder().raw_decode(t[j:])
        for cid, c in (dd.get("components") or {}).items():
            ds2 = (c.get("props") or {}).get("Designator") or cid
            if ds2 == des:
                for pn, info in (c.get("pinInfoMap") or {}).items():
                    verified[str(pn)] = (info.get("net") if isinstance(info, dict) else info) or ""
                break
    mism = []
    for idx, net in enumerate(exp):
        got = verified.get(str(idx + 1), "<missing>")
        if got != net: mism.append((idx + 1, net, got))
    summary[letter] = {"des": des, "expected": exp, "verified": verified, "mismatch": mism}
    log(f" {letter} pins-verified={len(verified)} mismatch={mism}")
    json.dump(summary, open(os.path.join(OUTDIR, "verify_v2_sch_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("VERIFY-SCH-DONE mismatches:", {k: v["mismatch"] for k, v in summary.items() if v["mismatch"]})

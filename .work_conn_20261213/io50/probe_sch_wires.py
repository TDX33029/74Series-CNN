import subprocess, os, json, time
WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
PAGES = {
    "A": "ac7e99d7971896f6", "B": "0a5e3d75f685d656", "C": "eb37ba20e9688c15",
    "D": "53bac9045ddc54d8", "E": "f6abfab7a9c51ee8", "F": "4b4c48f26c2e1c67",
    "G": "5a66091c35096e24", "H": "7284e75882d0fde7", "I": "6d8b6ad96a30decb",
    "J": "01dbcd870bdc724b", "K": "fe0c01aa32ec15ab",
}
def run(args, timeout=300, tag=""):
    t0 = time.time()
    try:
        p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env)
        rc, out, err = p.returncode, p.stdout or "", p.stderr or ""
    except subprocess.TimeoutExpired:
        rc, out, err = -99, "", "TIMEOUT"
    print(tag, "rc", rc, f"t={time.time()-t0:.0f}s", flush=True)
    if rc != 0: print(" OUTtail:", out[-800:].replace("\n", " "), err[-400:].replace("\n", " "), flush=True)
    return rc, out, err
def parse(out):
    i = out.find('{')
    if i < 0: return None
    try:
        d, _ = json.JSONDecoder().raw_decode(out[i:]); return d
    except Exception: return None

code = """
const tabId = await eda.dmt_EditorControl.openDocument("__PAGE__");
await new Promise(r => setTimeout(r, 1200));
const comps = await eda.sch_PrimitiveComponent.getAll();
const c0 = (comps||[])[0] || null;
let pins = [];
if (c0) {
  const pp = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c0.primitiveId);
  pins = (pp||[]).map(p => ({n: String(p.pinNumber!==undefined?p.pinNumber:(p.number!==undefined?p.number:"")), net: p.net===undefined?null:String(p.net), x:p.x, y:p.y}));
}
const wires = (await eda.sch_PrimitiveWire.getAll()||[]).map(w => ({id: w.primitiveId, net: w.net===undefined?null:String(w.net), line: w.line}));
const attrs = (await eda.sch_PrimitiveAttribute.getAll()||[]).map(a => ({id: a.primitiveId, key: a.key, val: a.value===undefined?a.val:a.value, parent: a.parentPrimitiveId}));
return {des: c0?String(c0.designator):"", pins, wires, attrs};
"""
result = {}
for letter, page in PAGES.items():
    rc, out, err = run(["easyeda", "debug", "exec", "--code", code.replace("__PAGE__", page),
                        "--timeout", "120", "--doc", page, "--window", WIN], timeout=360, tag=f"probe-{letter}")
    d = parse(out)
    res = (d or {}).get("result") or {}
    result[letter] = {"page": page, "des": res.get("des"), "pins": res.get("pins"), "wires": res.get("wires"), "attrs": res.get("attrs"), "rc": rc, "raw": (d or {})}
    pins = res.get("pins") or []
    wires = res.get("wires") or []
    print(f"  {letter} des={res.get('des')} pins={len(pins)} wires={len(wires)} attrs={len(res.get('attrs') or [])}", flush=True)
    for p in pins[:4]: print("   pin", p, flush=True)
    for w in wires[:4]: print("   wire", str(w)[:300], flush=True)
    json.dump(result[letter], open(os.path.join(OUTDIR, f"sch_probe_{letter}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(result, open(os.path.join(OUTDIR, "sch_probe_all.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("PROBE-DONE")

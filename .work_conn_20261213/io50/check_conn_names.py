import subprocess, os, json, time, zipfile, collections

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "check_conn_names.log"), "a", encoding="utf-8")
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
    return rc, out, err

def epru_heads(path):
    z = zipfile.ZipFile(path)
    name = [n for n in z.namelist() if n.endswith(".epru")][0]
    raw = z.read(name).decode("utf-8", errors="replace")
    heads = []
    for line in raw.split("\n"):
        if "DOCHEAD" not in line: continue
        try:
            d = json.loads(line.split("||", 1)[1].rstrip("|").strip())
        except Exception:
            continue
        heads.append(d)
    return heads, raw

heads, raw = epru_heads("74CNN-BRD-CONN_before_pour_20261215.epro2")
sch_pages = [d for d in heads if d.get("docType") == "SCH_PAGE"]
log("SCH_PAGE docs in epru:", len(sch_pages))
page_uuids = [d["uuid"] for d in sch_pages]
log("page uuids:", page_uuids[:5], "...")

# BOARD doc: schematic->pages mapping + page names live in BOARD record?
for line in raw.split("\n"):
    if '"docType":"BOARD"' in line or '"docType":"SCH"' in line:
        try:
            d = json.loads(line.split("||", 1)[1].rstrip("|").strip())
            log("DOC:", json.dumps(d, ensure_ascii=False)[:1200])
        except Exception as e:
            log("DOC parse err", e)

# Live pages list
rc, out, err = run(["easyeda", "sch", "pages", "--window", WIN], timeout=300, tag="sch pages")
d = parse(out); r = (d or {}).get("result") or d or {}
pages = r.get("pages") or []
log("live pages:", len(pages))
live = {p["uuid"]: p["name"] for p in pages}
for u, n in live.items():
    if not n or n.startswith("P") and n[1:].isdigit():
        log(" UNNAMED?", u, repr(n))

# per-page connector designators via sch list (doc switch per page is heavy; use --all-pages shallow? instead export netlist per page)
# Use sch list with --doc per page for pages that have 64p/60p connectors
results = {}
for p in pages:
    pu, pn = p["uuid"], p["name"]
    rc, out, err = run(["easyeda", "sch", "list", "--doc", pu, "--window", WIN], timeout=600, tag=f"sch list {pn}")
    dd = parse(out); rr = (dd or {}).get("result") or dd or {}
    comps = rr.get("components") or rr.get("parts") or rr if isinstance(rr, list) else []
    if not isinstance(comps, list):
        log(f" page {pn} ({pu}): list parse keys={list(rr.keys())[:8] if isinstance(rr,dict) else type(rr)}")
        comps = []
    des = []
    for c in comps:
        des.append(str(c.get("designator") or c.get("name") or ""))
    results[pn] = {"uuid": pu, "count": len(comps), "designators": des}
    weird = [x for x in des if x and not any(x.find(k) >= 0 for k in ("B0", "B1", "IO", "POWER", "C", "J", "U", "R", "Q"))]
    log(f" page {pn:22s} comps={len(comps):4d} sample={des[:8]}")

json.dump({"live_pages": live, "results": results}, open(os.path.join(OUTDIR, "conn_names_check.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("CHECK-DONE")

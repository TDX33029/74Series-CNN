import subprocess, os, json, time, collections

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "check_conn2.log"), "a", encoding="utf-8")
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

rc, out, err = run(["easyeda", "sch", "pages", "--window", WIN], timeout=300, tag="pages")
r = (parse(out) or {}).get("result") or {}
pages = r.get("pages") or []
log("pages:", len(pages))

report = []
for p in pages:
    pu, pn = p["uuid"], p["name"]
    rc, out, err = run(["easyeda", "sch", "list", "--doc", pu, "--window", WIN], timeout=600, tag=f"list {pn}")
    dd = parse(out); rr = (dd or {}).get("result") or dd or {}
    comps = rr.get("components") or []
    conns = []
    for c in comps:
        if c.get("componentType") != "part": continue
        nm = ((c.get("component") or {}).get("name") or "")
        des = c.get("designator") or ""
        fp = ((c.get("footprint") or {}).get("name") or "")
        conns.append((des, nm, fp))
    # header page name
    hdr = ""
    for c in comps:
        if c.get("componentType") == "sheet":
            hdr = (c.get("otherProperty") or {}).get("@Page Name") or ""
            break
    report.append({"page": pn, "uuid": pu, "header": hdr, "parts": conns})
    big = [(d, n) for d, n, f in conns if any(k in (n + f) for k in ("64P", "60P", "2X32", "HDR-TH"))]
    log(f" PAGE {pn:22s} hdr={hdr:22s} parts={len(conns)} conns={[(d,n) for d,n,f in conns if d]}")
json.dump(report, open(os.path.join(OUTDIR, "conn_check2.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("CHECK2-DONE")

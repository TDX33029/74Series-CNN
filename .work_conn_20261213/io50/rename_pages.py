import subprocess, os, json, time

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "rename_pages.log"), "a", encoding="utf-8")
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
    if rc != 0: log(" OUT:", out[-500:].replace("\n", " "), err[-300:].replace("\n", " "))
    return rc, out, err

# page -> new name (pattern follows renamed siblings IO_A_ADDR / IO_H_RESULT / IO_J_HANDSHAKE / IO_K_CLOCK_CFG)
REN = [
    ("0a5e3d75f685d656", "P1", "IO_B_DATA_LOW"),
    ("eb37ba20e9688c15", "P2", "IO_C_LOAD_CLK"),
    ("53bac9045ddc54d8", "P3", "IO_D_MEM_SEL"),
    ("f6abfab7a9c51ee8", "P4", "IO_E_RESET"),
    ("4b4c48f26c2e1c67", "P5", "IO_F_START"),
    ("5a66091c35096e24", "P6", "IO_G_STATUS"),
    ("6d8b6ad96a30decb", "P7", "IO_I_ERROR"),
]
fails = []
for pu, old, new in REN:
    rc, out, err = run(["easyeda", "sch", "page-rename", "--page", pu, "--name", new, "--window", WIN], timeout=600, tag=f"rename {old}->{new}")
    d = parse(out); r = (d or {}).get("result") or d or {}
    log(f" {old} -> {new}: ok={(d or {}).get('ok')} result={r}")
    if rc != 0 or (d or {}).get("ok") is not True:
        fails.append(old)
rc, out, err = run(["easyeda", "sch", "pages", "--window", WIN], timeout=300, tag="pages-after")
r = (parse(out) or {}).get("result") or {}
pages = r.get("pages") or []
bad = [p["name"] for p in pages if len(p["name"]) <= 2 and p["name"].startswith("P") and p["name"][1:].isdigit()]
log("remaining default P-names:", bad, "fails:", fails)
log("RENAME-DONE")

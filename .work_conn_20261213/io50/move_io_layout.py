import subprocess, os, json, time
WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "move_io_layout.log"), "a", encoding="utf-8")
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
    if rc != 0: log(" OUTtail:", (out or "")[-700:].replace("\n", " "), (err or "")[-300:].replace("\n", " "))
    return rc, out, err
def parse(out):
    i = out.find('{')
    if i < 0: return None
    try:
        d, _ = json.JSONDecoder().raw_decode(out[i:]); return d
    except Exception: return None

PLACE = {
 'A': (10555,-140,0), 'B': (11455,-140,0), 'C': (12250,-140,0),
 'D': (10555,-340,0), 'G': (11455,-340,0), 'E': (12250,-340,0),
 'F': (10505,-500,0), 'H': (10865,-500,0), 'J': (11375,-500,0), 'K': (11885,-500,0),
 'I': (12235,-1400,90),
}
def main():
    res = json.load(open(os.path.join(OUTDIR, "sync_io_pcb_result.json"), encoding="utf-8"))
    run(["easyeda", "doc", "switch", PCB, "--window", WIN], timeout=300, tag="switch-pcb")
    for L, (tx, ty, rot) in PLACE.items():
        pid = res[L].get("pid")
        if not pid:
            log(L, "NO PID - skip"); continue
        if rot == 90:
            rc, out, err = run(["easyeda", "pcb", "modify", "--id", pid, "--patch", json.dumps({"rotation": 90}),
                                "--doc", PCB, "--window", WIN], timeout=300, tag=f"rot-{L}")
            log(" rot result:", out[-400:].replace("\n", " "))
        rc, out, err = run(["easyeda", "pcb", "modify", "--id", pid, "--center", "--x", str(tx), "--y", str(ty),
                            "--doc", PCB, "--window", WIN], timeout=300, tag=f"move-{L}")
        d = parse(out)
        log(" move result:", json.dumps(d, ensure_ascii=False)[:500] if d else out[-400:])
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-move")
    run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-move")
    rc, out, err = run(["easyeda", "pcb", "list", "--include-bbox", "--include-pads", "--doc", PCB, "--window", WIN], timeout=600, tag="list-moved")
    open(os.path.join(OUTDIR, "pcb_after_move.json"), "w", encoding="utf-8").write(out)
    d = parse(out); comps = ((d or {}).get("result") or {}).get("components") or []
    want = {res[L]["des"]: L for L in PLACE}
    out2 = {}
    for c in comps:
        ds = c.get("designator")
        if ds in want:
            L = want[ds]
            ps = [(str(p.get("padNumber")), float(p["x"]), float(p["y"]), p.get("net") or "") for p in (c.get("pads") or [])]
            out2[L] = {"des": ds, "bbox": c.get("bbox"), "rotation": c.get("rotation"), "layer": c.get("layer"), "pads": ps}
            exp = res[L]["nets"]
            pmap = {pn: nt for pn, _, _, nt in ps}
            mism = [(i+1, n, pmap.get(str(i+1))) for i, n in enumerate(exp) if pmap.get(str(i+1)) != n]
            log(f" {L} {ds} rot={c.get('rotation')} bbox={c.get('bbox')} pads={len(ps)} net_mismatch={mism}")
    json.dump(out2, open(os.path.join(OUTDIR, "move_io_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("MOVE-IO-DONE found:", sorted(out2.keys()))

if __name__ == "__main__":
    main()

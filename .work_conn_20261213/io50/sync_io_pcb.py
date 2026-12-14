import subprocess, os, json, time, collections
WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
PROJ = "5218875c427a46369f7d4bcb0aa34f82"
LIB = "0819f05c4eef4c71ace90d822a990e87"
DEVICES = {
    "2x8": "bbb7102c122e43ac96d56d25af3abd64",
    "1x8": "bb3fd46657bf4a9681e23a6dd985a212",
    "1x4": "9b540f58c6ad4e26b03d1a299cfb1108",
}
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "sync_io_pcb.log"), "a", encoding="utf-8")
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

# slots: rot0 horizontal. (x=center, y=center in PCB coords mil, y up negative on this board)
# Right-top empty zone: x in [10400,12598], y in [-140,-1000]; rows at y=-230 and y=-560 (mirror 64P rows), B03 rows start y<=-674 at x>11000 -> keep x<=10900 for row2 left part OR use free strip y[-140,-640] full width.
SLOTS = {
    "A": (10800, -230, 0),    # 2x8 long axis X: pads span ~700 long
    "B": (11650, -230, 0),    # 1x8 along X
    "C": (11650, -460, 0),    # 1x4 along X (short) - stack under B
    "D": (10800, -560, 0),    # 1x8
    "E": (11650, -560, 0),    # 1x4
    "F": (12150, -560, 0),    # 1x4 short
    "G": (10800, -790, 0),    # 1x8 - careful: B03 pads at y>=-974 x>=11016 -> x-overlap risk; verify after place via pad clearance scan
    "H": (11650, -790, 0),
    "I": (12150, -790, 0),
    "J": (10800, -1020, 0),
    "K": (12150, -1020, 0),
}
SILK = {
    "A": "A H_A ADDR", "B": "B H_D DATA", "C": "C LOAD", "D": "D MEMSEL", "E": "E RESET",
    "F": "F START", "G": "G STATUS", "H": "H RESULT", "I": "I ERROR", "J": "J HSHAKE", "K": "K CLOCK",
}

def main():
    place = json.load(open(os.path.join(OUTDIR, "place_io_groups_result.json"), encoding="utf-8"))
    # place file currently holds B..K only (A run was separate earlier file overwritten? A result was in earlier run) -> merge: A known from probe
    by_letter = {r["letter"]: r for r in place}
    if "A" not in by_letter:
        by_letter["A"] = {"letter": "A", "des": "IO_A_ADDR", "uid": "io-a-addr", "spec": "2x8",
                          "nets": [f"H_A{i}" for i in range(16)], "page": "ac7e99d7971896f6", "ok": True}
    # ensure foreground PCB
    run(["easyeda", "doc", "switch", PCB, "--window", WIN], timeout=300, tag="switch-pcb")
    results = {}
    for letter in ["A","B","C","D","E","F","G","H","I","J","K"]:
        r = by_letter[letter]
        x, y, rot = SLOTS[letter]
        nets_map = {str(i+1): n for i, n in enumerate(r["nets"])}
        args = ["easyeda", "pcb", "add-component", "--library", LIB, "--uuid", DEVICES[r["spec"]],
                "--x", str(x), "--y", str(y), "--rotation", str(rot), "--layer", "1",
                "--designator", r["des"], "--unique-id", r["uid"],
                "--nets", json.dumps(nets_map, ensure_ascii=False),
                "--doc", PCB, "--window", WIN]
        rc, out, err = run(args, timeout=600, tag=f"add-{letter}")
        d = parse(out)
        res = (d or {}).get("result") or d or {}
        log(" add result:", json.dumps(res, ensure_ascii=False)[:900])
        results[letter] = {"des": r["des"], "uid": r["uid"], "spec": r["spec"], "x": x, "y": y, "rot": rot,
                           "rc": rc, "result": res, "nets": r["nets"]}
        json.dump(results, open(os.path.join(OUTDIR, "sync_io_pcb_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-add")
    run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-add")
    # read back: list with bbox+pads, find new comps, verify pad counts/nets, compute extents
    rc, out, err = run(["easyeda", "pcb", "list", "--include-bbox", "--include-pads", "--doc", PCB, "--window", WIN], timeout=600, tag="list-after")
    open(os.path.join(OUTDIR, "pcb_after_io.json"), "w", encoding="utf-8").write(out)
    d = parse(out); comps = ((d or {}).get("result") or {}).get("components") or []
    newdes = {results[L]["des"] for L in results}
    found = {}
    for c in comps:
        if c.get("designator") in newdes:
            ps = c.get("pads") or []
            padinfo = [(str(p.get("padNumber")), float(p["x"]), float(p["y"]), p.get("net") or "") for p in ps]
            found[c.get("designator")] = {"pid": c.get("primitiveId"), "bbox": c.get("bbox"), "pads": padinfo,
                                          "layer": c.get("layer"), "rotation": c.get("rotation")}
            log(" FOUND", c.get("designator"), "pads", len(ps), "bbox", c.get("bbox"))
    for L in results:
        des = results[L]["des"]
        f = found.get(des)
        if not f:
            log(" MISSING on PCB:", L, des); results[L]["found"] = False; continue
        results[L]["found"] = True; results[L]["pid"] = f["pid"]; results[L]["bbox"] = f["bbox"]; results[L]["pads"] = f["pads"]
        expect_nets = results[L]["nets"]
        bad = []
        pmap = {pn: nt for pn, _, _, nt in f["pads"]}
        for i, n in enumerate(expect_nets):
            if pmap.get(str(i+1)) != n: bad.append((i+1, n, pmap.get(str(i+1))))
        results[L]["net_mismatch"] = bad
        log(f" {L} {des}: padcount={len(f['pads'])} net_mismatch={bad}")
    json.dump(results, open(os.path.join(OUTDIR, "sync_io_pcb_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # silk labels (top silk layer 3) above each connector center: put text slightly above (y+150 toward board top = less negative)
    for L in ["A","B","C","D","E","F","G","H","I","J","K"]:
        if not results[L].get("found"): continue
        x, y, rot = SLOTS[L]
        rc, out, err = run(["easyeda", "pcb", "silk-add", "--text", SILK[L], "--x", str(x), "--y", str(y+160),
                            "--layer", "3", "--font-size", "45", "--line-width", "6",
                            "--doc", PCB, "--window", WIN], timeout=300, tag=f"silk-{L}")
        d2 = parse(out); rr = (d2 or {}).get("result") or {}
        log(" silk", L, SILK[L], "rc", rc, str(rr)[:300])
        results[L]["silk_rc"] = rc; results[L]["silk_result"] = rr
    json.dump(results, open(os.path.join(OUTDIR, "sync_io_pcb_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-silk")
    run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-silk")
    log("SYNC-IO-DONE")
    for L in results:
        log(" ", L, results[L]["des"], "found=", results[L].get("found"), "mismatch=", results[L].get("net_mismatch"))

if __name__ == "__main__":
    main()

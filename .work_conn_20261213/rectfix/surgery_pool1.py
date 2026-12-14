import subprocess, os, json, time
WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
LOG = r".work_conn_20261213/plan/bak_new64_20261214/surgery_pool1.log"
logf = open(LOG, "a", encoding="utf-8")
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

NET = "POOL1_IN_ADDR11"

# --- 0) fresh board read of this net; verify exactly the 7 bad primitives are present ---
rc, out, err = run(["easyeda", "pcb", "track-list", "--net", NET, "--precise", "--doc", PCB, "--window", WIN], tag="pre-list")
d = parse(out); r = (d or {}).get("result") or d; lines = (r or {}).get("lines") or []
json.dump(lines, open(r".work_conn_20261213/plan/bak_new64_20261214/surgery_pre_lines.json", "w", encoding="utf-8"))
expect_bad = {
    "80c036f1a8041a68": (3325, -87.5, 3425, -187.5),
    "bf2728f2002960e6": (3425, -187.5, 3525, -187.5),
    "c55477d84256205e": (3525, -187.5, 3550, -212.5),
    "ec86aa90d17448ec": (3550, -212.5, 3550, -237.5),
    "6f2c4a2945709733": (3550, -237.5, 3562.5, -250),
    "397184a2445cb6d0": (3562.5, -250, 3562.5, -262.5),
    "4e68e6496df074b8": (3562.5, -262.5, 3662.5, -362.5),
}
byid = {t["primitiveId"]: t for t in lines}
for pid, exp in expect_bad.items():
    t = byid.get(pid)
    if not t:
        log("ABORT: expected bad prim missing:", pid); raise SystemExit(1)
    got = (t["startX"], t["startY"], t["endX"], t["endY"])
    if got != exp and got != (exp[2], exp[3], exp[0], exp[1]):
        log("ABORT: prim geometry mismatch", pid, got, "expected", exp); raise SystemExit(1)
    if t["layer"] != 2 or t["net"] != NET:
        log("ABORT: prim layer/net mismatch", pid, t); raise SystemExit(1)
log("pre-check OK: 7 bad prims present with expected geometry, total board segs for net:", len(lines))

# predicted join node must exist as endpoint of both neighbours
def touching(pt):
    return [t["primitiveId"] for t in lines if (t["startX"], t["startY"]) == pt or (t["endX"], t["endY"]) == pt]
log("node (3325,-87.5) touching:", touching((3325, -87.5)), " node (3662.5,-362.5) touching:", touching((3662.5, -362.5)))
assert "6d3cf9855d144cac" in touching((3325, -87.5)), "west anchor changed"
assert "d4b063ac19206515" in touching((3662.5, -362.5)), "east anchor changed"

# --- 1) delete the 7 bad primitives (surgical ids) ---
ids = ",".join(expect_bad.keys())
rc, out, err = run(["easyeda", "pcb", "track-delete", "--ids", ids, "--doc", PCB, "--window", WIN], tag="delete7")
open(r".work_conn_20261213/plan/bak_new64_20261214/surgery_delete_raw.txt", "w", encoding="utf-8").write(out + "\nSTDERR\n" + err)
dd = parse(out)
log("delete result:", json.dumps(dd, ensure_ascii=False)[:800] if dd else (out[-800:] if out else ""))
if rc != 0:
    log("ABORT: delete failed, not proceeding"); raise SystemExit(2)
run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-after-delete")
run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-after-delete")

# --- 2) create the 8 plan segments on Bottom (layer 2), width 6, net bound ---
segs = [
    (3325, -87.5, 3412.5, -175),
    (3412.5, -175, 3537.5, -175),
    (3537.5, -175, 3550, -187.5),
    (3550, -187.5, 3625, -187.5),
    (3625, -187.5, 3650, -212.5),
    (3650, -212.5, 3650, -237.5),
    (3650, -237.5, 3662.5, -250),
    (3662.5, -250, 3662.5, -262.5),
    # NOTE: plan then continues (3662.5,-262.5)->(3762.5,-362.5) but board already has
    # (3562.5,-262.5)->(3662.5,-362.5) deleted above; board keeps (3662.5,-362.5)->... downstream.
    # The long diagonal from plan (3662.5,-262.5)->(3762.5,-362.5) must be recreated too:
]
segs.append((3662.5, -262.5, 3762.5, -362.5))
created = []
for (x1, y1, x2, y2) in segs:
    args = ["easyeda", "pcb", "track", "--x1", str(x1), "--y1", str(y1), "--x2", str(x2), "--y2", str(y2),
            "--layer", "2", "--width", "6", "--net", NET, "--doc", PCB, "--window", WIN]
    rc, out, err = run(args, timeout=300, tag=f"create-{x1},{y1}")
    ok = rc == 0
    created.append({"seg": [x1, y1, x2, y2], "rc": rc, "outtail": out[-400:]})
    log(" create", (x1, y1), "->", (x2, y2), "ok=", ok)
    if not ok:
        log("ABORT: create failed at", (x1, y1, x2, y2)); break

run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-after-create")
run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-after-create")

# --- 3) verify board geometry for this net equals plan (unit-edge union) ---
rc, out, err = run(["easyeda", "pcb", "track-list", "--net", NET, "--precise", "--doc", PCB, "--window", WIN], tag="post-list")
d = parse(out); r = (d or {}).get("result") or d; lines2 = (r or {}).get("lines") or []
json.dump(lines2, open(r".work_conn_20261213/plan/bak_new64_20261214/surgery_post_lines.json", "w", encoding="utf-8"))
new = json.load(open(r".work_conn_20261213/plan/bak_new64_20261214/append_plan_rect6.json", encoding="utf-8"))
e = [x for x in new if x["net"] == NET][0]
LAY = {1: 0, 2: 1, 15: 2, 16: 3, 17: 4, 18: 5}
def edges_of(segs_list, layfn):
    edges = set()
    for ln in segs_list:
        L = layfn(ln)
        x1, y1, x2, y2 = ln["X1"], ln["Y1"], ln["X2"], ln["Y2"]
        if x1 != x2 and y1 != y2:
            n = int(round(abs(x2 - x1) / 12.5)); sx = 12.5 if x2 > x1 else -12.5; sy = 12.5 if y2 > y1 else -12.5
            for k in range(n): edges.add((L, x1 + sx * k, y1 + sy * k, x1 + sx * (k + 1), y1 + sy * (k + 1)))
        elif x1 != x2:
            n = int(round(abs(x2 - x1) / 12.5)); sx = 12.5 if x2 > x1 else -12.5
            for k in range(n): edges.add((L, x1 + sx * k, y1, x1 + sx * (k + 1), y1))
        elif y1 != y2:
            n = int(round(abs(y2 - y1) / 12.5)); sy = 12.5 if y2 > y1 else -12.5
            for k in range(n): edges.add((L, x1, y1 + sy * k, x1, y1 + sy * (k + 1)))
    return edges
pe = edges_of(e["lines"], lambda ln: ln["Layer"])
be = set()
for t in lines2:
    L = LAY.get(t["layer"])
    x1, y1, x2, y2 = t["startX"], t["startY"], t["endX"], t["endY"]
    if x1 != x2 and y1 != y2:
        n = int(round(abs(x2 - x1) / 12.5)); sx = 12.5 if x2 > x1 else -12.5; sy = 12.5 if y2 > y1 else -12.5
        for k in range(n): be.add((L, x1 + sx * k, y1 + sy * k, x1 + sx * (k + 1), y1 + sy * (k + 1)))
    elif x1 != x2:
        n = int(round(abs(x2 - x1) / 12.5)); sx = 12.5 if x2 > x1 else -12.5
        for k in range(n): be.add((L, x1 + sx * k, y1, x1 + sx * (k + 1), y1))
    elif y1 != y2:
        n = int(round(abs(y2 - y1) / 12.5)); sy = 12.5 if y2 > y1 else -12.5
        for k in range(n): be.add((L, x1, y1 + sy * k, x1, y1 + sy * (k + 1)))
log("post: board segs:", len(lines2), "planEdges:", len(pe), "boardEdges:", len(be),
    "boardOnly:", len(be - pe), "planOnly:", len(pe - be))
if be - pe: log(" boardOnly sample:", sorted(be - pe)[:8])
if pe - be: log(" planOnly sample:", sorted(pe - be)[:8])
log("SURGERY-DONE")

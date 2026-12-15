import subprocess, os, json, time, math, collections, sys

WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "orphan_star.log"), "a", encoding="utf-8")
def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True); logf.write(s + "\n"); logf.flush()
def parse(out):
    i = out.find('{')
    if i < 0: return None
    try:
        d, _ = json.JSONDecoder().raw_decode(out[i:]); return d
    except Exception: return None
def loadj(fn):
    s = open(fn, encoding="utf-8", errors="replace").read()
    i = s.find('{'); d, _ = json.JSONDecoder().raw_decode(s[i:])
    return d.get("result") or d
def run(args, timeout=600, tag=""):
    t0 = time.time()
    try:
        p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env)
        rc, out, err = p.returncode, p.stdout or "", p.stderr or ""
    except subprocess.TimeoutExpired:
        rc, out, err = -99, "", "TIMEOUT"
    log(tag, "rc", rc, f"t={time.time()-t0:.0f}s")
    return rc, out, err

APPLY = len(sys.argv) > 1 and sys.argv[1] == "apply"

rc, out, err = run(["easyeda", "pcb", "list", "--include-bbox", "--include-pads", "--doc", PCB, "--window", WIN], timeout=600, tag="list-now")
open(os.path.join(OUTDIR, "pcb_star_snapshot.json"), "w", encoding="utf-8").write(out)
comps = loadj(os.path.join(OUTDIR, "pcb_star_snapshot.json"))["components"]
pads = []
for c in comps:
    for p in c.get("pads") or []:
        w = float(p.get("width") or 63); h = float(p.get("height") or 63)
        if min(w, h) < 5: w = h = max(w, h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w, h) / 2.0, net=p.get("net") or "", pid=p.get("primitiveId") or ""))
rc, out, err = run(["easyeda", "pcb", "track-list", "--precise", "--doc", PCB, "--window", WIN], timeout=600, tag="tracks-now")
open(os.path.join(OUTDIR, "tracks_star_snapshot.json"), "w", encoding="utf-8").write(out)
lines = loadj(os.path.join(OUTDIR, "tracks_star_snapshot.json")).get("lines") or []
rc, out, err = run(["easyeda", "pcb", "via-list", "--doc", PCB, "--window", WIN], timeout=600, tag="vias-now")
open(os.path.join(OUTDIR, "vias_star_snapshot.json"), "w", encoding="utf-8").write(out)
vr = loadj(os.path.join(OUTDIR, "vias_star_snapshot.json")); vias_list = (vr.get("vias") if isinstance(vr, dict) else vr) or []
log("pads", len(pads), "segs", len(lines), "vias", len(vias_list))

def pk(x, y): return (round(float(x), 1), round(float(y), 1))
def segd(px, py, t):
    x1, y1, x2, y2 = t["startX"], t["startY"], t["endX"], t["endY"]
    dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
    if L2 == 0: return math.hypot(px - x1, py - y1)
    tt = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(px - (x1 + tt * dx), py - (y1 + tt * dy))
def epkey(t, which):
    x = t["startX"] if which == 0 else t["endX"]; y = t["startY"] if which == 0 else t["endY"]
    return (t["layer"], pk(x, y))

byn = collections.defaultdict(list)
for idx, p in enumerate(pads): byn[p["net"]].append(idx)

# bare leaves on current snapshot
def bare_leaves(segs):
    deg = collections.Counter()
    for t in segs:
        deg[epkey(t, 0)] += 1; deg[epkey(t, 1)] += 1
    by_layer = collections.defaultdict(list)
    for t in segs: by_layer[t["layer"]].append(t)
    touch = collections.defaultdict(int)
    for t in segs:
        for which in (0, 1):
            x = t["startX"] if which == 0 else t["endX"]; y = t["startY"] if which == 0 else t["endY"]
            for s2 in by_layer[t["layer"]]:
                if s2["primitiveId"] == t["primitiveId"]: continue
                if segd(x, y, s2) < 0.6: touch[epkey(t, which)] += 1
    via_nodes = set()
    for v in vias_list:
        for lay in (1, 2, 15, 16, 17, 18): via_nodes.add((lay, pk(v["x"], v["y"])))
    out = []
    for t in segs:
        for which in (0, 1):
            k = epkey(t, which)
            if deg[k] + touch.get(k, 0) > 1: continue
            if k in via_nodes: continue
            x = t["startX"] if which == 0 else t["endX"]; y = t["startY"] if which == 0 else t["endY"]
            pad_at = None
            for p in pads:
                if math.hypot(p["x"] - x, p["y"] - y) <= max(p["r"], 1.0):
                    pad_at = p; break
            if pad_at is None:
                out.append((t, which, x, y))
    return out

bl = bare_leaves(lines)
bare_nets = sorted(set(t.get("net") or "" for t, w_, x, y in bl))
log("bare leaves:", len(bl), "nets:", bare_nets)

def netpath(a, b, net):
    rc, out, err = run(["easyeda", "pcb", "net-path", "--from", a, "--to", b, "--net", net,
                        "--json", "--doc", PCB, "--window", WIN], timeout=300, tag=f"np {a}->{b}")
    d = parse(out); r = (d or {}).get("result") or d or {}
    return r

keep_tracks = set(); keep_vias = set()
net_report = {}
for net in bare_nets:
    ends = [pads[i] for i in byn.get(net, [])]
    if net == "" or len(ends) < 2:
        log(f"NET {net!r}: pads={len(ends)} skip star")
        net_report[net] = {"pads": len(ends), "star_ok": None}
        continue
    anchor = ends[0]
    a_ref = f"{anchor['ds']}.{anchor['pin']}"
    allok = True; used_t = set(); used_v = set()
    for tgt in ends[1:]:
        t_ref = f"{tgt['ds']}.{tgt['pin']}"
        r = netpath(a_ref, t_ref, net)
        conn = bool(r.get("connected"))
        log(f" {net} star {a_ref}->{t_ref} connected={conn} prims={r.get('primitiveCount')}")
        if not conn:
            allok = False; continue
        for node in (r.get("path") or []):
            pid = node.get("primitiveId")
            if not pid: continue
            if node.get("kind") == "track": used_t.add(pid)
            elif node.get("kind") == "via": used_v.add(pid)
    keep_tracks |= used_t; keep_vias |= used_v
    net_report[net] = {"pads": len(ends), "star_ok": allok, "used_tracks": len(used_t), "used_vias": len(used_v)}
    log(f"NET {net!r} star_ok={allok} used_t={len(used_t)} used_v={len(used_v)}")

# candidates: tracks/vias of bare nets not in any star path
cand_t = sorted(t["primitiveId"] for t in lines if (t.get("net") or "") in bare_nets and t["primitiveId"] not in keep_tracks)
cand_v = sorted(v["primitiveId"] for v in vias_list if (v.get("net") or "") in bare_nets and v["primitiveId"] not in keep_vias)
log("candidates (off-star) tracks:", len(cand_t), "vias:", len(cand_v))
byid = {t["primitiveId"]: t for t in lines}
log("cand by net:", dict(collections.Counter(byid[i].get("net") or "" for i in cand_t if i in byid)))
for i in cand_t[:40]:
    t = byid[i]
    log(f" CAND seg {i[:10]} net={t.get('net')!r} L{t['layer']} ({t['startX']},{t['startY']})->({t['endX']},{t['endY']})")

json.dump({"cand_tracks": cand_t, "cand_vias": cand_v, "keep_tracks": sorted(keep_tracks), "keep_vias": sorted(keep_vias), "net_report": net_report},
          open(os.path.join(OUTDIR, "star_plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("STAR-DRY-DONE")

if APPLY:
    def del_batch(cmd, ids):
        fails = 0
        for i in range(0, len(ids), 100):
            chunk = ids[i:i+100]
            rc, out, err = run(["easyeda", "pcb", cmd, "--ids", ",".join(chunk), "--doc", PCB, "--window", WIN], timeout=600, tag=cmd)
            d = parse(out)
            log(f" {cmd} batch {i//100} n={len(chunk)} rc={rc} ok={(d or {}).get('ok')}")
            if rc != 0 or (d or {}).get("ok") is not True: fails += 1
        return fails
    fails = del_batch("track-delete", cand_t) + del_batch("via-delete", cand_v)
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-star")
    run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-star")
    log("STAR-APPLIED delete_fails:", fails)

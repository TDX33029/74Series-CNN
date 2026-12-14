import subprocess, os, json, time, math, sys
WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"
OUTDIR = r".work_conn_20261213/io50"
logf = open(os.path.join(OUTDIR, "repair_bridges.log"), "a", encoding="utf-8")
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
    if rc != 0: log(" OUTtail:", out[-600:].replace("\n", " "), err[-300:].replace("\n", " "))
    return rc, out, err
def parse(out):
    i = out.find('{')
    if i < 0: return None
    try:
        d, _ = json.JSONDecoder().raw_decode(out[i:]); return d
    except Exception: return None

def rect_edge(x1, y1, x2, y2, cx, cy, hw, hh):
    def seg_pt(px, py, sx, sy, ex, ey):
        dx, dy = ex - sx, ey - sy; L2 = dx * dx + dy * dy
        if L2 == 0: return math.hypot(px - sx, py - sy)
        t = max(0.0, min(1.0, ((px - sx) * dx + (py - sy) * dy) / L2))
        return math.hypot(px - (sx + t * dx), py - (sy + t * dy))
    for (x, y) in [(x1, y1), (x2, y2)]:
        if cx - hw <= x <= cx + hw and cy - hh <= y <= cy + hh: return -3.0
    edges = [(cx - hw, cy - hh, cx + hw, cy - hh), (cx + hw, cy - hh, cx + hw, cy + hh),
             (cx + hw, cy + hh, cx - hw, cy + hh), (cx - hw, cy + hh, cx - hw, cy - hh)]
    def seg_seg(a, b, c, d):
        return min(seg_pt(a[0], a[1], c[0], c[1], d[0], d[1]), seg_pt(b[0], b[1], c[0], c[1], d[0], d[1]),
                   seg_pt(c[0], c[1], a[0], a[1], b[0], b[1]), seg_pt(d[0], d[1], a[0], a[1], b[0], b[1]))
    return min(seg_seg((x1, y1), (x2, y2), (a, b), (c, d)) for a, b, c, d in edges) - 3.0

# IOD.1 pad: (10065,-340) 59.1x59.1 RECT TH. Forbidden expanded rect for track CENTER-LINE ROUTING
# (we keep >= 6mil edge clearance => centerline distance from rect edge >= 3+6=9 -> rect inflated by 9).
# For each bridge we produce HV45 polylines on the SAME layer as removed seg, endpoints exactly at the two
# NEIGHBOR seg endpoints we wish to reconnect (the dangling ends), PLUS optionally intermediate taps.
# We route around rect expanded by 12 for safety margin (centerline >= rect edge + 12 => edge clearance >= 9).

def hv45_path(a, b, rects, layer):
    """simple detour: try 1-2 bend HV45 via candidate corridors. rects: list of (cx,cy,hw,hh) inflated."""
    (ax, ay), (bx, by) = a, b
    cands = []
    def ok_pt(x, y):
        for (cx, cy, hw, hh) in rects:
            if cx - hw - 1e-9 <= x <= cx + hw + 1e-9 and cy - hh - 1e-9 <= y <= cy + hh + 1e-9: return False
        return True
    def ok_seg(p, q):
        # sample densely + endpoint checks; segment must not enter rect interior (expanded already)
        steps = max(2, int(math.hypot(q[0] - p[0], q[1] - p[1]) / 5) + 1)
        for i in range(steps + 1):
            t = i / steps
            x = p[0] + (q[0] - p[0]) * t; y = p[1] + (q[1] - p[1]) * t
            for (cx, cy, hw, hh) in rects:
                if cx - hw < x < cx + hw and cy - hh < y < cy + hh: return False
        return True
    # candidate doglegs: go via (ax,my),(mx,by) style with 45 segments using intermediate points on a grid of offsets
    pts = []
    dx, dy = bx - ax, by - ay
    # direct HV45 two-seg decomposition variants
    def decomp(p, q):
        # returns list of points p->...->q with HV45 moves (diag then axis)
        px, py = p; qx, qy = q
        if abs(px - qx) < 1e-9 or abs(py - qy) < 1e-9 or abs(abs(px - qx) - abs(py - qy)) < 1e-6:
            return [p, q]
        sx = 1 if qx > px else -1; sy = 1 if qy > py else -1
        d = min(abs(qx - px), abs(qy - py))
        m = (px + sx * d, py + sy * d)
        return [p, m, q]
    base = decomp(a, b)
    if all(ok_seg(base[i], base[i + 1]) for i in range(len(base) - 1)):
        return base
    # try detour corridors: shift perpendicular around rect(s): candidate waypoint sets
    for (cx, cy, hw, hh) in rects:
        for side in ("N", "S", "E", "W"):
            if side == "N": wy = cy + hh + 25; cand = [(ax, wy), (bx, wy)]
            elif side == "S": wy = cy - hh - 25; cand = [(ax, wy), (bx, wy)]
            elif side == "E": wx = cx + hw + 25; cand = [(wx, ay), (wx, by)]
            else: wx = cx - hw - 25; cand = [(wx, ay), (wx, by)]
            path = [a]
            cur = a
            good = True
            for w in cand:
                seg = decomp(cur, w)
                if not all(ok_seg(seg[i], seg[i + 1]) for i in range(len(seg) - 1)): good = False; break
                path += seg[1:]; cur = w
            if not good: continue
            seg = decomp(cur, b)
            if not all(ok_seg(seg[i], seg[i + 1]) for i in range(len(seg) - 1)): continue
            path += seg[1:]
            # simplify collinear
            out = [path[0]]
            for p in path[1:]:
                if p == out[-1]: continue
                if len(out) >= 2:
                    a1, a2 = out[-2], out[-1]
                    if (a2[0] - a1[0], a2[1] - a1[1]) == (p[0] - a2[0], p[1] - a2[1]) and (a2[0] != p[0] or a2[1] != p[1]):
                        # check direction same sign & collinear: only if vectors parallel same direction
                        v1 = (a2[0] - a1[0], a2[1] - a1[1]); v2 = (p[0] - a2[0], p[1] - a2[1])
                        if v1[0] * v2[1] == v1[1] * v2[0] and v1[0] * v2[0] + v1[1] * v2[1] > 0:
                            out[-1] = p; continue
                out.append(p)
            return out
    return None

IOD = (10065.0, -340.0, 59.1 / 2 + 12, 59.1 / 2 + 12)  # center,hw,hh inflated by 12 (>9 needed)
BRIDGES = [
    # (net, layer, dangling_end_A, dangling_end_B, label)
    ("POOL2_OUT_DATA6", 16, (9925.0, -187.5), (10525.0, -762.5), "POOL-west-east"),
    ("RESET_N", 1, (9925.0, -187.5), (10525.0, -662.5), "RESET-west-east"),
]
# NOTE east dangling ends: neighbor segs ended at (10500,-762.5)/(10400,-662.5) with far ends (10525,...).
# The detached detour island ends are at (10487.5,-750) POOL / (10387.5,-650) RESET. Bridges must ALSO join
# island: route dangling_west(9925) -> island_end AND dangling_west is already west nbr end.
# Island ends: POOL (10487.5,-750) L16, RESET (10387.5,-650) L1. East nbr ends: POOL (10500,-762.5), RESET (10400,-662.5).
# So per net: two short bridges: west(9925,-187.5)->island_end?? No: island spans west-ish (9950,-200) to east end.
# Island west end (9950,-200) is 25-35mil from west nbr end (9925,-187.5): bridge those. And east nbr end to island east end.
JOBS = []
for (net, layer, wend, eend, label) in BRIDGES:
    if net == "POOL2_OUT_DATA6":
        island_w, island_e = (9950.0, -200.0), (10487.5, -750.0)
        east_nbr = (10525.0, -762.5)  # far end of east neighbor seg (10500->10525): its near end is 10500,-762.5
        west_nbr_far = (9275.0, -187.5)  # far end of west nbr; near end 9925,-187.5
        JOBS.append((net, layer, (9925.0, -187.5), island_w, "POOL west->islandW"))
        JOBS.append((net, layer, island_e, (10500.0, -762.5), "POOL islandE->eastNbr"))
    else:
        island_w, island_e = (9950.0, -200.0), (10387.5, -650.0)
        JOBS.append((net, layer, (9925.0, -187.5), island_w, "RESET west->islandW"))
        JOBS.append((net, layer, island_e, (10400.0, -662.5), "RESET islandE->eastNbr"))

# verify: also the detour island interior segments might themselves poke IOD rect? rectangle check each new detour seg:
def edge_clear(path, net):
    m = 1e9
    for i in range(len(path) - 1):
        v = rect_edge(path[i][0], path[i][1], path[i + 1][0], path[i + 1][1], 10065.0, -340.0, 29.55, 29.55)
        m = min(m, v)
    return m

plans = []
for (net, layer, a, b, label) in JOBS:
    path = hv45_path(a, b, [IOD], layer)
    if not path:
        log("NO PATH", label); sys.exit(3)
    m = edge_clear(path, net)
    log(f" {label}: points={path} edge_clear={m:.2f}")
    plans.append({"net": net, "layer": layer, "path": [[float(x), float(y)] for x, y in path], "label": label})
    if m < 6.0:
        log("  CLEARANCE FAIL"); sys.exit(4)

json.dump(plans, open(os.path.join(OUTDIR, "repair_bridges_plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if len(sys.argv) > 1 and sys.argv[1] == "apply":
    done = 0; fails = 0
    for pl in plans:
        net, layer, path = pl["net"], pl["layer"], pl["path"]
        for i in range(len(path) - 1):
            (x1, y1), (x2, y2) = path[i], path[i + 1]
            if x1 == x2 and y1 == y2: continue
            rc, out, err = run(["easyeda", "pcb", "track", "--x1", str(x1), "--y1", str(y1),
                                "--x2", str(x2), "--y2", str(y2),
                                "--layer", str(layer), "--width", "6", "--net", net,
                                "--doc", PCB, "--window", WIN], timeout=300, tag=f"bridge-{pl['label']}")
            d = parse(out); pid = ((d or {}).get("result") or {}).get("primitiveId")
            if rc != 0 or not pid: fails += 1; log("  BRIDGEFAIL", pl["label"], (x1, y1), (x2, y2))
            else: done += 1
    run(["easyeda", "pcb", "save", "--doc", PCB, "--window", WIN], timeout=600, tag="save-bridges")
    run(["easyeda", "doc", "reload", "--doc", PCB, "--window", WIN], timeout=900, tag="reload-bridges")
    log("BRIDGES-APPLIED done:", done, "fails:", fails)
else:
    log("DRY (pass apply)")

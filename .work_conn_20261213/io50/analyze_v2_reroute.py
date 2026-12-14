import json, math, collections

OUTDIR = r".work_conn_20261213/io50"

def loadj(fn):
    s = open(fn, encoding="utf-8", errors="replace").read()
    i = s.find('{'); d, _ = json.JSONDecoder().raw_decode(s[i:])
    return d.get("result") or d

comps = loadj(OUTDIR + r"/pcb_v2_current.json")["components"]
pads = []
for c in comps:
    for p in c.get("pads") or []:
        w = float(p.get("width") or 63); h = float(p.get("height") or 63)
        if min(w, h) < 5: w = h = max(w, h)
        pads.append(dict(ds=c.get("designator"), pin=str(p.get("padNumber")), x=float(p["x"]), y=float(p["y"]),
                         r=max(w, h) / 2.0, net=p.get("net") or "", shape=str(p.get("shape") or ""),
                         rect=("RECT" in str(p.get("shape") or "")), layer=p.get("layer")))
lines = loadj(OUTDIR + r"/tracks_v2_current.json").get("lines") or []
vr = loadj(OUTDIR + r"/vias_v2_current.json")
vias = (vr.get("vias") if isinstance(vr, dict) else vr) or []
print("pads:", len(pads), "segs:", len(lines), "vias:", len(vias), flush=True)

IONETS_NEW = set()
PRE = "/B12_S10_TOP_IO/"
for i in range(16): IONETS_NEW.add(f"{PRE}H_A{i}")
for i in range(8): IONETS_NEW.add(f"{PRE}H_D{i}")
IONETS_NEW.update([f"{PRE}H_LOAD_NOE", f"{PRE}H_LOAD_NWE", "LOAD_EN", f"{PRE}CLK_SEL",
                   f"{PRE}RESET_RAW", f"{PRE}START_RAW", f"{PRE}OSC_OUT", f"{PRE}EXT_CLK_IN",
                   "RESET_N", "BUSY", "DONE", "RESULT_VALID", "IMAGE_READY", "MODEL_READY",
                   "RESULT0", "RESULT1", "RESULT2", "RESULT3",
                   "ERROR", "ERROR_CODE0", "ERROR_CODE1", "ERROR_CODE2", "ERROR_CODE3",
                   "IMAGE_DONE_N", "MODEL_DONE_N"])
for i in range(5): IONETS_NEW.add(f"{PRE}H_MEM_SEL{i}")

OLDSUFFIX = {}
for n in IONETS_NEW:
    OLDSUFFIX[n.split("/")[-1]] = n
# old names without prefix that may still label copper
OLDNAMES = {n for n in OLDSUFFIX if n != OLDSUFFIX[n]}
print("IO nets (new):", len(IONETS_NEW), "old bare names:", sorted(OLDNAMES), flush=True)

byn = collections.defaultdict(list)
for idx, p in enumerate(pads): byn[p["net"]].append(idx)

# --- per IO net: endpoint coverage near pads (30mil: pad edge touch) ---
def seg_pt(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
    if L2 == 0: return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))

lines_by_net = collections.defaultdict(list)
for t in lines: lines_by_net[t["net"]].append(t)

report = {}
for net in sorted(IONETS_NEW):
    idxs = byn.get(net, [])
    ls = lines_by_net.get(net, [])
    endpoints = []
    for t in ls:
        endpoints.append((t["startX"], t["startY"], t["layer"]))
        endpoints.append((t["endX"], t["endY"], t["layer"]))
    padinfo = []
    for i in idxs:
        p = pads[i]
        dmin = min((math.hypot(p["x"] - ex, p["y"] - ey) for ex, ey, _ in endpoints), default=1e9)
        padinfo.append({"ds": p["ds"], "pin": p["pin"], "x": p["x"], "y": p["y"], "r": p["r"], "dmin_ep": round(dmin, 1)})
    # stale old-name copper
    oldcopper = sum(len(lines_by_net.get(o, [])) for o in OLDNAMES if o == net.split("/")[-1])
    report[net] = {"pads": padinfo, "npads": len(idxs), "nsegs_newnet": len(ls), "oldcopper_same_suffix": oldcopper}
    unreached = [q for q in padinfo if q["dmin_ep"] > q["r"] + 6]
    far = all(q["dmin_ep"] > 45 for q in padinfo) if padinfo else None
    print(f"{net:38s} pads={len(idxs)} segs(new)={len(ls)} oldcopper={oldcopper} unreached={len(unreached)}" +
          (f" far_all={far}" if padinfo else " NO-PADS"), flush=True)
    for q in padinfo:
        print(f"    {q['ds']}.{q['pin']} ({q['x']},{q['y']}) r={q['r']:.1f} dmin_ep={q['dmin_ep']}", flush=True)

# --- stale copper: segments whose net is an OLD bare name, endpoints near OLD positions of IO pads ---
# old positions: from move_io_result.json (pads before user move) if exists, else from io_layout_v4 origin estimate via pcb_after_move? Use before-move snapshot pcb_after_io.json
oldpadpos = {}
for fn in [OUTDIR + r"/pcb_after_io.json", OUTDIR + r"/pcb_user_moved.json"]:
    try:
        oc = loadj(fn)["components"]
    except Exception as e:
        print("old snap fail", fn, e, flush=True); continue
    m = {}
    for c in oc:
        for p in c.get("pads") or []:
            m[(c.get("designator"), str(p.get("padNumber")))] = (float(p["x"]), float(p["y"]))
    print("old snapshot", fn, "pads:", len(m), flush=True)
    if m: oldpadpos = m; break

IONDS = {'IO_A_ADDR', 'IOB', 'IOC', 'IOD', 'IOE', 'IOF', 'IOG', 'IOH', 'IOI', 'IOJ', 'IOK'}
newpadpos = {(p["ds"], p["pin"]): (p["x"], p["y"]) for p in pads if p["ds"] in IONDS}

stale = []
for t in lines:
    net = t["net"]
    if net not in OLDNAMES and net not in IONETS_NEW: continue
    # endpoints near any OLD io pad or old equipment pad? check distance to nearest OLD io pad vs NEW io pad of same suffix net
    ex = [(t["startX"], t["startY"]), (t["endX"], t["endY"])]
    # near-old?
    d_old = 1e9; d_new = 1e9
    for (px, py) in ex:
        for (rx, ry) in oldpadpos.values():
            d = math.hypot(px - rx, py - ry)
            if d < d_old: d_old = d
        for (rx, ry) in newpadpos.values():
            d = math.hypot(px - rx, py - ry)
            if d < d_new: d_new = d
    if d_old < 45 and d_new > 45:
        stale.append({"pid": t.get("primitiveId"), "net": net, "layer": t["layer"],
                      "seg": [t["startX"], t["startY"], t["endX"], t["endY"]], "d_old": round(d_old, 1), "d_new": round(d_new, 1)})
print(f"STALE segments (near old, far from new): {len(stale)}", flush=True)
sbynet = collections.Counter(s["net"] for s in stale)
for n, c in sorted(sbynet.items()): print("  ", n, c, flush=True)
json.dump({"report": report, "stale": stale}, open(OUTDIR + r"/v2_analyze.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("WROTE v2_analyze.json", flush=True)

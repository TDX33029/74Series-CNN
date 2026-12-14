import json, math, collections, subprocess, os, time

OUTDIR = r".work_conn_20261213/io50"
WIN = "a1e2f6c1-dcae-48a0-af03-8066f1a7445e"
PCB = "d37f0e53933ec064"
env = dict(os.environ); env["MSYS_NO_PATHCONV"] = "1"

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
                         r=max(w, h) / 2.0, net=p.get("net") or ""))
lines = loadj(OUTDIR + r"/tracks_v2_current.json").get("lines") or []
vr = loadj(OUTDIR + r"/vias_v2_current.json")
vias_list = (vr.get("vias") if isinstance(vr, dict) else vr) or []
cleanup = json.load(open(OUTDIR + r"/v2_cleanup3.json", encoding="utf-8"))["results"]
seg_by_pid = {t["primitiveId"]: t for t in lines}
seg_by_net = collections.defaultdict(list)
for t in lines: seg_by_net[t["net"]].append(t)

def pk(x, y): return (round(float(x), 1), round(float(y), 1))

def netpath(refa, refb, net):
    args = ["easyeda", "pcb", "net-path", "--from", refa, "--to", refb, "--net", net, "--json",
            "--doc", PCB, "--window", WIN]
    try:
        p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, env=env)
        out = p.stdout or ""
    except subprocess.TimeoutExpired:
        return {"timeout": True}
    i = out.find('{')
    if i < 0: return {"parse_fail": out[-300:]}
    try:
        d, _ = json.JSONDecoder().raw_decode(out[i:])
    except Exception as e:
        return {"parse_fail": str(e)}
    return d.get("result") or d

delete_seg_pids = set()
delete_via_pids = set()
report = {}
t0 = time.time()

for net, info in sorted(cleanup.items()):
    if info["mode"] != "prune3": continue
    connected = info["connected"]  # [ds,pin,x,y]
    ls = seg_by_net.get(net, [])
    # pairwise net-path among connected pads (star from first)
    if len(connected) >= 2:
        ref0 = f"{connected[0][0]}.{connected[0][1]}"
        keep_pids = set()
        path_info = {}
        for (ds, pin, x, y) in connected[1:]:
            ref = f"{ds}.{pin}"
            r = netpath(ref0, ref, net)
            conn = bool(r.get("connected"))
            pids = [e.get("primitiveId") for e in (r.get("path") or []) if e.get("kind") == "track"]
            path_info[ref] = {"connected": conn, "tracks": pids, "vias": r.get("viaCount"), "len": r.get("lengthMil")}
            print(f" {net} {ref0} -> {ref}: connected={conn} tracks={len(pids)} t={time.time()-t0:.0f}s", flush=True)
            if conn: keep_pids.update(pids)
        # keep only track pids on proven paths; delete the rest of this net's segments
        for t in ls:
            if t["primitiveId"] not in keep_pids:
                delete_seg_pids.add(t["primitiveId"])
        # vias: keep iff endpoint of a kept segment
        kept_pts = set()
        for pid in keep_pids:
            t = seg_by_pid[pid]
            kept_pts.add(pk(t["startX"], t["startY"])); kept_pts.add(pk(t["endX"], t["endY"]))
        keep_v = 0
        for v in vias_list:
            if v.get("net") != net: continue
            if pk(float(v["x"]), float(v["y"])) in kept_pts: keep_v += 1
            else: delete_via_pids.add(v["primitiveId"])
        # junction overrides: endpoints of deleted segs that touch kept segs (in main area)
        surv_pts = {}
        for pid in keep_pids:
            t = seg_by_pid[pid]
            for e in [(t["startX"], t["startY"]), (t["endX"], t["endY"])]:
                surv_pts[pk(*e)] = t["layer"]
        jov = []; seen = set()
        for t in ls:
            if t["primitiveId"] in keep_pids: continue
            for e in [(t["startX"], t["startY"]), (t["endX"], t["endY"])]:
                pt = pk(*e)
                if pt in surv_pts and pt not in seen:
                    seen.add(pt); jov.append({"x": pt[0], "y": pt[1], "layer": surv_pts[pt]})
        report[net] = {"mode": "netpath-star", "paths": path_info, "keep_segs": len(keep_pids),
                       "del_segs": len(ls) - len(keep_pids), "keep_vias": keep_v, "junction_overrides": jov}
    else:
        report[net] = {"mode": "single", "keep_segs": 0, "del_segs": len(ls)}
    json.dump({"del_seg_pids": sorted(delete_seg_pids), "del_via_pids": sorted(delete_via_pids), "report": report},
              open(OUTDIR + r"/v2_contract3.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print("CONTRACT3 del_segs:", len(delete_seg_pids), "del_vias:", len(delete_via_pids), "t:", round(time.time() - t0), flush=True)
for n, r in sorted(report.items()):
    print(f" {n:38s} keepS={r.get('keep_segs')} delS={r.get('del_segs')} keepV={r.get('keep_vias')} jov={len(r.get('junction_overrides') or [])}", flush=True)

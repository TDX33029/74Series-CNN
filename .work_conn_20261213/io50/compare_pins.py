import json, collections, os, re, zipfile

OUT = r".work_conn_20261213/io50"
ENET = r".easyeda/artifacts/20261215-021038-schematic_netlist-f71359e3.enet"

# ---------- current side from enet ----------
d = json.load(open(ENET, encoding="utf-8"))
cur_conns = {}
for uid, comp in (d.get("components") or {}).items():
    props = comp.get("props") or {}
    if "X6522WV-2x32H" in (props.get("Manufacturer Part") or ""):
        des = props.get("Designator") or "?"
        pins = {}
        for num, info in (comp.get("pinInfoMap") or {}).items():
            pins[str(num)] = (info.get("net") or "")
        cur_conns[des] = pins
print("current 64p in enet:", len(cur_conns))

# ---------- 1129 side from epru ----------
def load_docs(zippath):
    z = zipfile.ZipFile(zippath)
    name = [n for n in z.namelist() if n.endswith(".epru")][0]
    raw = z.read(name).decode("utf-8", errors="replace")
    docs = {}
    cur = None
    for line in raw.split("\n"):
        if "DOCHEAD" in line:
            cur = None
            try:
                dd = json.loads(line.split("||", 1)[1].rstrip("|").strip())
            except Exception:
                continue
            cur = dd["uuid"]
            docs[cur] = {"head": dd, "recs": []}
            continue
        if cur is None or "||" not in line: continue
        try:
            typ = json.loads(line.split("||", 1)[0])
            data = json.loads(line.split("||", 1)[1].rstrip("|").strip())
        except Exception:
            continue
        docs[cur]["recs"].append((typ.get("type"), typ.get("id"), data))
    return docs

def meta(dd):
    for t, rid, data in dd["recs"]:
        if t == "META": return data
    return {}

src = load_docs("BACKUP_74CNN_1129_20261129/74CNN-BRD-1129_2026-11-29-19-44-17.zip")
XDEV = "616d0547bc2cd3c3"
sym = src["edbade8ffe474c50"]
pin_num = {}
pin_xy = {}
for t, rid, data in sym["recs"]:
    if t == "ATTR" and data.get("key") == "Pin Number" and data.get("parentId"):
        pin_num[data["parentId"]] = data.get("value")
for t, rid, data in sym["recs"]:
    if t == "PIN":
        pin_xy[rid] = (float(data.get("x") or 0), float(data.get("y") or 0))

sch2bt = {}
for u, dd in src.items():
    if dd["head"].get("docType") == "SCH":
        m = meta(dd); bu = m.get("board")
        sch2bt[u] = (meta(src[bu]).get("title") or "") if bu in src else (m.get("title") or "")
page2sch = {}
for u, dd in src.items():
    if dd["head"].get("docType") != "SCH_PAGE": continue
    m = meta(dd)
    for k in ("parent", "schematic", "schUuid", "parentSchematicUuid"):
        if m.get(k) in sch2bt:
            page2sch[u] = m[k]; break

def page_pin_nets(dd):
    attrs = collections.defaultdict(dict)
    for t, rid, data in dd["recs"]:
        if t == "ATTR" and data.get("parentId"):
            attrs[data["parentId"]][data.get("key")] = data.get("value")
    comps = {rid: data for t, rid, data in dd["recs"] if t == "COMPONENT"}
    wire_ids = set(rid for t, rid, data in dd["recs"] if t == "WIRE")
    wire_net = {}
    for t, rid, data in dd["recs"]:
        if t == "ATTR" and data.get("parentId") in wire_ids and data.get("key") in ("Name", "NET"):
            if data.get("value"):
                wire_net[data["parentId"]] = data.get("value")
    # lineage: wire group segments; endpoint -> wire id
    ep2wire = {}
    for t, rid, data in dd["recs"]:
        if t != "LINE": continue
        wid = data.get("lineGroup")
        for (ex, ey) in [(data.get("startX"), data.get("startY")), (data.get("endX"), data.get("endY"))]:
            if ex is None: continue
            ep2wire.setdefault((round(float(ex), 1), round(float(ey), 1)), set()).add(wid)
    # union wires sharing endpoints (same lineGroup chains already share group; cross-group junctions via shared endpoint)
    parent = {}
    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    def uni(a, b):
        ra, rb = find(a), find(b)
        if ra != rb: parent[ra] = rb
    for pt, wids in ep2wire.items():
        wl = list(wids)
        for i in range(1, len(wl)): uni(wl[0], wl[i])
    group_net = {}
    for wid, n in wire_net.items():
        if n: group_net[find(wid)] = n
    out = {}
    for cid, cdata in comps.items():
        a = attrs.get(cid, {})
        if a.get("Device") != XDEV: continue
        des = a.get("Designator") or "?"
        cx, cy = float(cdata.get("x") or 0), float(cdata.get("y") or 0)
        rot = cdata.get("rotation") or 0
        mir = cdata.get("isMirror") or False
        import math as _m
        th = _m.radians(rot)
        nets = {}
        for pid, (lx, ly) in pin_xy.items():
            num = pin_num.get(pid)
            if num is None: continue
            rx = lx * _m.cos(th) - ly * _m.sin(th)
            ry = lx * _m.sin(th) + ly * _m.cos(th)
            if mir: rx = -rx
            px, py = cx + rx, cy + ry
            net = ""
            for tol in (1.5, 12.0):
                for (ex, ey), wids in ep2wire.items():
                    if abs(ex - px) <= tol and abs(ey - py) <= tol:
                        for wid in wids:
                            if find(wid) in group_net:
                                net = group_net[find(wid)]; break
                        if net: break
                if net: break
            nets[str(num)] = net
        out[des] = nets
    return out

orig_conns = {}   # (board, designator) -> pins
orig_by_des = {}
for pu, dd in src.items():
    if dd["head"].get("docType") != "SCH_PAGE": continue
    board = sch2bt.get(page2sch.get(pu), "?")
    for des, nets in page_pin_nets(dd).items():
        orig_conns.setdefault(board, {})[des] = nets
        orig_by_des[des] = (board, nets)
print("orig connectors:", sum(len(v) for v in orig_conns.values()))

json.dump({"orig": orig_conns, "cur": cur_conns}, open(os.path.join(OUT, "pin_compare_raw.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("COMPARE-RAW-DONE")

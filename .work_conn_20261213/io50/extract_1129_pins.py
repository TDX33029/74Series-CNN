import zipfile, json, collections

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
                d = json.loads(line.split("||", 1)[1].rstrip("|").strip())
            except Exception:
                continue
            cur = d["uuid"]
            docs[cur] = {"head": d, "recs": []}
            continue
        if cur is None or "||" not in line: continue
        try:
            typ = json.loads(line.split("||", 1)[0])
            data = json.loads(line.split("||", 1)[1].rstrip("|").strip())
        except Exception:
            continue
        docs[cur]["recs"].append((typ.get("type"), typ.get("id"), data))
    return docs

def meta(d):
    for t, rid, data in d["recs"]:
        if t == "META": return data
    return {}

src = load_docs("BACKUP_74CNN_1129_20261129/74CNN-BRD-1129_2026-11-29-19-44-17.zip")
XDEV = "616d0547bc2cd3c3"

sch2bt = {}
for u, d in src.items():
    if d["head"].get("docType") == "SCH":
        m = meta(d); bu = m.get("board")
        sch2bt[u] = (meta(src[bu]).get("title") or "") if bu in src else (m.get("title") or "")
page2sch = {}
for u, d in src.items():
    if d["head"].get("docType") != "SCH_PAGE": continue
    m = meta(d)
    for k in ("parent", "schematic", "schUuid", "parentSchematicUuid"):
        if m.get(k) in sch2bt:
            page2sch[u] = m[k]; break

out = {}
for pu, d in src.items():
    if d["head"].get("docType") != "SCH_PAGE": continue
    board = sch2bt.get(page2sch.get(pu), "?")
    # component instance of XDEV on this page
    # COMPONENT recs: identify comp id; ATTR parentId -> Designator / Device
    comp_ids = {}
    for t, rid, data in d["recs"]:
        if t == "COMPONENT":
            comp_ids[rid] = data
    # attrs keyed by parentId
    attrs = collections.defaultdict(dict)
    for t, rid, data in d["recs"]:
        if t == "ATTR" and data.get("parentId"):
            attrs[data["parentId"]][data.get("key")] = data.get("value")
    for cid, cdata in comp_ids.items():
        a = attrs.get(cid, {})
        if a.get("Device") != XDEV: continue
        des = a.get("Designator") or "?"
        pins = {}
        # PIN records belonging to this component: PIN data has parentId/componentId?
        for t, rid, data in d["recs"]:
            if t != "PIN": continue
            par = data.get("parentId") or data.get("componentId") or data.get("parent")
            if par != cid: continue
            # pin number attr?
            num = data.get("number") or data.get("pinNumber") or data.get("name")
            pins[str(rid)] = (num, data)
        out.setdefault(board, []).append({"designator": des, "page": pu, "comp": cid, "pins_raw": len(pins), "sample": list(pins.items())[:3]})
        print(f"{board:22s} {des:12s} comp={cid} pins={len(pins)} sample={list(pins.values())[:2]}")

json.dump({k: [{"designator": v["designator"], "page": v["page"], "comp": v["comp"], "pins_raw": v["pins_raw"]} for v in vs] for k, vs in out.items()},
          open(r".work_conn_20261213/io50/pins1129_probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("PROBE-DONE boards:", len(out))

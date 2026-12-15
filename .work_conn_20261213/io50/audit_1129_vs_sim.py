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

def per_board_conn(docs):
    sch2bt = {}
    for u, d in docs.items():
        if d["head"].get("docType") == "SCH":
            m = meta(d); bu = m.get("board")
            sch2bt[u] = (meta(docs[bu]).get("title") or "") if bu in docs else (m.get("title") or "")
    page2sch = {}
    for u, d in docs.items():
        if d["head"].get("docType") != "SCH_PAGE": continue
        m = meta(d)
        for k in ("parent", "schematic", "schUuid", "parentSchematicUuid"):
            if m.get(k) in sch2bt:
                page2sch[u] = m[k]; break
    perb = collections.Counter()
    for u, d in docs.items():
        if d["head"].get("docType") != "SCH_PAGE": continue
        n = sum(1 for t, rid, data in d["recs"] if t == "ATTR" and data.get("key") == "Device" and data.get("value") == "616d0547bc2cd3c3")
        if n:
            perb[sch2bt.get(page2sch.get(u), "?")] += n
    return perb

def devices_by_title(docs):
    out = {}
    for u, d in docs.items():
        if d["head"].get("docType") == "DEVICE":
            out[u] = meta(d).get("title") or ""
    return out

a = load_docs("BACKUP_74CNN_1129_20261129/74CNN-BRD-1129_2026-11-29-19-44-17.zip")
b = load_docs("第二次仿真通过-261114-1511.epro2")
pa = per_board_conn(a); pb = per_board_conn(b)
print("boards 1129:", len(pa), "sim:", len(pb))
diffs = [k for k in set(pa) | set(pb) if pa.get(k, 0) != pb.get(k, 0)]
print("connector count diffs:", diffs if diffs else "NONE (46 64p each, same distribution)")
# device title diffs (same uuid?)
da = devices_by_title(a); db = devices_by_title(b)
common = set(da) & set(db)
print("device uuids common:", len(common), "only1129:", len(set(da) - set(db)), "onlysim:", len(set(db) - set(da)))
title_diff = [u for u in common if da[u] != db[u]]
print("title diffs:", title_diff[:5])
# connector footprint/designator instance names in B04 pages: compare ATTR Designator values for X6522wv parts
def conn_designators(docs):
    out = {}
    for u, d in docs.items():
        if d["head"].get("docType") != "SCH_PAGE": continue
        # map parentId -> designator value
        des = {}
        for t, rid, data in d["recs"]:
            if t == "ATTR" and data.get("key") == "Designator":
                des[data.get("parentId")] = data.get("value")
        for t, rid, data in d["recs"]:
            if t == "ATTR" and data.get("key") == "Device" and data.get("value") == "616d0547bc2cd3c3":
                out.setdefault(u, []).append(des.get(data.get("parentId")))
    return out
ca = conn_designators(a); cb = conn_designators(b)
print("1129 conn designators sample:", list(ca.values())[:8])
print("sim  conn designators sample:", list(cb.values())[:8])
flat_a = sorted(str(x) for v in ca.values() for x in v)
flat_b = sorted(str(x) for v in cb.values() for x in v)
print("designator multisets equal:", flat_a == flat_b, "1129 n=", len(flat_a), "sim n=", len(flat_b))
print("DIFF-DONE")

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
print("1129 docs:", len(src), dict(collections.Counter(d["head"].get("docType") for d in src.values())))

# X6522WV device uuid(s)
xdevs = []
for u, d in src.items():
    if d["head"].get("docType") != "DEVICE": continue
    if "X6522WV" in json.dumps(d["recs"], ensure_ascii=False):
        xdevs.append(u)
print("1129 X6522WV devices:", xdevs)

# boards
boards = []
for u, d in src.items():
    if d["head"].get("docType") == "BOARD":
        boards.append((meta(d).get("title") or "", u))
boards.sort()
print("1129 boards:", len(boards))
for t, u in boards: print("  ", t, u)

# sch -> board
sch2bt = {}
for u, d in src.items():
    if d["head"].get("docType") == "SCH":
        m = meta(d)
        bu = m.get("board")
        bt = (meta(src[bu]).get("title") or "") if bu in src else (m.get("title") or "")
        sch2bt[u] = bt
page2sch = {}
for u, d in src.items():
    if d["head"].get("docType") != "SCH_PAGE": continue
    m = meta(d)
    for k in ("parent", "schematic", "schUuid", "parentSchematicUuid"):
        if m.get(k) in sch2bt:
            page2sch[u] = m[k]; break
print("pages mapped:", len(page2sch), "/", sum(1 for d in src.values() if d["head"].get("docType") == "SCH_PAGE"))

for xv in xdevs:
    perb = collections.Counter()
    perpage = collections.Counter()
    for u, d in src.items():
        if d["head"].get("docType") != "SCH_PAGE": continue
        n = sum(1 for t, rid, data in d["recs"] if t == "ATTR" and data.get("key") == "Device" and data.get("value") == xv)
        if n:
            bt = sch2bt.get(page2sch.get(u), "?")
            perb[bt] += n; perpage[u] = n
    print(f" device {xv}: total={sum(perb.values())} boards={len(perb)}")
    for bt in sorted(perb): print(f"   {bt:24s} {perb[bt]}")
    missing = [t for t, _ in boards if perb.get(t, 0) == 0]
    print("  boards without:", missing)

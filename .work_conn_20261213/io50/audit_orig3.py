import zipfile, json, collections

def load_epru(path):
    z = zipfile.ZipFile(path)
    name = [n for n in z.namelist() if n.endswith(".epru")][0]
    return z.read(name).decode("utf-8", errors="replace")

def docs_of(raw):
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

orig = docs_of(load_epru("第二次仿真通过-261114-1511.epro2"))
xdev = "616d0547bc2cd3c3"

# 1) schematic instances: SCH_PAGE docs containing component records referencing xdev uuid
# find how a component references its device: search one SCH_PAGE rec containing the uuid
found_ref = None
for u, d in orig.items():
    if d["head"].get("docType") != "SCH_PAGE": continue
    s = json.dumps(d["recs"], ensure_ascii=False)
    if xdev in s:
        found_ref = u; break
print("first SCH_PAGE referencing X6522WV device:", found_ref)
if found_ref:
    kinds = collections.Counter(t for t, _, _ in orig[found_ref]["recs"])
    print(" kinds:", dict(kinds))
    for t, rid, data in orig[found_ref]["recs"]:
        if xdev in json.dumps(data, ensure_ascii=False):
            print(" ", t, rid, json.dumps(data, ensure_ascii=False)[:800])
            break

# 2) count instances per SCH_PAGE by that reference pattern
inst = 0; pages_with = 0
for u, d in orig.items():
    if d["head"].get("docType") != "SCH_PAGE": continue
    n = 0
    for t, rid, data in d["recs"]:
        if xdev in json.dumps(data, ensure_ascii=False):
            n += 1
    if n:
        pages_with += 1; inst += n
print(f"orig schematic X6522WV instances={inst} pages_with={pages_with}")

# 3) BOARD titles
boards = []
for u, d in orig.items():
    if d["head"].get("docType") != "BOARD": continue
    title = ""
    for t, rid, data in d["recs"]:
        if t == "META": title = data.get("title") or ""
    boards.append((title, u))
boards.sort()
print("orig boards:", len(boards))
for t, u in boards: print("  ", t, u)

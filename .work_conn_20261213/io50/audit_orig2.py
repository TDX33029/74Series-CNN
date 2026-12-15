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
            try:
                d = json.loads(line.split("||", 1)[1].rstrip("|").strip())
            except Exception:
                cur = None; continue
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
cur = docs_of(load_epru("74CNN-BRD-CONN_before_pagename_20261215.epro2"))
print(f"orig docs={len(orig)} cur docs={len(cur)}")

# DEVICE names: look at record types present in a DEVICE doc
sample_dev = next((u for u, d in orig.items() if d["head"].get("docType") == "DEVICE"), None)
if sample_dev:
    kinds = collections.Counter(t for t, _, _ in orig[sample_dev]["recs"])
    print("DEVICE doc record kinds:", dict(kinds))
    for t, rid, data in orig[sample_dev]["recs"][:14]:
        print(" ", t, rid, str(data)[:220])

# find X6522WV device uuids via raw substring in DEVICE docs
xdevs = []
for u, d in orig.items():
    if d["head"].get("docType") != "DEVICE": continue
    s = json.dumps(d["recs"], ensure_ascii=False)
    if "X6522WV" in s:
        xdevs.append(u)
print("orig X6522WV DEVICE docs:", xdevs)

# BOARD titles: record kinds in BOARD docs
sample_board = next((u for u, d in orig.items() if d["head"].get("docType") == "BOARD"), None)
if sample_board:
    kinds = collections.Counter(t for t, _, _ in orig[sample_board]["recs"])
    print("BOARD doc record kinds:", dict(kinds))
    for t, rid, data in orig[sample_board]["recs"][:12]:
        print(" ", t, rid, str(data)[:300])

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

def board_of_page(docs):
    # SCH doc -> BOARD title ; SCH_PAGE -> parent SCH
    sch2board = {}
    board_title = {}
    for u, d in docs.items():
        if d["head"].get("docType") == "BOARD":
            t = ""
            for tt, rid, data in d["recs"]:
                if tt == "META": t = data.get("title") or ""
            board_title[u] = t
    page2board = {}
    for u, d in docs.items():
        if d["head"].get("docType") != "SCH": continue
        # find parent board: SCH records may contain board uuid reference
    return board_title

def meta_title(d):
    for t, rid, data in d["recs"]:
        if t == "META" and data.get("title"):
            return data["title"]
    return ""

orig = docs_of(load_epru("第二次仿真通过-261114-1511.epro2"))
cur = docs_of(load_epru("74CNN-BRD-CONN_before_pagename_20261215.epro2"))
xdev = "616d0547bc2cd3c3"

# BOARD->SCH link: search BOARD recs for SCH uuid, or SCH recs for board uuid
def link_maps(docs):
    sch2board = {}
    for bu, bd in docs.items():
        if bd["head"].get("docType") != "BOARD": continue
        s = json.dumps(bd["recs"], ensure_ascii=False)
        for su, sd in docs.items():
            if sd["head"].get("docType") == "SCH" and su in s:
                sch2board[su] = bu
    if not sch2board:
        # SCH recs reference board?
        for su, sd in docs.items():
            if sd["head"].get("docType") != "SCH": continue
            s = json.dumps(sd["recs"], ensure_ascii=False)
            for bu, bd in docs.items():
                if bd["head"].get("docType") == "BOARD" and bu in s:
                    sch2board[su] = bu
    return sch2board

for label, docs in (("ORIG", orig), ("CUR", cur)):
    print(f"== {label}")
    kinds = collections.Counter(d["head"].get("docType") for d in docs.values())
    print(" docTypes:", dict(kinds))
    sample_sch = next((u for u, d in docs.items() if d["head"].get("docType") == "SCH"), None)
    if sample_sch:
        print(" SCH kinds:", dict(collections.Counter(t for t, _, _ in docs[sample_sch]["recs"])))
        for t, rid, data in docs[sample_sch]["recs"][:6]:
            print("  ", t, rid, str(data)[:260])
    print(" link sample try...")
    m = link_maps(docs)
    print(" sch->board links:", len(m))
    break

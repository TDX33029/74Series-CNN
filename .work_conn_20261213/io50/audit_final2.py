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

def meta(d, key=None):
    for t, rid, data in d["recs"]:
        if t == "META":
            return data if key is None else data.get(key)
    return None

def inst_count(docs, dev_uuid):
    per_page = collections.Counter()
    for u, d in docs.items():
        if d["head"].get("docType") != "SCH_PAGE": continue
        n = sum(1 for t, rid, data in d["recs"] if t == "ATTR" and data.get("key") == "Device" and data.get("value") == dev_uuid)
        if n: per_page[u] = n
    return per_page

def board_map(docs):
    # SCH head uuid -> BOARD title via META.board ; SCH_PAGE -> SCH via ? search PAGE META or parent field
    sch2bt = {}
    for u, d in docs.items():
        if d["head"].get("docType") == "SCH":
            m = meta(d) or {}
            bu = m.get("board")
            bt = ""
            if bu and bu in docs:
                bt = (meta(docs[bu]) or {}).get("title") or ""
            sch2bt[u] = bt or (m.get("title") or "")
    page2sch = {}
    for u, d in docs.items():
        if d["head"].get("docType") != "SCH_PAGE": continue
        m = meta(d) or {}
        for k in ("parent", "schematic", "schUuid", "parentSchematicUuid"):
            if m.get(k) in sch2bt:
                page2sch[u] = m[k]; break
    if not page2sch:
        # brute: page head contains sch uuid?
        for u, d in docs.items():
            if d["head"].get("docType") != "SCH_PAGE": continue
            s = json.dumps(d["head"], ensure_ascii=False) + json.dumps(d["recs"][:3], ensure_ascii=False)
            for su in sch2bt:
                if su in s:
                    page2sch[u] = su; break
    return sch2bt, page2sch

orig = docs_of(load_epru("第二次仿真通过-261114-1511.epro2"))
cur = docs_of(load_epru("74CNN-BRD-CONN_before_pagename_20261215.epro2"))
xdev = "616d0547bc2cd3c3"

for label, docs in (("ORIG", orig), ("CUR", cur)):
    print(f"== {label}")
    sch2bt, page2sch = board_map(docs)
    print(f" boards(SCH)={len(sch2bt)} pages_mapped={len(page2sch)}")
    pc = inst_count(docs, xdev)
    tot = sum(pc.values())
    print(f" X6522WV instances={tot} on {len(pc)} pages")
    per_board = collections.Counter()
    unmapped = 0
    for pu, n in pc.items():
        su = page2sch.get(pu)
        bt = sch2bt.get(su, "?") if su else "?"
        if bt == "?": unmapped += 1
        per_board[bt] += n
    for bt in sorted(per_board):
        print(f"   {bt:24s} {per_board[bt]}")
    print("  unmapped pages:", unmapped)
